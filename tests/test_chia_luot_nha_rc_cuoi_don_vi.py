"""Cuoi don vi cua luot chia: tra key RC hong khong giet luot, cua so tu mo khong giu khoa, khong go key ngoai khoa."""

from __future__ import annotations

import asyncio
import contextlib
import json
from types import SimpleNamespace

import pytest
from test_khoa_rc import PKG, Server

from rcr import chia_luot_hang, chia_luot_leader, khoa_rc, khoa_rc_cua_so as cs, rc_firebase as f
from rcr.models import RcError


class ServerHong(Server):
    """Server ma buoc go key co the bi loi (mat mang luc tra key)."""

    hong = False

    def sua(self, project, sua, dk):
        if self.hong:
            raise RcError("mất mạng")
        return super().sua(project, sua, dk)


@pytest.fixture
def server(monkeypatch, tmp_path):
    s = ServerHong()
    monkeypatch.setattr(f, "_sua", s.sua)
    for ten in ("dat", "tra_het"):
        monkeypatch.setattr(f, ten, lambda *a, **k: pytest.fail("chia: khong duoc goi dat/tra_het"))
    monkeypatch.setattr(khoa_rc, "OUT", tmp_path)
    khoa_rc.bat(PKG, tmp_path / "chia")
    yield s
    khoa_rc.tat()


def _bl():
    return SimpleNamespace(package=PKG, serial="S", firebase={"project": "proj"})


def _so(tmp_path):
    return tmp_path / f".rc-{PKG}.so.json"


def test_tra_key_hong_cuoi_don_vi_khong_raise_key_o_lai_so_cho_nguoi_sau(server, tmp_path):
    khoa_rc.dat_rieng("proj", {"a": "0"})
    server.hong = True
    loi = khoa_rc.nha_het("proj")
    assert "mất mạng" in loi and khoa_rc._st.fd is None and khoa_rc._st.sau == 0
    assert json.loads(_so(tmp_path).read_text())["keys"] == ["a"] and server.keys() == ["a"]
    server.hong = False
    khoa_rc._vao("proj")                                # nguoi vao khoa sau don giup
    try:
        assert server.keys() == [] and not _so(tmp_path).exists()
    finally:
        khoa_rc._ra("proj")


def test_sau_khi_tra_key_hong_khong_go_key_cung_ten_cua_may_khac_ngoai_khoa(server):
    async def chay():
        await cs.mo_cua_so(_bl())
        khoa_rc.dat_rieng("proj", {"a": "0"})
        server.hong = True
        with pytest.raises(RcError):
            await cs.dong_cua_so(_bl())                 # tra key hong, khoa duoc nha
    asyncio.run(chay())
    server.hong = False
    f.gan(server.t, {"a": "may-khac"})                  # may khac vua dat key cung ten
    puts = server.puts
    khoa_rc.tra_cua_minh("proj")                        # restore cuoi case: khong giu khoa -> khong duoc go
    assert server.keys() == ["a"] and server.puts == puts


def test_nha_cuoi_don_vi_dong_cua_so_tu_mo_ma_khong_ai_dong(server):
    async def chay():
        nha = contextlib.AsyncExitStack()
        await nha.enter_async_context(cs.giu_don_vi(_bl()))
        await cs.mo_cua_so(_bl())                       # cua so case mo ra ma khong dong (vd publish sau dong_cua_so)
        khoa_rc.dat_rieng("proj", {"a": "0"})
        assert await cs.nha_cuoi_don_vi(_bl(), nha) == ""
    asyncio.run(chay())
    assert server.keys() == [] and khoa_rc._st.fd is None and khoa_rc._st.sau == 0 and not khoa_rc._st.so_case


def test_nha_cuoi_don_vi_cua_so_tu_mo_khong_co_giu_don_vi(server):
    async def chay():
        khoa_rc.dat_rieng("proj", {"a": "0"})           # tu mo cua so (so_case)
        await cs.nha_cuoi_don_vi(_bl(), None)
    asyncio.run(chay())
    assert server.keys() == [] and khoa_rc._st.fd is None


def test_nha_cuoi_don_vi_ban_debug_khong_dong_vao_gi(server):
    bl = SimpleNamespace(package=PKG, serial="S", firebase={})
    assert asyncio.run(cs.nha_cuoi_don_vi(bl, None)) == ""
    assert server.puts == 0


def test_tat_tra_key_va_nha_khoa_dang_giu(server):
    khoa_rc.dat_rieng("proj", {"a": "0"})
    khoa_rc.tat()
    assert server.keys() == [] and khoa_rc._st.fd is None and not khoa_rc.dang_chia()


def test_tat_khi_tra_key_hong_van_nha_khoa(server, tmp_path):
    khoa_rc.dat_rieng("proj", {"a": "0"})
    server.hong = True
    khoa_rc.tat()
    assert khoa_rc._st.fd is None and not khoa_rc.dang_chia()
    assert json.loads(_so(tmp_path).read_text())["keys"] == ["a"]


def test_leader_tra_key_hong_cuoi_don_vi_van_danh_dau_xong(server, tmp_path):
    d = tmp_path / "luot"
    chia_luot_hang.tao(d, {}, [["a"]], [True])
    nguon = chia_luot_leader.NguonChia(d, tmp_path / "tro.json", _bl(), lambda _m: None)

    async def chay():
        assert await nguon.lay_don_vi() == ["a"]        # vao cua so giu ca don vi
        khoa_rc.dat_rieng("proj", {"a": "0"})
        server.hong = True
        assert await nguon.lay_don_vi() == []           # nha don vi: tra key hong, khong raise
    try:
        asyncio.run(chay())
        assert chia_luot_hang.tien_do(d)["xong"] == 1
        assert khoa_rc._st.fd is None
    finally:
        chia_luot_hang.nha_leader(d)


def test_leader_cua_so_tu_mo_ro_ri_khong_giu_khoa_sau_don_vi(server, tmp_path):
    d = tmp_path / "luot"
    chia_luot_hang.tao(d, {}, [["a"]], [False])
    nguon = chia_luot_leader.NguonChia(d, tmp_path / "tro.json", _bl(), lambda _m: None)

    async def chay():
        await nguon.lay_don_vi()
        khoa_rc.dat_rieng("proj", {"a": "0"})           # tu mo cua so, khong ai dong
        await nguon.lay_don_vi()
    try:
        asyncio.run(chay())
        assert khoa_rc._st.fd is None and server.keys() == []
    finally:
        chia_luot_hang.nha_leader(d)
