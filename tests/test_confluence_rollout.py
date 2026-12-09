"""Tra link Rollout + Checklist cua app tren Confluence (lenh /rollout) - phan thuan, khong goi mang."""

from rcr import confluence_rollout as c

SHEET_A = "https://docs.google.com/spreadsheets/d/AAA111/edit?gid=0#gid=0"
SHEET_B = "https://docs.google.com/spreadsheets/d/BBB222/edit?gid=5#gid=5"
SHEET_TEST = "https://docs.google.com/spreadsheets/d/TEST999/edit?gid=0#gid=0"


def _trang(title):
    return {"title": title, "_links": {"webui": "/x"}}


def test_chon_trang_rollout_dung_ma_app():
    ket_qua = [_trang("AIP9310 - Rollout"), _trang("AIP931 Ver 1.0.0"), _trang("AIP931 - Rollout")]
    assert c.chon_trang_rollout(ket_qua, "AIP931")["title"] == "AIP931 - Rollout"


def test_chon_trang_rollout_ten_dinh_lien_va_ngoac():
    assert c.chon_trang_rollout([_trang("AIP885-Rollout")], "AIP885")
    assert c.chon_trang_rollout([_trang("[AAP871] Rollout - AI Learn")], "AAP871")
    assert c.chon_trang_rollout([_trang("AIP959 - Rollout History")], "AIP959")
    assert c.chon_trang_rollout([_trang("AIP922: Rollout History")], "AIP922")
    assert c.chon_trang_rollout([_trang("AIP885 Ver 2.0")], "AIP885") is None


def test_link_checklist_bo_checklist_test_va_link_khong_nhan():
    body = (f'<p>Ads Script: <a href="{SHEET_B}">x</a></p>'
            f'<p>Checklist: <a href="{SHEET_A}">x</a></p>'
            f'<p>Checklist test <a href="{SHEET_TEST}">x</a></p>')
    assert c.link_checklist(body) == [SHEET_A]


def test_link_checklist_nhan_bi_tach_the():
    body = f'<p>Ch<span>ecklist</span></p><p><a href="{SHEET_A}">x</a></p>'
    assert c.link_checklist(body) == [SHEET_A]


def test_chon_checklist_bo_file_cua_app_khac():
    ten = {"AAA111": "AIP918 - Linguza - Checklist", "BBB222": "AIP924 - LingoSpeak - Checklist"}
    ung_vien = [(SHEET_A, {"trang": "v1"}), (SHEET_B, {"trang": "v2"})]
    chon, bo = c.chon_checklist(ung_vien, "AIP924", doc_ten=lambda l: ten[c.sheet_id(l)])
    assert chon["url"] == SHEET_B and chon["trang"] == "v2"
    assert bo == ["AIP918 - Linguza - Checklist"]


def test_chon_checklist_khong_doc_duoc_ten_thi_giu_du_phong():
    chon, bo = c.chon_checklist([(SHEET_A, {"trang": "v1"})], "AIP893", doc_ten=lambda l: None)
    assert chon["url"] == SHEET_A and chon["ten"] is None and bo == []


def test_chon_checklist_chi_co_file_app_khac_thi_khong_chon():
    chon, bo = c.chon_checklist([(SHEET_A, {"trang": "v1"})], "AIP924", doc_ten=lambda l: "AIP918 - Checklist")
    assert chon is None and bo == ["AIP918 - Checklist"]


def test_dung_lai_cau_hinh_trong_bashrc(monkeypatch, tmp_path):
    (tmp_path / ".bashrc").write_text("export CONFLUENCE_BASE_URL=https://conf.vn/\nexport CONFLUENCE_TOKEN='abc'\n",
                                      encoding="utf-8")
    monkeypatch.setattr(c, "env", lambda ten: "")
    monkeypatch.setattr(c.Path, "home", lambda: tmp_path)
    assert c._cau_hinh() == ("https://conf.vn", "abc")


def test_thieu_cau_hinh_bao_loi(monkeypatch, tmp_path):
    monkeypatch.setattr(c, "env", lambda ten: "")
    monkeypatch.setattr(c.Path, "home", lambda: tmp_path)
    try:
        c.tim("AIP924")
    except c.ConfluenceLoi as exc:
        assert "CONFLUENCE_TOKEN" in str(exc)
    else:
        raise AssertionError("phai bao thieu cau hinh")


def _p(id_, title, ancestors=(), body=""):
    return {"id": id_, "title": title, "_links": {"webui": f"/p/{id_}"},
            "ancestors": [{"id": a, "title": a} for a in ancestors], "body": {"storage": {"value": body}}}


def test_cac_trang_app_giu_ca_hai_trang_trung_ma():
    trang = [_p("moi", "AIP924 - LingoSpeak", ["VL"]), _p("cu", "AIP924 - LingoSpeak", ["VL"]),
             _p("v1", "AIP924 Ver 1.0", ["VL", "cu"])]
    assert [a["id"] for a in c.cac_trang_app(trang, "AIP924")] == ["moi", "cu"]


def test_tim_hai_trang_app_trung_ma_trang_moi_rong(monkeypatch):
    """Trang AIP924 sua gan nhat rong, checklist nam o trang con cua trang AIP924 con lai -> van tim ra."""
    tim_trang = [_p("moi", "AIP924 - LingoSpeak", ["VL"]), _p("cu", "AIP924 - LingoSpeak", ["VL"])]
    co_checklist = [_p("v2", "Ver 2.0.0", ["VL", "cu"], f'<p>Checklist: <a href="{SHEET_B}">x</a></p>')]

    def gia_get(base, token, path, **params):
        if "body.storage" in params["expand"]:
            assert "id=moi" in params["cql"] and "id=cu" in params["cql"]
            return {"results": co_checklist}
        return {"results": tim_trang}

    monkeypatch.setattr(c, "_cau_hinh", lambda: ("https://conf", "t"))
    monkeypatch.setattr(c, "_get", gia_get)
    monkeypatch.setattr(c, "ten_sheet", lambda l: "AIP924 - LingoSpeak - Checklist")
    kq = c.tim("aip924")
    assert kq["checklist"]["url"] == SHEET_B and kq["checklist"]["trang"] == "Ver 2.0.0"
    assert kq["app"] == "AIP924 - LingoSpeak" and kq["rong"] == ["AIP924 - LingoSpeak"]
    assert "không có link checklist" in c.tin_tra_loi(kq)


def test_tin_tra_loi_du_hai_link():
    kq = {"ma": "AIP918", "app": "AIP918", "rollout": {"title": "AIP918 - Rollout", "url": "https://r"},
          "checklist": {"url": SHEET_A, "ten": "AIP918 - Checklist", "trang": "Ver 2.1.0", "trang_url": "https://v"},
          "bo": []}
    tin = c.tin_tra_loi(kq)
    assert "[AIP918 - Rollout](https://r)" in tin and SHEET_A in tin and "AIP918 - Checklist" in tin


def test_tim_checklist_link_pen_thi_lay_file_sheet_o_dong_khac(monkeypatch):
    """AIP508: dong "Checklist:" tro app.pen.dev (khong lay), file checklist la sheet o dong Ads Script; sheet dong
    Report (file report chung) khong tinh."""
    pen = "https://app.pen.dev/s/ZXMV"
    tim_trang = [_p("app", "AIP508", ["VL"]), _p("ro", "AIP508 - Rollout", ["VL", "app"])]
    con = [_p("ro", "AIP508 - Rollout", ["VL", "app"], f'<p>Report: <a href="{SHEET_B}">r</a></p>'),
           _p("v1", "AIP508 Ver 1.0.0", ["VL", "app"],
              f'<ul><li>SDK 3.5.4 : <a href="https://confluence.apero.vn/x">SDK</a></li>'
              f'<li>Ads Script: <a class="" href="{SHEET_A}">{SHEET_A}</a></li>'
              f'<li>Checklist: <a href="{pen}">{pen}</a></li></ul>')]
    monkeypatch.setattr(c, "_cau_hinh", lambda: ("https://conf", "t"))
    monkeypatch.setattr(c, "_get", lambda b, t, path, **pr: {"results": con if "body.storage" in pr["expand"]
                                                                       else tim_trang})
    monkeypatch.setattr(c, "ten_sheet", lambda l: None)
    kq = c.tim("AIP508")
    assert kq["checklist"]["url"] == "https://docs.google.com/spreadsheets/d/AAA111/edit"
    assert kq["checklist"]["trang"] == "AIP508 Ver 1.0.0" and kq["checklist"]["nhan"] == "Ads Script"
    tin = c.tin_tra_loi(kq)
    assert pen not in tin and "dòng “Ads Script”" in tin


def test_co_sheet_nhan_checklist_thi_khong_dung_du_phong():
    body = (f'<li>Ads Script: <a href="{SHEET_A}">a</a></li><li>Checklist: <a href="{SHEET_B}">b</a></li>')
    assert c.link_checklist(body) == [SHEET_B]
    assert [n for _, n in c.sheet_khong_nhan(body)] == ["Ads Script", "Checklist"]


def test_confluence_cat_ket_noi_giua_chung_thi_thu_lai_va_bao_de_hieu(monkeypatch):
    """/rollout 09/12/2026: bot in tho "Remote end closed connection without response" (RemoteDisconnected khong
    phai URLError nen lot except). Gio thu lai; het luot thi bao cau tieng Viet."""
    import http.client
    import io
    import json as _json

    import pytest

    from rcr import confluence_rollout as cr
    lan = []

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def mo(req, timeout):
        lan.append(1)
        if len(lan) < 3:
            raise http.client.RemoteDisconnected("Remote end closed connection without response")
        return _Resp(_json.dumps({"results": []}).encode())
    monkeypatch.setattr(cr.urllib.request, "urlopen", mo)
    assert cr._get("https://c", "t", "/x", ngu=lambda s: None, cql="a") == {"results": []} and len(lan) == 3

    lan.clear()

    def hong(req, timeout):
        lan.append(1)
        raise http.client.RemoteDisconnected("Remote end closed connection without response")
    monkeypatch.setattr(cr.urllib.request, "urlopen", hong)
    with pytest.raises(cr.ConfluenceLoi, match="chập chờn") as e:
        cr._get("https://c", "t", "/x", ngu=lambda s: None)
    assert len(lan) == cr.SO_LAN_THU and "Remote end" not in str(e.value)
    assert cr.ten_sheet("https://docs.google.com/spreadsheets/d/abc/edit") is None
