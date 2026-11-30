"""Nut bam tren tin build chi chu bot bam duoc; nguoi khac bam -> bot bao rieng chu bot, khong lam gi."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from rcr import bot_nut_bam


def _it(uid: int):
    tra, nut = [], SimpleNamespace(custom_id="rcr:check:77", label="Check")

    async def send_message(chu, **k):
        tra.append(chu)
    it = SimpleNamespace(data={"custom_id": "rcr:check:77"}, user=SimpleNamespace(id=uid, display_name="Dev A"),
                         message=SimpleNamespace(jump_url="https://discord.com/channels/1/2/77",
                                                 components=[SimpleNamespace(children=[nut])]),
                         response=SimpleNamespace(send_message=send_message))
    return it, tra


def test_nguoi_khac_bam_nut_thi_bao_chu_bot_khong_xep_luot():
    sent, them = [], []

    async def fetch_user(uid):
        async def send(chu, **k):
            sent.append((uid, chu))
        return SimpleNamespace(send=send)
    bot = SimpleNamespace(duyet={1}, fetch_user=fetch_user, q=SimpleNamespace(them=them.append, tin_cua=lambda i: {}))
    it, tra = _it(2)
    asyncio.run(bot_nut_bam.xu_ly(bot, it))
    assert them == [] and tra == ["Chỉ chủ bot bấm được nút này, bot đã báo chủ bot."]
    (uid, chu), = sent
    assert uid == 1 and "Dev A" in chu and "«Check»" in chu and "/77" in chu
