"""Report cuoi ngay: lay dong plan hom nay (chi PIC Duyen + Android) -> chu o -> ghi, khong ghi de chu tay."""

import datetime as dt
import json
from types import SimpleNamespace

import pytest

from rcr import report_hang_ngay as r, report_hang_ngay_chu as chu, report_hang_ngay_plan as pl
from rcr.models import RcError
from report_hang_ngay_mau import HOM_NAY, REPORT_MAC_DINH, TAB, plan, tao_sheet

TIN = {"1": {"ma": "AIP919", "version": "2.4.0 (24)"}, "2": {"ma": "AIP919", "version": "2.4.0 (25)"},
       "3": {"ma": "AIP872", "version": "2.1.0 (19)"}, "4": {"ma": "AIP931", "version": "1.3.0 (5)"}}
LINK = "https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-abcd/edit"
TEXT_DUNG = {"AIP919": "test v2.4.0(25) doing", "AIP872": "test v2.1.0(19) release",
             "AIP931": "test v1.3.0(5) còn bug 0/1/2/0"}


def bug(uu_tien, ver="1.3.0 (5)", ngay="2026-12-22T10:00:00.000+0700"):
    return {"key": "AIP931-1", "tao": ngay, "uu_tien": uu_tien, "trang_thai": "Request", "tom_tat": "x",
            "mo_ta": f"Bản {ver}", "versions": []}


def bug_aip931(ma, ngay):
    return [bug("High"), bug("Medium"), bug("Medium"), bug("Highest", ngay="2026-12-21T10:00:00.000+0700")]


def report_voi(**theo_ma):
    """REPORT_MAC_DINH + chu o Thu 3 (t3) cho app: report_voi(AIP919="...")."""
    ra = []
    for x in REPORT_MAC_DINH:
        if x["ten"] in theo_ma and (x["ten"] != "AIP872" or x.get("t2")):    # AIP872 co 2 dong: dien dong cua 2.1.0
            x = {**x, "t3": theo_ma[x["ten"]]}
        ra.append(x)
    return ra


def ke_hoach(tmp_path, plan_rows=None, report_rows=None, tai_bug=bug_aip931, ngay=HOM_NAY, state=None, **k):
    path, _ = tao_sheet(tmp_path / "p.xlsx", plan_rows=plan_rows, report_rows=report_rows)
    return r.ke_hoach(path, ngay, TIN, tai_bug, state or {}, **k)


def theo_ma(kh):
    return {o["ma"]: o for o in kh["o"]}


# ---- loc PIC / Android ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("pic", ["Duyên", "duyen", "DuyenLTA", "Duyên,Mơ", "Nga, DUYÊN", "Lưu Thị An Duyên"])
def test_pic_duyen_khop_khong_phan_biet_hoa_thuong_va_dau(pic):
    assert pl.la_pic_duyen(pic)


@pytest.mark.parametrize("pic", ["Mơ", "Rong", "Nga,Mơ", "", None, "Thảo"])
def test_pic_khac_khong_khop(pic):
    assert not pl.la_pic_duyen(pic)


def test_android_theo_os_hoac_loai_du_an_bo_ios_va_web():
    assert pl.la_android("Android", "") and pl.la_android("", "VSL - Android")
    assert not pl.la_android("iOS", "VSL - IOS") and not pl.la_android("Web", "VSL - IOS")


def test_chi_lay_app_pic_duyen_android_trang_thai_hop_le(tmp_path):
    kh = ke_hoach(tmp_path)
    assert set(theo_ma(kh)) == {"AIP919", "AIP872", "AIP931"}
    # iOS (IIP032), PIC khac (AIP882), trang thai Pending (AIP508), Released hom qua (AIP940): bo han, khong len tin bao
    assert not {b["ma"] for b in kh["bo_qua"]} & {"IIP032", "AIP882", "AIP508", "AIP940"}


def test_released_khong_co_ngay_release_thuc_te_bo_qua_kem_ly_do(tmp_path):
    kh = ke_hoach(tmp_path, plan_rows=[plan("AIP872", "2.1.0", "Duyên", "Released")])
    assert not kh["o"] and "Release thực tế" in kh["bo_qua"][0]["ly_do"]


# ---- chu o --------------------------------------------------------------------------------------------------------
def test_ba_mau_chu():
    assert chu.chu_o("Released", "2.4.0", 25) == "test v2.4.0(25) release"
    assert chu.chu_o("Testing", "2.4.0", 25) == "test v2.4.0(25) doing"
    assert chu.chu_o("Fixing", "2.4.0", 25, [9, 0, 0, 0]) == "test v2.4.0(25) còn bug 9/0/0/0"
    assert chu.chu_o("Testing", "2.4.0", None) == "test v2.4.0 doing"        # chua biet versionCode


def test_trang_thai_khac_khong_co_chu():
    assert chu.chu_o("sẵn build", "2.4.0", 25) is None


# ---- ke hoach -----------------------------------------------------------------------------------------------------
def test_ke_hoach_dung_cot_thu_va_chu(tmp_path):
    kh = ke_hoach(tmp_path)
    assert kh["thu"] == "Thứ 3" and kh["cot"] == "F" and kh["tab"] == TAB
    o = theo_ma(kh)
    assert {m: o[m]["text"] for m in o} == TEXT_DUNG                          # versionCode cao nhat; bug chi tinh hom nay
    assert all(x["o"].startswith("F") and x["hanh_dong"] == "ghi" for x in o.values())
    assert len({x["o"] for x in o.values()}) == 3


def test_app_khong_co_dong_report_khong_tu_them(tmp_path):
    kh = ke_hoach(tmp_path, report_rows=[x for x in REPORT_MAC_DINH if x["ten"] != "AIP919"])
    assert "AIP919" not in theo_ma(kh)
    assert any(b["ma"] == "AIP919" and "không có dòng" in b["ly_do"] for b in kh["bo_qua"])


def test_khong_ghi_de_chu_tay(tmp_path):
    kh = ke_hoach(tmp_path, report_rows=report_voi(AIP919="Test lại luồng onboarding"))
    assert "AIP919" not in theo_ma(kh)
    assert any(b["ma"] == "AIP919" and "chữ tay" in b["ly_do"] for b in kh["bo_qua"])


def test_o_da_dung_noi_dung_thi_khong_ghi_lai(tmp_path):
    kh = ke_hoach(tmp_path, report_rows=report_voi(AIP919=TEXT_DUNG["AIP919"]))
    assert "AIP919" not in theo_ma(kh) and not any(b["ma"] == "AIP919" for b in kh["bo_qua"])


def test_o_do_chinh_bot_viet_lan_truoc_thi_ghi_lai_khi_noi_dung_doi(tmp_path):
    rp = report_voi(AIP919="test v2.4.0(24) doing")
    chu_tay = next(b for b in ke_hoach(tmp_path, report_rows=rp)["bo_qua"] if b["ma"] == "AIP919")
    kh = ke_hoach(tmp_path, report_rows=rp, state={chu_tay["khoa_o"]: "test v2.4.0(24) doing"})
    o = theo_ma(kh)["AIP919"]
    assert o["hanh_dong"] == "ghi" and o["truoc"] == "test v2.4.0(24) doing" and o["text"] == TEXT_DUNG["AIP919"]


def test_fixing_jira_loi_thi_bo_qua_khong_ghi_so_khong(tmp_path):
    def hong(ma, ngay):
        raise RcError("Jira 500")

    kh = ke_hoach(tmp_path, tai_bug=hong)
    assert "AIP931" not in theo_ma(kh) and "AIP919" in theo_ma(kh)            # Testing / Released khong can Jira
    assert any(b["ma"] == "AIP931" and "Jira" in b["ly_do"] for b in kh["bo_qua"])


def test_bug_khong_ghi_version_tinh_khi_app_chi_co_mot_ban_hom_nay(tmp_path):
    kh = ke_hoach(tmp_path, tai_bug=lambda ma, ngay: [{**bug("High"), "mo_ta": ""}])
    assert theo_ma(kh)["AIP931"]["text"] == "test v1.3.0(5) còn bug 0/1/0/0"


def test_cuoi_tuan_khong_ghi(tmp_path):
    with pytest.raises(RcError, match="thứ 2"):
        ke_hoach(tmp_path, ngay=dt.date(2026, 12, 20))


# ---- ghi / dry-run / idempotent ----------------------------------------------------------------------------------
def chay_gia(da_ghi, loi=None):
    goi = []

    def f(cmd, input=None, **k):
        goi.append(input)
        kq = {"ok": True, "da_ghi": da_ghi, "bo_qua": []} if not loi else {"ok": False, "loi": loi}
        return SimpleNamespace(stdout=json.dumps({"result": "KET_QUA: " + json.dumps(kq)}), stderr="", returncode=0)
    f.goi = goi
    return f


def test_dry_run_khong_goi_claude_khong_ghi_state(tmp_path):
    path, _ = tao_sheet(tmp_path / "p.xlsx")

    def cam(*a, **k):
        raise AssertionError("dry-run khong duoc goi Claude")

    kh = r.chay(tmp_path / "out", HOM_NAY, dry_run=True, path=path, tin=TIN, tai_bug=bug_aip931, chay_claude=cam)
    assert len(kh["o"]) == 3
    assert not (tmp_path / "out" / r.TEN_STATE).exists()


def test_ghi_that_gui_dung_o_va_nho_o_do_bot_viet(tmp_path):
    path, _ = tao_sheet(tmp_path / "p.xlsx")
    kh0 = r.chay(tmp_path / "out", HOM_NAY, dry_run=True, path=path, tin=TIN, tai_bug=bug_aip931)
    cac_o = [o["o"] for o in kh0["o"]]
    run = chay_gia(cac_o)
    kh = r.chay(tmp_path / "out", HOM_NAY, path=path, tin=TIN, tai_bug=bug_aip931, chay_claude=run, link=LINK)
    assert len(run.goi) == 1                                                  # 1 lan goi Claude cho ca lo
    for o in kh0["o"]:
        assert o["o"] in run.goi[0] and o["text"] in run.goi[0]
    assert sorted(kh["da_ghi"]) == sorted(cac_o)
    state = json.loads((tmp_path / "out" / r.TEN_STATE).read_text(encoding="utf-8"))
    assert state["o"][f"{TAB}!{kh0['o'][0]['o']}"] == kh0["o"][0]["text"]


def test_chay_lai_khi_o_da_dung_thi_khong_goi_claude(tmp_path):
    path, _ = tao_sheet(tmp_path / "p.xlsx", report_rows=report_voi(**TEXT_DUNG))
    run = chay_gia([])
    kh = r.chay(tmp_path / "out", HOM_NAY, path=path, tin=TIN, tai_bug=bug_aip931, chay_claude=run, link=LINK)
    assert run.goi == [] and kh["da_ghi"] == []


def test_claude_bao_loi_thi_nem_RcError_va_khong_nho_state(tmp_path):
    path, _ = tao_sheet(tmp_path / "p.xlsx")
    with pytest.raises(RcError, match="quyền"):
        r.chay(tmp_path / "out", HOM_NAY, path=path, tin=TIN, tai_bug=bug_aip931,
               chay_claude=chay_gia([], loi="không có quyền"), link=LINK)
    assert not (tmp_path / "out" / r.TEN_STATE).exists()


def test_tom_tat_liet_ke_o_da_ghi_va_app_bo_qua():
    kh = {"thu": "Thứ 3", "ngay": "2026-12-22", "o": [{"ma": "AIP919", "o": "F54", "text": "test v2.4.0(25) doing"}],
          "bo_qua": [{"ma": "AIP931", "ly_do": "Jira lỗi"}], "da_ghi": ["F54"]}
    s = r.tom_tat(kh)
    assert "AIP919" in s and "F54" in s and "test v2.4.0(25) doing" in s and "AIP931" in s and "Jira lỗi" in s
    assert "@" not in s
