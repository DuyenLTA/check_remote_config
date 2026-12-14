"""`rcrkn:` di vao nut de xuat rut kinh nghiem, khong roi vao bot_nut_bam (coi rcr:<hd>:<id> la id tin build)."""

import asyncio
from types import SimpleNamespace

from rcr import bot_nut_bam, bot_nut_kinh_nghiem, discord_bot


def _chay(monkeypatch, cid):
    goi = []

    async def kn(bot, it):
        goi.append("kn")

    async def nb(bot, it):
        goi.append("nut_bam")
    monkeypatch.setattr(bot_nut_kinh_nghiem, "xu_ly", kn)
    monkeypatch.setattr(bot_nut_bam, "xu_ly", nb)
    bot = SimpleNamespace(la_phu=False)
    asyncio.run(discord_bot.BuildBot.on_interaction(bot, SimpleNamespace(data={"custom_id": cid})))
    return goi


def test_rcrkn_vao_de_xuat(monkeypatch):
    assert _chay(monkeypatch, "rcrkn:duyet:KN261221-1") == ["kn"]


def test_rcr_van_vao_nut_bam(monkeypatch):
    assert _chay(monkeypatch, "rcr:check:77") == ["nut_bam"]
