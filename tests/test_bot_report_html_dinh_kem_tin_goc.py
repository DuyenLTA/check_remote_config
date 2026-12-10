"""Luat 01/12/2026: workflow khong tu publish artifact - report HTML cua luot dinh kem thang vao tin goc ket qua
(luot check va luot verify), khong vao hang cho publish."""

from __future__ import annotations

import asyncio
from pathlib import Path

import discord
import pytest

from rcr import bot_cho_publish
from rcr import bot_gui_lai as g
from rcr import bot_hang_doi as h
from rcr import bot_job_verify as bj
from rcr import bot_jira_rest as jira

from test_bot_gui_lai import _Msg


def _file_dinh_kem(msg) -> list[str]:
    return [a.filename for k in msg.edits for a in k.get("attachments") or () if isinstance(a, discord.File)]


@pytest.fixture
def report(tmp_path):
    f = tmp_path / "run-pkg.a-S1-120000.html"
    f.write_text("<title>Lượt chấm</title>", "utf-8")
    return f


@pytest.fixture
def khong_hang_cho(monkeypatch):
    monkeypatch.setattr(bot_cho_publish, "them", lambda *a, **k: pytest.fail("không được đưa vào hàng chờ publish"))


def test_luot_check_dinh_kem_report_vao_tin_goc(tmp_path, monkeypatch, report, khong_hang_cho):
    from rcr import discord_bot as d
    bot = object.__new__(d.BuildBot)
    bot.q, bot.ban = h.HangDoi(tmp_path / "q.json"), {}
    msg = _Msg()

    async def tin_qa(msg_id):
        return msg
    bot._tin_qa = tin_qa
    bot.q.them({"msg_id": 7, "ma": "AIP920", "ten": "Lingix", "version": "1.0 (1)", "package": "pkg.a"})
    bot.q.cap_nhat(bot.q.jobs[0], kq={"trang_thai": "XONG", "tom_tat": "ok", "link": str(report)}, ten_may="Pixel",
                   bat_dau=0)
    monkeypatch.setattr(d.bot_cong_viec, "file_report", lambda kq, out: report)
    monkeypatch.setattr(d.audit_tom_tat, "tim", lambda *a, **k: None)
    monkeypatch.setattr(d.audit_tom_tat, "dong_tin", lambda a: "")
    monkeypatch.setattr(g, "CHO_GUI_LAI", 0)
    asyncio.run(bot._chay_tren(bot.q.lay_cho_gui()[0], "", "Pixel"))
    assert _file_dinh_kem(msg) == [report.name]
    ket_qua = msg.embed_da_gui()[0].description
    assert f"`{report.name}` đính kèm" in ket_qua and "đang publish" not in ket_qua


def test_luot_verify_dinh_kem_report_vao_tin_goc(tmp_path, monkeypatch, report, khong_hang_cho):
    class B:
        jira_url, jira_token, dev_ids = "https://jira.x", "pat", ""
        q = h.HangDoi(tmp_path / "q.json")
        msg = _Msg()

        def get_guild(self, gid):
            return None

        async def _tin_qa(self, msg_id):
            return self.msg
    bot = B()
    bot.q.them({"msg_id": 501, "ma": "AIP920", "ten": "", "version": "1.6.1 (8)", "package": "pkg.a",
                "loai_ban": "debug", "loai_job": "verify", "bo_qua": [],
                "verify": [{"key": "AIP920-13", "link": "u13", "case": "3.6.1#1",
                            "bug": {"case": "3.6.1#1", "expected": "e"}, "loai_ban_goc": "debug"}]})
    job = bot.q.jobs[0]
    monkeypatch.setattr(bj.bot_cong_viec, "cai", lambda *a: {"ok": True})
    monkeypatch.setattr(bj.bot_cong_viec, "file_report", lambda kq, out: report)
    monkeypatch.setattr(bj.bot_chay_claude, "chay", lambda *a, **k: {
        "trang_thai": "XONG", "tom_tat": "1 PASS", "link": str(report), "cases": [{"case": "3.6.1#1", "verdict": "PASS"}]})
    monkeypatch.setattr(jira, "dang_reviewing", lambda u, t, keys: list(keys))
    monkeypatch.setattr(jira, "da_comment", lambda *a: False)
    monkeypatch.setattr(jira, "comment", lambda *a: None)
    monkeypatch.setattr(jira, "chuyen", lambda *a: None)
    asyncio.run(bj.chay(bot, job, "S1", "Pixel", Path("."), tmp_path))
    assert _file_dinh_kem(bot.msg) == [report.name]
    assert f"`{report.name}` đính kèm" in bot.msg.embed_da_gui()[0].description
