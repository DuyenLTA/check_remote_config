"""Thieu moc log vao / ra man cho: dong do gio ra NEEDS_HUMAN kem ly do, khong FAIL voi so am / so epoch."""
from rcr.gen_ngam_cham import So
from rcr.gen_ngam_nhom_chung_2 import _dem_ok
from rcr.gen_ngam_nhom_dau import _kc, _s, trong, va


def test_thieu_moc_thi_khoang_cach_khong_do_duoc():
    assert _kc(1796715907.1, 0.0) is None
    assert _kc(0.0, 100.0) is None
    assert _kc(115.0, 100.0) == 15.0
    assert "không bắt được mốc" in _s(None)
    assert trong(None, 14.5, 15.6) is None and trong(15.0, 14.5, 15.6) is True


def test_va_sai_that_van_fail_con_khong_do_duoc_thi_none():
    assert va(False, None) is False          # khong hien ads thuong: FAIL that du thieu moc
    assert va(True, None) is None
    assert va(True, True) is True


def test_so_ghi_none_la_needs_human():
    so = So()
    so.ghi("GEN-R02-02", "Giây 15", None, "x")
    assert so.dong["GEN-R02-02"][0][1] is None


def test_dem_popup_thieu_moc_vao_la_khong_do_duoc():
    dat, ly = _dem_ok({"dem": {"loi": "không có khung popup / mốc rời màn chờ để đo"}, "log_vao": 0.0})
    assert dat is None and "không đo được" in ly
