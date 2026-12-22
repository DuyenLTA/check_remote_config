"""Bao loi TOOL (khong phai FAIL cua app) sang webhook Orca: payload, bo qua im lang, chong spam, vai phu."""

from __future__ import annotations

import asyncio
import json
import socket

import pytest

from rcr import bao_loi_tool_orca as b

URL = "https://orca.example/hook/abc-secret-path"


@pytest.fixture(autouse=True)
def _sach(monkeypatch):
    b._DA_GUI.clear()
    for k in ("ORCA_WEBHOOK_LOI_TOOL", "ORCA_WEBHOOK_LOI_TOOL_CHO_PHU", "DISCORD_BOT_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(b, "env", lambda ten: __import__("os").environ.get(ten, ""))   # khong doc bot.env that
    monkeypatch.setattr(b, "commit_hien_tai", lambda: "abc1234")


class _Bot:
    def __init__(self, phu=False):
        self.la_phu = phu


def _bat_post(monkeypatch):
    da = []
    monkeypatch.setattr(b, "_post", lambda url, data, han: da.append((url, json.loads(data))))
    return da


JOB = {"msg_id": 123, "ma": "AIP920", "package": "com.a.b"}


def _loi():
    try:
        raise KeyError("selector_sai")
    except KeyError as e:
        return e


def test_payload_dung_dinh_dang(monkeypatch):
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    da = _bat_post(monkeypatch)
    assert b.bao(_Bot(), JOB, _loi(), ten="Pixel 7", serial="S1") is True
    url, p = da[0]
    assert url == URL
    assert p == {"kind": "tool_error", "luot": 123, "package": "com.a.b", "case": None,
                 "loi": p["loi"], "commit": "abc1234", "may": "Pixel 7"}
    assert "KeyError" in p["loi"] and "selector_sai" in p["loi"] and "Traceback" in p["loi"]


def test_loi_cat_4000_ky_tu_giu_duoi_traceback(monkeypatch):
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    da = _bat_post(monkeypatch)
    b.bao(_Bot(), JOB, RuntimeError("x" * 9000 + "DUOI_QUAN_TRONG"))
    assert len(da[0][1]["loi"]) <= 4000 and da[0][1]["loi"].rstrip().endswith("DUOI_QUAN_TRONG")


def test_khong_co_url_thi_khong_gui(monkeypatch):
    da = _bat_post(monkeypatch)
    assert b.bao(_Bot(), JOB, _loi()) is False and da == []


def test_loi_mang_khong_nem_exception(monkeypatch, caplog):
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)

    def hong(url, data, han):
        raise OSError(f"khong noi duoc {url}")
    monkeypatch.setattr(b, "_post", hong)
    assert b.bao(_Bot(), JOB, _loi()) is False
    assert "abc-secret-path" not in caplog.text            # khong in URL ra log


def test_moi_luot_moi_loai_loi_chi_gui_mot_lan(monkeypatch):
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    da = _bat_post(monkeypatch)
    b.bao(_Bot(), JOB, _loi())
    b.bao(_Bot(), JOB, _loi())                              # cung luot + cung loai
    b.bao(_Bot(), JOB, ValueError("khac loai"))             # loai khac -> van gui
    b.bao(_Bot(), {**JOB, "msg_id": 124}, _loi())           # luot khac -> van gui
    assert len(da) == 3


def test_vai_phu_khong_gui_tru_khi_cho_phep(monkeypatch):
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    da = _bat_post(monkeypatch)
    assert b.bao(_Bot(phu=True), JOB, _loi()) is False and da == []
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL_CHO_PHU", "1")
    assert b.bao(_Bot(phu=True), JOB, _loi()) is True and len(da) == 1


@pytest.mark.parametrize("exc", [ConnectionResetError("x"), socket.gaierror("dns"), TimeoutError(),
                                 OSError(101, "Network is unreachable")])
def test_loi_ha_tang_khong_gui(monkeypatch, exc):
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    da = _bat_post(monkeypatch)
    assert b.bao(_Bot(), JOB, exc) is False and da == []


def test_loi_adb_mat_may_va_discord_khong_gui(monkeypatch):
    from rcr.adb_parsers import AdbError
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    da = _bat_post(monkeypatch)
    assert b.bao(_Bot(), JOB, AdbError("device offline")) is False
    cha = RuntimeError("boc ngoai")
    cha.__cause__ = ConnectionResetError("goc la mang")
    assert b.bao(_Bot(), JOB, cha) is False and da == []


def test_khong_ro_token_discord_va_secret(monkeypatch):
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "TOKEN-BI-MAT-12345")
    da = _bat_post(monkeypatch)
    giong_token = "MTA1NjM0NTY3ODkwMTIzNDU2.GabCdE.abcdefghijklmnopqrstuvwxyz0123456789ABCD"
    b.bao(_Bot(), JOB, RuntimeError(f"loi TOKEN-BI-MAT-12345 va {giong_token} va {URL}"))
    loi = da[0][1]["loi"]
    assert "TOKEN-BI-MAT-12345" not in loi and giong_token not in loi and "abc-secret-path" not in loi


def test_job_hong_trong_chay_tren_goi_bao_loi_tool(tmp_path, monkeypatch):
    from rcr import discord_bot as d
    from rcr import bot_hang_doi as h
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    da = _bat_post(monkeypatch)
    bot = object.__new__(d.BuildBot)
    bot.q, bot.ban, bot.vai_tro = h.HangDoi(tmp_path / "q.json"), {}, "chinh"
    bot.q.them({"msg_id": 7, "ma": "AIP920", "ten": "L", "version": "1.0 (1)", "package": "pkg.a"})

    async def hong(job, serial, ten):
        raise KeyError("bug_tool")

    async def kenh():
        raise RuntimeError("khong bao duoc")
    bot._chay, bot._kenh_qa = hong, kenh
    asyncio.run(bot._chay_tren(bot.q.jobs[0], "", "Pixel"))
    assert len(da) == 1 and da[0][1]["luot"] == 7 and da[0][1]["package"] == "pkg.a"


def test_case_fail_cua_app_khong_gui(tmp_path, monkeypatch):
    """Job chay xong binh thuong (kq co case FAIL) khong dung exception -> khong goi webhook."""
    from rcr import discord_bot as d
    from rcr import bot_hang_doi as h
    monkeypatch.setenv("ORCA_WEBHOOK_LOI_TOOL", URL)
    da = _bat_post(monkeypatch)
    bot = object.__new__(d.BuildBot)
    bot.q, bot.ban, bot.vai_tro = h.HangDoi(tmp_path / "q.json"), {}, "chinh"
    bot.q.them({"msg_id": 8, "ma": "AIP920", "ten": "L", "version": "1.0 (1)", "package": "pkg.a"})

    async def xong(job, serial, ten):
        bot.q.cap_nhat(job, kq={"trang_thai": "XONG", "bugs": [{"case": "1", "muc_do": "High"}]})
    bot._chay = xong
    asyncio.run(bot._chay_tren(bot.q.jobs[0], "", "Pixel"))
    assert da == []
