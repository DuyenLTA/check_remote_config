"""Gen ngam khong mua sub (user chot 01/12/2026): vao nhom khong mua goi test, tao anh/video thi xem 1 reward ad."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from rcr import gen_ngam_tao as tao
from rcr.gen_ngam_nhom_dau import Ctx, vao_nhom
from rcr.gen_ngam_cham import So

CT = {"het_luot": "^Daily Limit$", "man_cho": "Processing"}


class _Man:
    def __init__(self, act="MainActivity", chu=()):
        self.act, self.chu_ = act, list(chu)

    def o(self, mau):
        import re
        return bool(re.search(mau, self.act))

    def tim(self, mau):
        import re
        return next((SimpleNamespace(text=c, bounds=SimpleNamespace(empty=False, center=(1, 2)))
                     for c in self.chu_ if re.search(mau, c)), None)


def _gia_lap(monkeypatch, cac_man):
    gio = {"t": 100.0}
    bam = []

    async def g(*a):
        gio["t"] += 1
        return gio["t"]

    async def nhin(*a):
        return cac_man.pop(0) if len(cac_man) > 1 else cac_man[0]

    async def b(client, serial, nut, cho=0):
        bam.append(nut.text)

    async def dong(*a, **k):
        return "đóng ad"

    async def ngu(*a):
        return None
    monkeypatch.setattr(tao.may, "gio", g)
    monkeypatch.setattr(tao.may, "nhin", nhin)
    monkeypatch.setattr(tao, "bam", b)
    monkeypatch.setattr(tao.fo_flow, "dong_ad_dang_che", dong)
    monkeypatch.setattr(tao.asyncio, "sleep", ngu)
    return bam


def test_co_sheet_xem_ads_thi_bam_mot_lan_roi_tra_moc_moi(monkeypatch):
    bam = _gia_lap(monkeypatch, [_Man(chu=["Watch Ads (0/1)"]), _Man("AdActivity"), _Man("ProcessingActivity")])
    t = asyncio.run(tao.xem_1_ads(None, "s", "p", CT))
    assert bam == ["Watch Ads (0/1)"] and t["t"] > 0 and t["xem"] and t["ad"]


def test_khong_co_sheet_tra_0_giu_luong_cu(monkeypatch):
    bam = _gia_lap(monkeypatch, [_Man("ProcessingActivity")])
    kq = asyncio.run(tao.xem_1_ads(None, "s", "p", CT))
    assert kq["t"] == 0.0 and not kq["xem"] and bam == []


def test_ad_khong_fill_bam_toi_da_3_lan(monkeypatch):
    bam = _gia_lap(monkeypatch, [_Man(chu=["Watch Ads (0/1)"])])
    asyncio.run(tao.xem_1_ads(None, "s", "p", CT, toi_da=60))
    assert len(bam) == 3


def test_vao_nhom_khong_mua_goi(monkeypatch):
    goi = []

    async def mo(*a):
        return {"hoi_quyen": True, "cho_phep": True, "premium": False, "home": True}

    async def mua(*a):
        goi.append("mua")
    monkeypatch.setattr(tao, "mo_lanh_user_moi", mo)
    monkeypatch.setattr(tao, "dam_bao_premium", mua)
    c = Ctx(client=None, serial="s", package="p", ct={}, so=So(), out=None, log=lambda _m: None)
    v = asyncio.run(vao_nhom(c))
    assert goi == [] and v["sub"]["bo_mua"] and v["sub"]["mua"] is False


def test_ad_khong_fill_bao_khong_fill(monkeypatch):
    _gia_lap(monkeypatch, [_Man(chu=["Watch Ads (0/1)"])])
    assert asyncio.run(tao.xem_1_ads(None, "s", "p", CT, toi_da=60))["khong_fill"]


def test_tao_ad_khong_fill_thi_mua_sub_du_phong_roi_tao_lai(monkeypatch):
    lan = []

    async def mot_lan(*a, **k):
        lan.append(1)
        return {"loi": "ad thưởng không fill", "khong_fill_ads": True} if len(lan) == 1 else {"t_cho": 5.0}

    async def ve_main(*a):
        return None

    async def premium(*a):
        return {"premium": True, "mua": True}
    monkeypatch.setattr(tao, "_tao_mot_lan", mot_lan)
    monkeypatch.setattr(tao, "ve_main", ve_main)
    monkeypatch.setattr(tao, "dam_bao_premium", premium)
    kq = asyncio.run(tao.tao(None, "s", "p", CT, "anh"))
    assert len(lan) == 2 and kq["t_cho"] == 5.0 and kq["mua_sub_du_phong"]


def test_ad_kep_co_reward_granted_thi_dong_ngay(monkeypatch):
    lenh = []

    class _Client:
        async def shell(self, serial, *a):
            lenh.append(a)
            return "", "", 0

    async def focus(*a):
        return "p", "MainActivity"
    monkeypatch.setattr(tao.device_app, "focus", focus)
    async def ngu(*a):
        return None
    monkeypatch.setattr(tao.asyncio, "sleep", ngu)
    m = _Man("AdActivity", chu=["Ad 2 of 2", "Reward granted"])
    m.nodes = []
    assert asyncio.run(tao._dong_ad_khi_da_thuong(_Client(), "s", m))
    assert ("input", "keyevent", "KEYCODE_BACK") in lenh
    chua = _Man("AdActivity", chu=["Ad 1 of 2", "Next Ad"])
    assert not asyncio.run(tao._dong_ad_khi_da_thuong(_Client(), "s", chua))
