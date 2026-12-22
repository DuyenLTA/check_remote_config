"""Tim bang "Công việc hàng ngày" theo tieu de gop (khong hardcode toa do) + map app theo ma."""

import openpyxl
import pytest

from rcr import report_hang_ngay_bang as b
from report_hang_ngay_mau import REPORT_MAC_DINH, report, tao_sheet


def _ws(tmp_path, **k):
    path, dau = tao_sheet(tmp_path / "p.xlsx", **k)
    return openpyxl.load_workbook(path, data_only=True).worksheets[0], dau


def test_tim_bang_qua_tieu_de_gop_khong_hardcode(tmp_path):
    ws, dau = _ws(tmp_path)
    bang = b.tim_bang(ws)
    assert bang.cot_thu == {0: 5, 1: 6, 2: 7, 3: 8, 4: 9}      # E..I = Thu 2..Thu 6
    assert bang.cot_ten == 4                                   # "Tên dự án" cua BANG REPORT (khong phai cot cua bang plan)
    assert bang.dong_dau == dau - 1                            # du lieu bat dau ngay duoi dong Thu 2..Thu 6


def test_bang_o_vi_tri_khac_van_tim_duoc(tmp_path):
    from report_hang_ngay_mau import PLAN_MAC_DINH
    ws, dau = _ws(tmp_path, plan_rows=PLAN_MAC_DINH * 3)       # plan dai hon -> bang report tut xuong
    bang = b.tim_bang(ws)
    assert b.tim_dong(ws, bang, "AIP919", "2.4.0")[0] >= dau - 1


def test_khong_co_bang_tra_none(tmp_path):
    wb = openpyxl.Workbook()
    wb.active["A1"] = "khong co gi"
    assert b.tim_bang(wb.active) is None


def test_map_app_theo_ma_trong_ten(tmp_path):
    ws, dau = _ws(tmp_path)
    bang = b.tim_bang(ws)
    row, ly_do = b.tim_dong(ws, bang, "AIP919", "2.4.0")
    assert ws.cell(row, 4).value == "AIP919" and ly_do == ""
    row, _ = b.tim_dong(ws, bang, "IIP032", "7.9.8")           # "[IIP032] Artimind"
    assert ws.cell(row, 4).value == "[IIP032] Artimind"


def test_app_khong_co_dong_thi_khong_tu_them(tmp_path):
    ws, _ = _ws(tmp_path)
    row, ly_do = b.tim_dong(ws, b.tim_bang(ws), "AIP999", "1.0.0")
    assert row is None and "không có dòng" in ly_do


def test_app_nhieu_dong_chon_theo_version_da_ghi_trong_dong(tmp_path):
    ws, _ = _ws(tmp_path)                                      # AIP872: dong co "v2.1.0" va dong trong
    bang = b.tim_bang(ws)
    r21, _ = b.tim_dong(ws, bang, "AIP872", "2.1.0")
    assert "v2.1.0" in ws.cell(r21, 5).value
    r22, _ = b.tim_dong(ws, bang, "AIP872", "2.2.0")           # version moi -> dong trong con lai
    assert r22 != r21 and ws.cell(r22, 5).value is None


def test_nhieu_dong_khong_phan_biet_duoc_thi_bo_qua(tmp_path):
    ws, _ = _ws(tmp_path, report_rows=[report("AIP872"), report("AIP872")])
    row, ly_do = b.tim_dong(ws, b.tim_bang(ws), "AIP872", "2.2.0")
    assert row is None and "nhiều dòng" in ly_do
