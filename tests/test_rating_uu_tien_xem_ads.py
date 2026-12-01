"""Tab rating uu tien xem ads (user chot 01/12/2026), mua sub chi la duong du phong de chay not case dang do."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from rcr import rating_cong_thuc as rc


def test_cau_hinh_xem_1_ads():
    assert rc.KHONG_MUA_SUB["ads_per_image_generate"] == "1" and rc.KHONG_MUA_SUB["ads_per_video_generate"] == "1"


def _gia_lap(monkeypatch, ket_qua_buoc, mua_ok=True):
    goi = {"mua_sub": 0, "mua_nut": 0, "buoc": 0}

    async def ct(*a):
        return [{"xem_ads_chu": "^Watch Ads$", "mua_sub_chu": "^Unlock Now$"}]

    async def buoc(client, serial, package, b, log):
        r = ket_qua_buoc.pop(0) if ket_qua_buoc else True
        goi["buoc"] += 1
        if isinstance(r, Exception):
            raise r
        if r == "khong_fill":
            log.append(rc.KHONG_FILL_THUONG)
            return False
        return r

    async def mua_sub(*a):
        goi["mua_sub"] += 1
        return mua_ok

    async def mua_nut(*a):
        goi["mua_nut"] += 1
        return mua_ok

    async def nodes(*a):
        return [SimpleNamespace(text="Unlock Now", content_desc="")]
    monkeypatch.setattr(rc, "cong_thuc_tren_may", ct)
    monkeypatch.setattr(rc, "_buoc", buoc)
    monkeypatch.setattr(rc, "_mua_sub", mua_sub)
    monkeypatch.setattr(rc, "_mua_qua_nut", mua_nut)
    monkeypatch.setattr(rc, "_nodes", nodes)
    monkeypatch.setattr(rc, "tim", lambda ns, mau: ns[0])
    rc._DA_MUA_QUA_NUT.clear()
    return goi


def test_xem_ads_duoc_thi_khong_mua(monkeypatch):
    goi = _gia_lap(monkeypatch, [True])
    kq = asyncio.run(rc.chay(None, "s", "p", "anh"))
    assert kq["xong"] and goi["mua_sub"] == 0 and goi["mua_nut"] == 0


def test_het_luot_gen_free_thi_mua_sub_chay_not_case(monkeypatch):
    goi = _gia_lap(monkeypatch, [rc.HetLuot("Daily Limit Reached"), True])
    kq = asyncio.run(rc.chay(None, "s", "p", "anh"))
    assert kq["xong"] and kq["mua_sub"] and goi["mua_sub"] == 1


def test_ad_khong_fill_thi_mua_qua_nut_unlock(monkeypatch):
    goi = _gia_lap(monkeypatch, ["khong_fill", True])
    kq = asyncio.run(rc.chay(None, "s", "p", "anh"))
    assert kq["xong"] and kq["mua_sub"] and goi["mua_nut"] == 1


def test_mua_sub_du_phong_hong_thi_dung(monkeypatch):
    goi = _gia_lap(monkeypatch, [rc.HetLuot("Daily Limit Reached")], mua_ok=False)
    kq = asyncio.run(rc.chay(None, "s", "p", "anh"))
    assert not kq["xong"] and goi["mua_sub"] == 1
