"""Test cot "Phạm vi" (Round 1 / Diện rộng) va bo loc `--dien-rong`. Thuan du lieu, khong can device.

Diem phai gac:
  - loader map cot "Phạm vi" theo TEN, o cuoi bang (khong lam lech cot khac)
  - loc giu dung case Diện rộng, bo Round 1; chuan hoa dau / hoa thuong / khoang trang
  - tab khong co cot -> giu nguyen + ghi chu; case de trong o Phạm vi -> van chay
  - dong "Tiep noi" van thua Test Data truoc khi loc
"""

from __future__ import annotations

from rcr.tc_loader import parse_rows
from rcr.tc_pham_vi import chuan_hoa, loc_dien_rong

HEADER = ("TC ID", "Feature", "Test Description", "Sub-scenario", "User State", "Test Data",
          "Precondition", "Action", "Expected Result", "Actual Result", "PASS/FAIL", "Phạm vi")


def dong(ma, pham_vi, test_data="k_a=true", pre="1. Clear data."):
    return (ma, "F", "D", "s", "new_user", test_data, pre, "1. Mo app.", "1. Thay ad.", "", "", pham_vi)


def doc(*data):
    return parse_rows([("spec",) + ("",) * 11, HEADER, *data], "t")


def test_loader_doc_cot_pham_vi_theo_ten():
    cases = doc(("▌ R01 · nhom",) + ("",) * 11, dong("SDK-R01-01", "Diện rộng"), dong("SDK-S01-01", "Round 1"))
    assert [c.scope for c in cases] == ["Diện rộng", "Round 1"]
    assert cases[0].precondition == "1. Clear data."  # cot khac khong bi lech


def test_loader_tab_khong_co_cot_pham_vi_thi_scope_rong():
    header = HEADER[:-1]
    cases = parse_rows([header, dong("SDK-R01-01", "")[:-1]], "t")
    assert cases[0].scope == ""


def test_chuan_hoa_bo_dau_hoa_thuong_khoang_trang():
    assert chuan_hoa("Diện rộng") == "dien rong"
    assert chuan_hoa("  DIỆN   RỘNG ") == "dien rong"
    assert chuan_hoa("Round 1") == "round 1"


def test_loc_giu_dien_rong_bo_round_1():
    cases = doc(dong("A-01", "Diện rộng"), dong("A-02", "Round 1"), dong("A-03", "dien rong"))
    giu, notes = loc_dien_rong([("tab", c) for c in cases])
    assert [c.n for _, c in giu] == ["A-01", "A-03"]
    assert "giữ 2/3" in notes[0] and "bỏ 1" in notes[0]


def test_tab_chua_phan_loai_giu_nguyen_va_noi_ro():
    phan_loai = doc(dong("A-01", "Diện rộng"), dong("A-02", "Round 1"))
    chua = doc(dong("B-01", ""), dong("B-02", ""))
    giu, notes = loc_dien_rong([("tab A", c) for c in phan_loai] + [("tab B", c) for c in chua])
    assert [c.n for _, c in giu] == ["A-01", "B-01", "B-02"]
    assert any("tab B" in n and "chưa có cột Phạm vi" in n for n in notes)


def test_case_de_trong_pham_vi_o_tab_da_phan_loai_van_chay():
    cases = doc(dong("A-01", "Diện rộng"), dong("A-02", ""), dong("A-03", "Round 1"))
    giu, notes = loc_dien_rong([("tab", c) for c in cases])
    assert [c.n for _, c in giu] == ["A-01", "A-02"]
    assert any("để trống Phạm vi" in n for n in notes)


def test_checkpoint_tiep_noi_thua_test_data_truoc_khi_loc():
    cases = doc(
        dong("A-01", "Diện rộng", test_data="k_a=true"),
        dong("A-02", "Diện rộng", test_data="", pre="1. Tiếp nối A-01 (cùng lượt, không clear data)."),
    )
    giu, _ = loc_dien_rong([("tab", c) for c in cases])
    assert giu[1][1].test_data == "k_a=true"


# ---- tu chon pham vi theo danh sach ban SDK da pass round 1 ----

import pytest

from rcr.models import RcError
from rcr.tc_pham_vi import chon_pham_vi, da_pass_round_1

DS = ["3.5.4", "3.6.1"]


def test_ban_da_pass_round_1_thi_tu_chay_dien_rong():
    chay, ghi = chon_pham_vi("3.6.1", False, False, DS)
    assert chay and "đã pass round 1" in ghi


def test_hau_to_alpha_van_tinh_la_cung_ban():
    assert da_pass_round_1("3.5.4-alpha02", DS)


def test_ban_chua_pass_thi_chay_het():
    for sdk in ("3.7.3", "3.6.2", "3.5.5"):
        chay, ghi = chon_pham_vi(sdk, False, False, DS)
        assert not chay and "chưa pass round 1" in ghi


def test_khong_biet_ban_sdk_thi_chay_het():
    assert chon_pham_vi("", False, False, DS)[0] is False


def test_ep_round_1_thang_danh_sach_va_ep_dien_rong_thang_ban_chua_pass():
    assert chon_pham_vi("3.6.1", False, True, DS)[0] is False
    assert chon_pham_vi("3.7.3", True, False, DS)[0] is True


def test_ep_ca_hai_co_thi_bao_loi():
    with pytest.raises(RcError):
        chon_pham_vi("3.6.1", True, True, DS)


def test_file_danh_sach_that_co_3_5_4_va_3_6_1():
    assert da_pass_round_1("3.5.4") and da_pass_round_1("3.6.1") and not da_pass_round_1("3.7.3")
