"""Chia case thanh don vi (chuoi nguyen khoi) + nhan dien case can giu khoa RC."""

from rcr.chia_luot_don_vi import can_giu_rc_ca_case, chia


def _runnable():
    def c(pre=""):
        return {"precondition": pre, "actions": (), "expects": ()}
    return {
        "R01-01": c(), "R01-02": c("Tiếp nối R01-01"), "R01-03": c("Tiếp nối R01-02"),
        "R02-01": c(), "R03-01": c(),
        "R04-02": c("Tiếp nối R04-01"),   # dau chuoi R04-01 khong co trong runnable lan nay
    }


def test_chuoi_ba_case_va_hai_case_le():
    r = _runnable()
    assert chia(["R01-01", "R02-01", "R01-02", "R03-01", "R01-03"], r) == [
        ["R01-01", "R01-02", "R01-03"], ["R02-01"], ["R03-01"]]


def test_thieu_dau_chuoi_thanh_don_vi_rieng():
    r = _runnable()
    assert chia(["R01-02", "R01-03", "R02-01"], r) == [["R01-02", "R01-03"], ["R02-01"]]
    assert chia(["R04-02"], r) == [["R04-02"]]


def test_case_go_sai_giu_nguyen_va_bo_trung():
    assert chia(["XX-99", "R02-01", "R02-01"], _runnable()) == [["XX-99"], ["R02-01"]]


def _case(pre="", actions=(), **kw):
    return {"precondition": pre, "actions": actions, **kw}


def test_giu_rc_khi_an_mo_lai_kill_launch():
    assert can_giu_rc_ca_case(_case(actions=("Nhấn Home, chờ 10s", "Mở lại app")))
    assert can_giu_rc_ca_case(_case(actions=("Kill app, mở lại",)))
    assert can_giu_rc_ca_case(_case(actions=("Quan sát LFO1", "Mở app vào Home")))   # mo app SAU buoc khac = mo lai
    assert can_giu_rc_ca_case(_case(actions=("Mở lại app", "Ở LFO1 10 giây.")))
    assert can_giu_rc_ca_case(_case(actions=("Mở lại từ Recent",)))
    assert can_giu_rc_ca_case(_case(runtime=True))
    assert can_giu_rc_ca_case(_case(pre="Tắt mạng trước khi mở app"))


def test_khong_giu_rc_khi_case_thuan_quan_sat():
    assert not can_giu_rc_ca_case(_case(pre="User free", actions=("Quan sát màn LFO1",)))


def test_mo_app_o_dau_case_la_lan_mo_dau_khong_giu_rc_ca_case():
    # TC 3.7.3 CFG: "Mở app." roi "Ở LFO1 30 giây." - tool da mo san app, buoc dau noop
    assert not can_giu_rc_ca_case(_case(actions=("Mở app.", "Ở LFO1 30 giây.")))
    assert not can_giu_rc_ca_case(_case(actions=("Mở app vào Home",)))
