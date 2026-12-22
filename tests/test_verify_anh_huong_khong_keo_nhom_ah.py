"""Verify: vung anh huong = cho BAN FIX dung toi, KHONG phai nhom AH (anh huong SDK moi) cua tab TC (user chot 21/12/2026).
Du lieu that: AIP872 2.4.0 / SDK 3.7.2 - tab "TC SDK 3.7.2" co 64 case chay duoc, gom ca 12 case SDK372-AH*."""

from __future__ import annotations

import json
from pathlib import Path

from rcr import bot_chay_claude as bcc
from rcr import cli_check
from rcr import verify_anh_huong as ah

KEYS_AIP872 = (
    ["3.7.2#SDK361-R01-01", "3.7.2#SDK361-RG01-01", "3.7.2#SDK361-S03-01", "3.7.2#SDK361-SG01-01"]
    + ["3.7.2#SDK372-AH01-01", "3.7.2#SDK372-AH01-02", "3.7.2#SDK372-AH01-03", "3.7.2#SDK372-AH04-01",
       "3.7.2#SDK372-AH05-01", "3.7.2#SDK372-AH05-02", "3.7.2#SDK372-AH05-03", "3.7.2#SDK372-AH06-01",
       "3.7.2#SDK372-AH07-01", "3.7.2#SDK372-AH07-02", "3.7.2#SDK372-AH07-03", "3.7.2#SDK372-AH07-04"])
BUG = [{"key": "AIP872-150", "case": "3.7.2#SDK361-RG01-01"}]


def test_nhan_dien_case_nhom_ah():
    assert all(ah.la_case_ah(k) for k in KEYS_AIP872[4:])
    assert not any(ah.la_case_ah(k) for k in KEYS_AIP872[:4])
    assert not ah.la_case_ah("EV-05") and not ah.la_case_ah("HT-01") and not ah.la_case_ah("sub#12")
    assert not ah.la_case_ah("3.7.2#SDKNG-S06-01")


def test_bo_case_ah_giu_case_bug_va_case_khong_ah():
    giu, bo = ah.bo_case_ah(KEYS_AIP872, BUG)
    assert giu == KEYS_AIP872[:4] and bo == KEYS_AIP872[4:]


def test_bug_nam_trong_case_ah_thi_giu_chinh_case_do():
    bug = [{"key": "AIP872-151", "case": "3.7.2#SDK372-AH05-02"}]
    giu, bo = ah.bo_case_ah(KEYS_AIP872, bug)
    assert "3.7.2#SDK372-AH05-02" in giu and len(bo) == 11


def test_cli_check_verify_loai_ah_khoi_case_chay(monkeypatch):
    monkeypatch.setenv(ah.ENV_CASE_BUG, "3.7.2#SDK361-RG01-01")
    ra, bo = cli_check.loc_case_verify(",".join(KEYS_AIP872))
    assert ra == ",".join(KEYS_AIP872[:4]) and len(bo) == 12
    monkeypatch.delenv(ah.ENV_CASE_BUG)               # luot check thuong: giu nguyen
    assert cli_check.loc_case_verify(",".join(KEYS_AIP872)) == (",".join(KEYS_AIP872), [])


def test_prompt_verify_chi_vung_ban_fix_va_cam_nhom_ah():
    _, p = bcc.lenh("pkg.a", "S1", ["3.7.2#SDK361-RG01-01"], verify_bugs=BUG)
    assert "KHONG lay case nhom AH" in p and "SDKxxx-AHyy-zz" in p
    assert "KHONG chay lai gan het bo" in p


def test_doc_anh_huong_bo_case_ah_cua_ket_qua():
    ds = [{"case": k, "ly_do": "x", "verdict": "PASS", "thuc_te": "ok"} for k in KEYS_AIP872]
    giu = ah.loc_anh_huong(ds, BUG)
    assert [c["case"] for c in giu] == [k for k in KEYS_AIP872[:4] if k != BUG[0]["case"]]      # case cua chinh bug khong tinh la anh huong


def test_chay_verify_dat_env_case_bug(monkeypatch):
    assert bcc.moi_truong(BUG)[ah.ENV_CASE_BUG] == "3.7.2#SDK361-RG01-01"
    assert ah.ENV_CASE_BUG not in bcc.moi_truong([])


def test_case_bug_khac_dang_voi_case_chay_van_khop_theo_khoa_chuan_hoa(monkeypatch):
    # Hop thu Jira ghi case khong tien to tab / khac hoa thuong / co khoang trang: case AH cua chinh bug van phai giu.
    for dang in ("SDK372-AH05-02", "sdk372-ah05-02", " 3.7.2#SDK372-AH05-02 ", "3.7.2#SDK372-AH05- 02"):
        bug = [{"key": "AIP872-152", "case": dang}]
        giu, bo = ah.bo_case_ah(KEYS_AIP872, bug)
        assert "3.7.2#SDK372-AH05-02" in giu and len(bo) == 11, dang
        assert ah.loc_anh_huong([{"case": "3.7.2#SDK372-AH05-02"}, {"case": "3.7.2#SDK372-AH01-01"}], bug) == []
        assert ah.loc_bugs([{"case": "3.7.2#SDK372-AH05-02"}, {"case": "3.7.2#SDK361-R01-01"}], bug) == [
            {"case": "3.7.2#SDK361-R01-01"}]
    monkeypatch.setenv(ah.ENV_CASE_BUG, "SDK372-AH05-02")
    ra, bo = cli_check.loc_case_verify(",".join(KEYS_AIP872))
    assert "3.7.2#SDK372-AH05-02" in ra.split(",") and len(bo) == 11
