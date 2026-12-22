"""FAIL trong file luot ma Claude khong dua vao `bugs` -> bot tu them vao menu nhap bug; FAIL cung loi gom MOT muc
(AIP919 2.4.0: 16 FAIL, Claude chi co 3 bug)."""

import json
import time

from rcr import bot_bug_tu_file_luot as b
from rcr import bot_chay_claude, bot_gom_fail_cung_loi as gom

PKG = "com.nxl.aivideo"
TAY = "bàn tay hướng dẫn lottieHandPoint không có trên LFO1"


def _rec(key, verdict="FAIL", r=None):
    r = r or f"lỗi riêng của {key}: không khớp kỳ vọng"
    return {"key": key, "label": key, "verdict": verdict,
            "steps": [{"s": "Bấm Next", "k": "tap"}],
            "lines": [{"e": "kỳ vọng", "v": verdict, "r": r}]}


def _luot(out, records):
    out.mkdir(exist_ok=True)
    (out / f"run-{PKG}-S.luot.json").write_text(json.dumps({"package": PKG, "records": records}), encoding="utf-8")


def _kq(bugs):
    return {"trang_thai": "XONG", "link": "", "tom_tat": "xong", "bugs": bugs}


def _them(kq, out, **kw):
    return b.bo_sung_fail_chua_xep(kq, out, PKG, time.time() - 100, **kw)


def test_16_fail_3_bug_khac_dang_ten_them_13_muc(tmp_path):
    out = tmp_path / "out"
    _luot(out, [_rec(f"3.6.1#C{i:02d}") for i in range(16)] + [_rec("3.6.1#PASS-1", "PASS")])
    claude = [{"case": "c00"}, {"case": " C 01 "}, {"case": "3.6.1#C02"}]       # thieu tien to, hoa thuong, khoang trang
    kq = _them(_kq(bot_chay_claude.doc_bugs(claude)), out)
    moi = kq["bugs"][3:]
    assert len(kq["bugs"]) == 16 and len(moi) == 13
    assert all(x["tieu_de"].startswith(b.NHAN_CHUA_XEP) for x in moi)
    assert "13 FAIL chưa xếp đã thêm vào menu bug" in kq["tom_tat"]


def test_idempotent_va_khong_fail_thi_giu_nguyen(tmp_path):
    out = tmp_path / "out"
    _luot(out, [_rec("A"), _rec("B", "PASS")])
    kq = _them(_kq([]), out)
    assert [x["case"] for x in kq["bugs"]] == ["A"]
    assert _them(kq, out) is kq
    ok = _kq([{"case": "A"}])
    assert _them(ok, out) is ok


def test_khong_vuot_max_bug_ghi_so_bi_cat(tmp_path):
    out = tmp_path / "out"
    _luot(out, [_rec(f"F{i:02d}") for i in range(30)])
    kq = _them(_kq([{"case": "Z1"}]), out)
    assert len(kq["bugs"]) == bot_chay_claude.MAX_BUG
    assert f"{30 - (bot_chay_claude.MAX_BUG - 1)} mục FAIL khác bị cắt" in kq["tom_tat"]


def test_verify_khong_log_lai_bug_dang_verify_va_case_ah(tmp_path):
    out = tmp_path / "out"
    _luot(out, [_rec("3.6.1#SDK361-RG01-04"), _rec("3.6.1#SDK361-AH01-01"), _rec("3.6.1#SDK361-RG09-01")])
    us = [{"key": "VTP-1", "case": "SDK361-RG01-04"}]
    kq = _them(_kq([]), out, verify_bugs=us)
    assert [x["case"] for x in kq["bugs"]] == ["3.6.1#SDK361-RG09-01"]


def test_luot_loi_khong_dong_vao(tmp_path):
    out = tmp_path / "out"
    _luot(out, [_rec("A")])
    kq = {"trang_thai": "LOI", "bugs": []}
    assert _them(kq, out) is kq


# --- Du lieu AIP919 2.4.0 (loi that trong out/run-aivideo-final.luot.json) ---

def _ck(key, ma_sai):
    r = f"Tool chấm tay: theo checklist Next-Gen (EV-05 Khớp: 5/5 ok; {ma_sai} Sai: lệch số liệu)"
    return _rec(f"3.7.2#{key}", r=r)


AIP919_CHECKLIST = [_ck("SDKNG-R02-01", "HT-01"), _ck("SDKNG-R09-01", "HT-01"), _ck("SDKNG-R02-03", "EV-09"),
                    _ck("SDKNG-R03-05", "EV-10"), _ck("SDKNG-R08-01", "EV-10")]
AIP919_CON_LAI = [
    _rec("3.7.2#SDKNG-R01-04", r="Claude chấm tay: FOR_TESTER_CONFIG (tester mode, release 2.4.0): Version Lib Ads cũ"),
    _rec("3.7.2#SDK361-RG01-04", r="LFO1 buttonLanguageNext enabled=false (kỳ vọng tắt); " + TAY
         + "; chọn ngôn ngữ xong (LFO2) buttonLanguageNext enabled=true"),
    _rec("3.7.2#SDK361-RG01-08", r="đang ở VslTemplate4OnboardingActivity trang 3, kỳ vọng trang 4"),
    _rec("3.7.2#SDK361-RG08-04", r="đã đưa app ra nền và mở lại nhưng không có request nào của ad resume 502"),
    _rec("3.7.2#SDK361-RG09-01", r=TAY), _rec("3.7.2#SDK361-SG06-01", r=TAY), _rec("3.7.2#SDK361-SG07-01", r=TAY),
    _rec("3.7.2#SDK372-AH04-01", r="vẫn có request của `306_onb5_n_inter` (*****968); "
         "không request nào của `306_onb5_n_inter_high`"),
    _rec("3.7.2#SDK372-AH05-01", r="vẫn có request interstitial của 301_onb1_o_inter_high"),
    _rec("3.7.2#SDK372-AH05-02", r="không request nào của `301_onb1_o_inter_high`; "
         "vẫn có request của `301_onb1_o_inter` (*****409)"),
    _rec("3.7.2#SDK372-AH07-04", r="sau bước cuối đang ở VslTemplate4QuestionActivity, không phải MainActivity"),
]
BUG_CLAUDE = [{"case": "SDKNG-HT-01"}, {"case": "SDKNG-EV-09"}, {"case": "SDKNG-EV-10"}]


def _aip919(out):
    _luot(out, AIP919_CHECKLIST + AIP919_CON_LAI + [_rec("3.7.2#OK", "PASS")])


def _ten(x):
    return x["case"].split("#")[-1]


def test_aip919_menu_gom_4_case_cursor_thanh_1_muc(tmp_path):
    out = tmp_path / "out"
    _aip919(out)
    kq = _them(_kq(bot_chay_claude.doc_bugs(BUG_CLAUDE)), out)
    moi = kq["bugs"][3:]
    assert [_ten(x) for x in moi] == ["SDKNG-R01-04", "SDK361-RG01-04", "SDK361-RG01-08", "SDK361-RG08-04",
                                      "SDK372-AH04-01", "SDK372-AH05-01", "SDK372-AH05-02", "SDK372-AH07-04"]
    cursor = moi[1]
    assert [c.split("#")[1] for c in cursor["cases"]] == ["SDK361-RG01-04", "SDK361-RG09-01", "SDK361-SG06-01",
                                                          "SDK361-SG07-01"]
    assert "lottieHandPoint không có trên LFO1" in cursor["tieu_de"] and "(4 case)" in cursor["tieu_de"]
    assert all("cases" not in x for x in moi if x is not cursor)       # unit khac / kieu sai khac van rieng
    assert "11 FAIL chưa xếp đã thêm vào menu bug (gom thành 8 mục)" in kq["tom_tat"]


def test_aip919_bug_khai_cases_gop_thi_khong_them_lai(tmp_path):
    out = tmp_path / "out"
    _aip919(out)
    bugs = bot_chay_claude.doc_bugs([
        {"case": "Gộp HT", "cases": ["SDKNG-R02-01", "3.7.2#SDKNG-R09-01"]},
        {"case": "Gộp EV", "cases": ["sdkng-r02-03", "SDKNG-R03-05", " SDKNG-R08-01 "]}])
    assert bugs[0]["cases"] == ["SDKNG-R02-01", "3.7.2#SDKNG-R09-01"]
    kq = _them(_kq(bugs), out)
    assert len(kq["bugs"][2:]) == 8


def test_fail_cung_loi_voi_bug_claude_noi_vao_cases_cua_bug(tmp_path):
    out = tmp_path / "out"
    _aip919(out)
    bugs = bot_chay_claude.doc_bugs(BUG_CLAUDE + [{"case": "3.7.2#SDK361-RG09-01"}])
    kq = _them(_kq(bugs), out)
    bug_tay = kq["bugs"][3]
    assert [c.split("#")[1] for c in bug_tay["cases"]] == ["SDK361-RG01-04", "SDK361-SG06-01", "SDK361-SG07-01"]
    assert not any("SG06-01" in x["case"] for x in kq["bugs"][4:])
    assert "3 FAIL cùng lỗi với bug Claude đã có" in kq["tom_tat"]


def test_chu_ky_khong_gom_khac_unit_va_khac_kieu_sai():
    rs = {x["key"]: x for x in AIP919_CON_LAI}
    nhom = gom.gom(list(rs.values()))
    ten = [sorted(k.split("#")[1] for k in (r["key"] for r in n)) for n in nhom]
    assert ["SDK372-AH04-01"] in ten and ["SDK372-AH05-01"] in ten and ["SDK372-AH05-02"] in ten
    assert len(nhom) == 8


def test_doc_bugs_khong_cases_thi_khong_them_truong():
    assert "cases" not in bot_chay_claude.doc_bugs([{"case": "A", "cases": "khong phai list"}])[0]


def test_tin_goc_verify_hien_dong_chua_xep():
    from rcr import bot_verify_jira as v
    kq = {"trang_thai": "XONG", "cases": [], "dong_chua_xep": ["2 FAIL chưa xếp đã thêm vào menu bug"]}
    assert "2 FAIL chưa xếp đã thêm vào menu bug" in v.tin_tom_tat_verify({"verify": []}, kq)


def test_cung_chu_ky_nhung_khac_loai_case_thi_khong_gom():
    """TC (SDK361-*), checklist (SDKNG-*) va IAA khong gom chung: verify chi chay lai case cung loai voi case chinh."""
    rs = [_rec("3.7.2#SDK361-RG09-01", r=TAY), _rec("3.7.2#SDK361-SG06-01", r=TAY),
          _rec("IAA-01-01", r=TAY), _rec("EV-09", r=TAY)]
    nhom = gom.gom(rs)
    ten = sorted(sorted(r["key"] for r in n) for n in nhom)
    assert ten == [["3.7.2#SDK361-RG09-01", "3.7.2#SDK361-SG06-01"], ["EV-09"], ["IAA-01-01"]]


def test_noi_vao_bug_claude_chi_khi_cung_loai_case(tmp_path):
    out = tmp_path / "out"
    _luot(out, [_rec("3.7.2#SDK361-RG09-01", r=TAY), _rec("IAA-01-01", r=TAY)])
    kq = _them(_kq([{"case": "3.7.2#SDK361-RG09-01"}]), out)
    assert "cases" not in kq["bugs"][0]                            # IAA khong bi nuot vao bug TC
    assert [x["case"] for x in kq["bugs"][1:]] == ["IAA-01-01"]
