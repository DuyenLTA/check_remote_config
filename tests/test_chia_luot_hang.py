"""Hang don vi dung chung: lay khong trung giua nhieu tien trinh, thu hoi don vi cua tien trinh bi kill."""

import multiprocessing as mp
import time

import pytest

from rcr import chia_luot_hang as h


def _tao(tmp_path, n=4):
    d = tmp_path / "luot"
    h.tao(d, {"package": "p"}, [[f"K{i}"] for i in range(n)], [i % 2 == 0 for i in range(n)])
    return d


def _tho_lay(d, serial, so_lan, ra):
    for _ in range(so_lan):
        u = h.lay(d, serial)
        if u is None:
            break
        ra.put(u["id"])
        u["khoa"].nha()
        h.xong(d, u["id"])


def _tho_giu(d, serial, san_sang):
    u = h.lay(d, serial)
    san_sang.put(u["id"])
    time.sleep(120)


def test_tao_lay_xong_tien_do(tmp_path):
    d = _tao(tmp_path, 3)
    u = h.lay(d, "A")
    assert u["keys"] == ["K0"] and u["giu_rc"] is True and u["serial"] == "A"
    with u["khoa"]:
        assert h.tien_do(d) == {"tong": 3, "xong": 0, "chay": {"A": 1}, "cho": 2}
    h.xong(d, u["id"])
    assert h.tien_do(d)["xong"] == 1
    nho = h.lay(d, "B", loc=lambda x: not x["giu_rc"])
    assert nho["keys"] == ["K1"]
    nho["khoa"].nha()


def test_het_viec_tra_none(tmp_path):
    d = _tao(tmp_path, 1)
    u = h.lay(d, "A")
    assert h.lay(d, "B") is None          # don vi dang chay con nguoi giu -> khong thu hoi
    u["khoa"].nha()


def test_dung_co_nha_may(tmp_path):
    d = _tao(tmp_path, 1)
    assert not h.bi_dung(d, "A")
    h.dat_dung(d, "A")
    assert h.bi_dung(d, "A") and not h.bi_dung(d, "B")


def test_con_song_theo_leader_lock(tmp_path):
    d = _tao(tmp_path, 1)
    assert h.con_song(d)
    h.nha_leader(d)
    assert not h.con_song(d)


def test_hai_tien_trinh_lay_khong_trung(tmp_path):
    d = _tao(tmp_path, 50)
    ctx = mp.get_context("spawn")
    q = ctx.Queue()
    ps = [ctx.Process(target=_tho_lay, args=(d, s, 50, q)) for s in ("A", "B")]
    for p in ps:
        p.start()
    for p in ps:
        p.join(120)
        assert p.exitcode == 0
    ids = [q.get(timeout=5) for _ in range(50)]
    assert sorted(ids) == list(range(50))
    assert h.tien_do(d)["xong"] == 50


def test_tien_trinh_bi_kill_nha_don_vi(tmp_path):
    d = _tao(tmp_path, 2)
    ctx = mp.get_context("spawn")
    q = ctx.Queue()
    p = ctx.Process(target=_tho_giu, args=(d, "A", q), daemon=True)
    p.start()
    try:
        assert q.get(timeout=60) == 0
        assert h.lay(d, "B")["id"] == 1       # don vi 0 con nguoi giu -> lay don vi 1
        p.kill()
        p.join(30)
        u = h.lay(d, "B")
        assert u is not None and u["id"] == 0 and u["serial"] == "B"   # thu hoi tu nguoi da chet
        u["khoa"].nha()
    finally:
        if p.is_alive():
            p.kill()


def test_cho_khoa_het_han(tmp_path):
    from rcr.bot_hang_doi import cho_khoa
    with cho_khoa(tmp_path / "x.lock", 1):
        with pytest.raises(TimeoutError):
            with cho_khoa(tmp_path / "x.lock", 0.3, nhip=0.05):
                pass
