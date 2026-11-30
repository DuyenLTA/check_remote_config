"""Tu cham dong mo ta cua case IAA `-01` tu log FA-SVC (thu tu, tat, reload, khoang cach show)."""

from rcr import iaa_cham_dong_mo_ta as mt
from rcr import iaa_cham_log, iaa_nhom

from test_iaa_chay_theo_nhom import DS, LOADING, STYLE, _dong, _log

H, T = LOADING.high.id, LOADING.thuong.id
E0 = 1795109000.0   # gio epoch that: parser chi doc moc `-v epoch` du chu so


def _rec(key, *e):
    return {"key": key, "lines": [{"e": x, "v": "NEEDS_HUMAN"} for x in e]}


def _ev(log):
    return iaa_cham_log.su_kien(log, iaa_nhom.ban_do_unit(DS))


def _chu_ky(t0: float, n: int, giay: float, unit=H) -> list[str]:
    """n chu ky: request -> load fail 1s sau -> request ke tiep sau `giay` s."""
    ra, t = [], E0 + t0
    for _ in range(n):
        ra += [_dong(t, "track_ad_request", unit), _dong(t + 1, "ad_load", unit, "failed")]
        t += 1 + giay
    return ra + [_dong(t, "track_ad_request", unit)]


def test_reload_du_ba_chu_ky_dung_la_pass():
    kq = mt.cham_reload(_ev(_log(*_chu_ky(1, 3, 10.1))), 1, 10)
    assert kq[0] == "PASS" and "3 chu kỳ" in kq[1]


def test_reload_chua_du_chu_ky_hoac_lech_thi_de_claude():
    assert mt.cham_reload(_ev(_log(*_chu_ky(1, 2, 10))), 1, 10) is None
    assert mt.cham_reload(_ev(_log(*_chu_ky(1, 4, 20))), 1, 10) is None   # khong ket luan FAIL tu log


def test_khoang_cach_show_gan_hon_quy_dinh_la_fail_xa_thi_de_claude():
    u = STYLE.high.id

    def show(*t):   # moi lan show co load truoc (log that: inter load lai sau moi lan show)
        return _ev(_log(*[d for x in t for d in (_dong(E0 + x - 2, "ad_load", u), _dong(E0 + x, "ad_show", u))]))
    kq = mt.cham_khoang_cach_show(show(10, 25), 2, 30)
    assert kq[0] == "FAIL" and "15.0s < 30s" in kq[1]
    assert mt.cham_khoang_cach_show(show(10, 50, 95), 2, 30) is None


def test_ket_qua_cham_dung_dong_theo_chu_va_bo_dong_ghep():
    bat = _log(_dong(E0 + 1.0, "track_ad_request", H), _dong(E0 + 1.5, "ad_load", H, "failed"),
               _dong(E0 + 1.6, "track_ad_request", T),
               *_chu_ky(10, 3, 5))
    rec = _rec("IAA-01-01",
               "- Reload mỗi 5 giây cho đến khi next màn",
               "- Thứ tự load ads: load ads high đến thường",
               "- Dừng preload và hiển thị ads khi remote disable ads",
               "- Preload tại màn Chat, reload mỗi 5s",                 # dong ghep: can nhin man -> khong cham
               "Request unit high truoc")                               # dong cuoi: cli_iaa.ket_qua cham
    kq = {n: (k, ly) for _, n, k, ly in mt.ket_qua(DS, {"bat": bat, "tat": _log()}, [rec])}
    assert kq[1][0] == "PASS" and kq[2][0] == "PASS"
    assert kq[3][0] == "PASS" and "'tat'" in kq[3][1]
    assert 4 not in kq and 5 not in kq


def test_dong_tat_khong_cham_khi_luot_bat_chua_toi_vi_tri():
    rec = _rec("IAA-02-01", "- Dừng preload và hiển thị ads khi remote disable ads", "dòng ID")
    assert mt.ket_qua(DS, {"bat": _log(), "tat": _log()}, [rec]) == []


def test_chi_cham_case_01():
    rec = _rec("IAA-01-02", "- Thứ tự load ads: load ads high đến thường", "dòng ID")
    bat = _log(_dong(1.0, "track_ad_request", H))
    assert mt.ket_qua(DS, {"bat": bat}, [rec]) == []
