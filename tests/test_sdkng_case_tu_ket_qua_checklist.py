"""Case SDKNG cua tab 3.7.2 lay ket qua tu ket-qua.json cua checklist Next-Gen cung build."""

from __future__ import annotations

from rcr import cham_tay
from rcr import sdkng_case_tu_ket_qua_checklist as sdkng


def _rec(ma: str, n: int = 2, v: str = "NEEDS_HUMAN", r: str = "tool không tự chạy được") -> dict:
    return {"key": f"3.7.2#{ma}", "verdict": v, "pending": n,
            "lines": [{"v": v, "e": f"kỳ vọng {i}", "r": r} for i in range(n)]}


def _kq(**ket) -> dict:
    return {"ket_qua": [{"ma": m.replace("_", "-").replace("m1-", "1."), "ket": k, "ly_do": f"lý do {m}"}
                        for m, k in ket.items()]}


def test_muc_checklist_khop_thi_case_pass_kem_ma_muc():
    ra, da, con = sdkng.ap([_rec("SDKNG-R02-01")], _kq(HT_01="KHOP", HT_02="KHOP"), cham_tay.cham)
    assert da == ["SDKNG-R02-01"] and not con
    assert ra[0]["verdict"] == "PASS" and ra[0]["pending"] == 0
    assert "HT-01 Khớp" in ra[0]["lines"][0]["r"] and sdkng.DAU in ra[0]["lines"][1]["r"]


def test_mot_muc_sai_thi_case_fail():
    ra, _, _ = sdkng.ap([_rec("SDKNG-R02-01")], _kq(HT_01="KHOP", HT_02="SAI"), cham_tay.cham)
    assert ra[0]["verdict"] == "FAIL"


def test_muc_con_do_tay_hoac_thieu_thi_case_cho_do_tay():
    ra, da, con = sdkng.ap([_rec("SDKNG-R02-01"), _rec("SDKNG-R04-02")], _kq(HT_01="KHOP", HT_02="DO_TAY"),
                           cham_tay.cham)
    assert not da and con == ["SDKNG-R02-01", "SDKNG-R04-02"]
    assert all(r["verdict"] == "NEEDS_HUMAN" for r in ra)


def test_case_khong_co_muc_checklist_giu_cho_do_tay():
    ra, da, con = sdkng.ap([_rec("SDKNG-R01-04")], _kq(m1_1="KHOP"), cham_tay.cham)
    assert con == ["SDKNG-R01-04"] and ra[0]["verdict"] == "NEEDS_HUMAN"


def test_moi_muc_ngoai_pham_vi_thi_case_ngoai_pham_vi():
    ra, _, _ = sdkng.ap([_rec("SDKNG-S08-01")], _kq(m1_8="KHONG_AP_DUNG"), cham_tay.cham)
    assert ra[0]["verdict"] == "KHONG_AP_DUNG"


def test_nap_lai_sau_do_tay_checklist_cap_nhat_dong_da_dien_nhung_giu_dong_nguoi_cham():
    ra, _, _ = sdkng.ap([_rec("SDKNG-R05-01", n=1)], _kq(HT_04="KHOP"), cham_tay.cham)
    ra, _, _ = sdkng.ap(ra, _kq(HT_04="SAI"), cham_tay.cham)
    assert ra[0]["verdict"] == "FAIL"
    nguoi = cham_tay.cham(_rec("SDKNG-R05-03", n=1), [1], "FAIL", "đo tay thấy app open đè inter")
    ra, da, _ = sdkng.ap([nguoi], _kq(HT_05="KHOP"), cham_tay.cham)
    assert not da and ra[0]["verdict"] == "FAIL"


def test_case_khong_phai_sdkng_khong_dung_toi():
    rec = _rec("SDK361-R01-01")
    ra, da, con = sdkng.ap([rec], _kq(m1_1="KHOP"), cham_tay.cham)
    assert ra == [rec] and not da and not con


def test_bang_map_chi_tro_muc_checklist_tool_cham():
    co = {"1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7", "1.8"} | {f"EV-{i:02d}" for i in (*range(1, 14), *range(20, 28))}
    co |= {f"HT-{i:02d}" for i in range(1, 12)} | {f"HV-{i:02d}" for i in range(1, 10)}
    assert {m for mas in sdkng.MAP.values() for m in mas} <= co
