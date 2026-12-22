"""Lich 22:00 VN thu 2-6, chi bot chinh, tin bao khong ping ai."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import discord

from rcr import bot_report_hang_ngay as w

VN = timezone(timedelta(hours=7))


def test_toi_luot_22h_thu_hai_den_thu_sau():
    t3 = datetime(2026, 12, 22, 22, 0, tzinfo=VN)
    assert w.toi_luot(t3, "")
    assert not w.toi_luot(datetime(2026, 12, 22, 21, 59, tzinfo=VN), "")
    assert not w.toi_luot(t3, "2026-12-22")                                     # hom nay chay roi
    assert w.toi_luot(datetime(2026, 12, 22, 23, 50, tzinfo=VN), "2026-12-21")   # bot tat luc 22:00 -> chay bu trong ngay
    assert not w.toi_luot(datetime(2026, 12, 19, 22, 0, tzinfo=VN), "")          # thu 7
    assert not w.toi_luot(datetime(2026, 12, 20, 22, 0, tzinfo=VN), "")          # chu nhat


def test_gio_may_utc_van_tinh_theo_gio_viet_nam():
    assert w.toi_luot(datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc), "")    # = 22:00 VN
    assert not w.toi_luot(datetime(2026, 12, 22, 14, 59, tzinfo=timezone.utc), "")


def test_may_phu_khong_chay():
    bot = SimpleNamespace(vai_tro="phu")        # khong co wait_until_ready: vong lap phai thoat ngay
    asyncio.run(asyncio.wait_for(w.vong_lap(bot), 1))


class Kenh:
    def __init__(self):
        self.tin = []

    async def send(self, noi_dung=None, **k):
        self.tin.append((noi_dung, k))


def test_chay_hom_nay_gui_mot_tin(monkeypatch, tmp_path):
    kenh = Kenh()

    async def _kenh_qa():
        return kenh

    kh = {"thu": "Thứ 3", "ngay": "2026-12-22", "o": [{"ma": "AIP919", "o": "F54", "text": "test v2.4.0(25) doing"}],
          "bo_qua": [], "da_ghi": ["F54"]}
    monkeypatch.setattr(w.report, "chay", lambda out, ngay, **k: kh)
    bot = SimpleNamespace(vai_tro="chinh", out=tmp_path, _kenh_qa=_kenh_qa, q=SimpleNamespace(tin={}))
    asyncio.run(w.chay_hom_nay(bot, datetime(2026, 12, 22, 22, 0, tzinfo=VN)))
    assert len(kenh.tin) == 1 and "AIP919" in kenh.tin[0][0]
    am = kenh.tin[0][1]["allowed_mentions"]
    assert isinstance(am, discord.AllowedMentions) and am.users is True and not am.roles and not am.everyone
    assert (tmp_path / w.TEN_STATE_NGAY).exists()                                # nho ngay da chay: khong gui lai


def test_tin_o_qa_auto_tag_chu_bot_va_khong_dm(monkeypatch, tmp_path):
    kenh = Kenh()

    async def _kenh_qa():
        return kenh

    async def fetch_user(uid):
        raise AssertionError("khong DM chu bot")

    kh = {"thu": "Thứ 3", "ngay": "2026-12-22", "o": [{"ma": "AIP919", "o": "F54", "text": "x"}], "bo_qua": [],
          "da_ghi": ["F54"]}
    monkeypatch.setattr(w.report, "chay", lambda out, ngay, **k: kh)
    bot = SimpleNamespace(vai_tro="chinh", out=tmp_path, _kenh_qa=_kenh_qa, q=SimpleNamespace(tin={}),
                          duyet={42}, fetch_user=fetch_user)
    asyncio.run(w.chay_hom_nay(bot, datetime(2026, 12, 22, 22, 0, tzinfo=VN)))
    assert len(kenh.tin) == 1 and kenh.tin[0][0].startswith("<@42>") and "AIP919" in kenh.tin[0][0]
