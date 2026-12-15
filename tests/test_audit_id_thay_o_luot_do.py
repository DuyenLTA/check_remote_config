"""Gop log luot do vao so "chua kiem duoc" cua check ID ads + hien so moi o dong tin / khoi report."""

from __future__ import annotations

import json
from datetime import date

from rcr import audit_id_thay_o_luot_do as g, audit_tom_tat as at

ID_RESUME = "ca-app-pub-1/9919081916"
ID_FO = "ca-app-pub-1/1111"
ID_LECH = "ca-app-pub-1/2222"
FA = "12-15 12:49:28.894  2932 20064 V FA-SVC  : Logging event: origin=app,name={ev},params=Bundle[{{{p}={id}, ad_format=INTERSTITIAL}}]\n"


def _tt(**k):
    return {"khop": 17, "tong": 66, "lech": 12, "chua_kiem": 37, "ngoai_sheet": 2,
            "luc": "2026-12-15T05:10:50+00:00", "canh_bao": "", **k}


def _triage(tmp_path, audited_at="2026-12-15T05:10:51+00:00"):
    f = tmp_path / "pkg-triage.json"
    f.write_text(json.dumps({"audited_at": audited_at, "triage": {
        "có trong build, chưa thấy app dùng": [
            {"section": "4. ID ads resume", "label": "503_inter_high", "value": ID_RESUME, "note": ""},
            {"section": "2. ID ads FO", "label": "spl", "value": ID_FO, "note": ""}],
        "không có trong build": [{"section": "3. ID ads inapp", "label": "x", "value": ID_LECH, "note": ""}],
    }}, ensure_ascii=False), "utf-8")
    return f


def _log(tmp_path, ten, *dong):
    f = tmp_path / ten
    f.write_text("".join(dong), "utf-8")
    return f


def test_id_trong_log_chi_lay_dong_event_ad(tmp_path):
    f = _log(tmp_path, "log-a.txt",
             FA.format(ev="track_ad_request", p="adunitid", id=ID_RESUME),
             FA.format(ev="ad_load", p="ad_unit_id", id=ID_FO),
             FA.format(ev="screen_view", p="x", id=ID_LECH),                 # khong phai event ad
             f"D AppResumeManager: failed to load inter {ID_LECH}\n")      # khong phai dong FA event
    assert g.id_trong_log([f, tmp_path / "khong-co.txt"]) == {ID_RESUME, ID_FO}


def test_gop_chuyen_dong_chua_kiem_co_load_sang_khop(tmp_path):
    log = _log(tmp_path, "log-do.txt", FA.format(ev="track_ad_request", p="adunitid", id=ID_RESUME),
               FA.format(ev="ad_show", p="ad_unit_id", id=ID_LECH))   # ID lech that: khong duoc doi
    tt = g.gop(_tt(), _triage(tmp_path), [log])
    assert (tt["khop"], tt["lech"], tt["chua_kiem"]) == (18, 12, 36)
    assert tt["da_thay_o_luot_do"] == [f"503_inter_high {ID_RESUME}"]
    assert g.gop(tt, _triage(tmp_path), [log]) is tt                  # chay lai khong cong don


def test_gop_trang_cu_khong_co_chua_kiem_thi_tru_vao_lech(tmp_path):
    log = _log(tmp_path, "log-do.txt", FA.format(ev="track_ad_request", p="adunitid", id=ID_RESUME))
    tt = g.gop(_tt(lech=49, chua_kiem=0), _triage(tmp_path), [log])
    assert (tt["khop"], tt["lech"], tt["chua_kiem"]) == (18, 48, 0)


def test_gop_bo_qua_triage_khac_lan_audit_hoac_thieu(tmp_path):
    log = _log(tmp_path, "log-do.txt", FA.format(ev="track_ad_request", p="adunitid", id=ID_RESUME))
    tt = _tt()
    assert g.gop(tt, _triage(tmp_path, audited_at="2026-12-14T23:00:00+00:00"), [log]) is tt
    assert g.gop(tt, tmp_path / "khong-co.json", [log]) is tt
    assert g.gop(None, _triage(tmp_path), [log]) is None


def test_log_luot_lay_thu_muc_luot_va_scratch_cung_ngay_cung_package(tmp_path):
    luot = tmp_path / "sdk-pkg.a-261215-121241"
    luot.mkdir()
    a = _log(luot, "log-fo.txt", "")
    _log(luot, "marks-fo.txt", "")
    nhom = tmp_path / "scratch-261215" / "pkg.a-SERIAL-120609" / "nhom-c"
    nhom.mkdir(parents=True)
    b = _log(nhom, "log-resume.txt", "")
    khac = tmp_path / "scratch-261215" / "pkg.b-SERIAL-1"
    khac.mkdir(parents=True)
    _log(khac, "log-x.txt", "")
    hom_truoc = tmp_path / "scratch-261214" / "pkg.a-SERIAL-1"
    hom_truoc.mkdir(parents=True)
    _log(hom_truoc, "log-x.txt", "")
    assert g.log_luot(luot, "pkg.a", date(2026, 12, 15)) == [a, b]


def test_dong_tin_va_khoi_html_hien_chua_kiem_va_id_da_thay():
    tt = _tt(da_thay_o_luot_do=[f"503_inter_high {ID_RESUME}"])
    assert "17/66 khớp · 12 lệch · 37 chưa kiểm được · 2 ID ngoài sheet" in at.dong_tin(tt)
    k = at.khoi_html(tt)
    assert "37</b> chưa kiểm được" in k and "1 ID đã thấy load ở lượt đo: 503_inter_high" in k
    assert "chưa kiểm" not in at.dong_tin(_tt(chua_kiem=0))
    ok = _tt(lech=0)
    assert "⚠️" not in at.dong_tin(ok) and "#b3261e" not in at.khoi_html(ok)


def test_doc_trang_co_the_chua_kiem():
    trang = ('<div class="bigfrac"><span class="n">17</span><span class="d">/66</span></div>'
             '<button class="card bad" data-f="fail" aria-pressed="false"><span class="n">12</span></button>'
             '<button class="card muted" data-f="unproven" aria-pressed="false"><span class="n">37</span></button>'
             '<button class="card warn" data-f="leftover" aria-pressed="false"><span class="n">2</span></button>')
    tt = at.doc(trang)
    assert (tt["khop"], tt["lech"], tt["chua_kiem"], tt["ngoai_sheet"]) == (17, 12, 37, 2)
