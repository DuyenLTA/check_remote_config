"""Nhac menu bug quen duyet: loc menu den han (ham thuan) + gui 1 DM gom bang bot gia."""

import asyncio
from types import SimpleNamespace

import discord
import pytest

from rcr import bot_nhac_menu_bug as m

H = 3600
NOW = 1_000_000.0


def _tin(msg_id=1, tuoi_gio=25, **kw):
    c = {"msg_id": msg_id, "ma": "AIP1", "version": "1.0", "bugs": [{"case": "x"}], "jira": None,
         "luc_menu": NOW - tuoi_gio * H}
    c.update(kw)
    return c


def _loc(*tin, dang_log=()):
    return m.can_nhac({str(c["msg_id"]): c for c in tin}, NOW, 24, dang_log)


def test_23h_khong_25h_co():
    assert _loc(_tin(tuoi_gio=23)) == []
    assert len(_loc(_tin(tuoi_gio=25))) == 1


def test_da_nhac_cung_luc_menu_khong_nhac_lai():
    assert _loc(_tin(nhac_luc_menu=NOW - 25 * H)) == []


def test_luc_menu_moi_duoc_nhac_lai():
    assert len(_loc(_tin(nhac_luc_menu=NOW - 90 * H))) == 1


def test_tin_cu_khong_luc_menu_bo_qua():
    c = _tin()
    del c["luc_menu"]
    assert _loc(c) == []


def test_da_duyet_hoac_khong_bug_bo_qua():
    assert _loc(_tin(jira="AIP-1")) == []
    assert _loc(_tin(bugs=[])) == []


def test_dang_log_bo_qua():
    assert _loc(_tin(msg_id=7), dang_log={7}) == []


class _Q:
    def __init__(self, tin):
        self.tin = tin
        self.da_nho = []

    def tin_cua(self, msg_id):
        return self.tin.get(str(msg_id))

    def nho_tin(self, c):
        self.da_nho.append(c["msg_id"])


class _User:
    def __init__(self, loi):
        self.loi, self.gui = loi, []

    async def send(self, nd, **kw):
        if self.loi:
            raise discord.HTTPException(SimpleNamespace(status=500, reason="x"), "loi")
        self.gui.append(nd)


class _Bot:
    def __init__(self, tin, user):
        self.q, self.dang_log, self.duyet, self.user = _Q(tin), set(), {42}, user

    async def fetch_user(self, uid):
        return self.user

    async def _tin_qa(self, msg_id):
        raise AssertionError("fetch tin se mo lai bai Forum da archive")

    async def _kenh_qa(self):
        return SimpleNamespace(id=5, guild=SimpleNamespace(id=9))


def _chay(bot):
    return asyncio.run(m.nhac(bot, NOW))


def test_nhac_gom_mot_dm_va_danh_dau_ca_ba():
    tin = {str(i): _tin(msg_id=i) for i in (1, 2, 3)}
    u = _User(False)
    bot = _Bot(tin, u)
    assert _chay(bot) == 3
    assert len(u.gui) == 1 and u.gui[0].count("AIP1") == 3
    assert "https://discord.com/channels/9/5/1" in u.gui[0]   # link dung tu id, khong fetch tin
    assert all(c["nhac_luc_menu"] == c["luc_menu"] for c in tin.values())
    assert sorted(bot.q.da_nho) == [1, 2, 3]
    assert _chay(bot) == 0 and len(u.gui) == 1               # nhip sau khong nhac lai


def test_dm_loi_khong_danh_dau():
    tin = {"1": _tin()}
    bot = _Bot(tin, _User(True))
    assert _chay(bot) == 0
    assert "nhac_luc_menu" not in tin["1"] and bot.q.da_nho == []


def test_env_0_tat(monkeypatch):
    monkeypatch.setenv("RCR_NHAC_MENU_BUG_GIO", "0")
    u = _User(False)
    assert _chay(_Bot({"1": _tin()}, u)) == 0 and u.gui == []


def test_env_hong_dung_mac_dinh(monkeypatch):
    monkeypatch.setenv("RCR_NHAC_MENU_BUG_GIO", "abc")
    assert m.gio() == 24


def test_qua_20_menu_ghi_con_n():
    tin = {str(i): _tin(msg_id=i + 10) for i in range(23)}
    u = _User(False)
    assert _chay(_Bot(tin, u)) == 23
    assert "còn 3 menu" in u.gui[0]


def test_link_tin_trong_bai_forum_dung_id_bai():
    u = _User(False)
    bot = _Bot({"1": _tin(msg_id=1, kenh_id=777)}, u)
    _chay(bot)
    assert "https://discord.com/channels/9/777/1" in u.gui[0]


def test_menu_dung_lai_trong_luc_gui_khong_bi_khoi_phuc_ban_cu():
    tin = {"1": _tin(msg_id=1)}
    u = _User(False)
    bot = _Bot(tin, u)
    cu = tin["1"]
    send = u.send

    async def send_roi_menu_moi(nd, **kw):
        await send(nd, **kw)
        bot.q.tin["1"] = {**cu, "luc_menu": NOW - 60, "bugs": [{"case": "moi"}]}      # luot chay lai -> ban ghi moi
    u.send = send_roi_menu_moi
    _chay(bot)
    assert "nhac_luc_menu" not in bot.q.tin["1"] and "nhac_luc_menu" not in cu
    assert bot.q.tin["1"]["bugs"] == [{"case": "moi"}] and bot.q.da_nho == []


def test_danh_dau_tren_dict_hien_tai_khi_menu_khong_doi():
    tin = {"1": _tin(msg_id=1)}
    u = _User(False)
    bot = _Bot(tin, u)
    send = u.send

    async def thay_dict(nd, **kw):
        await send(nd, **kw)
        bot.q.tin["1"] = {**tin["1"], "them": "tu luong khac"}        # cung luc_menu, dict moi
    u.send = thay_dict
    _chay(bot)
    assert bot.q.tin["1"]["nhac_luc_menu"] == bot.q.tin["1"]["luc_menu"] and bot.q.tin["1"]["them"] == "tu luong khac"
