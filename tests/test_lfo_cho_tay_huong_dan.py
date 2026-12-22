"""Cho ban tay LFO1 hien tre: dump dau chua co tay thi dump lai (AIP919 2.4.0 (25))."""

from __future__ import annotations

import asyncio
from pathlib import Path

from rcr import lfo_cho_tay_huong_dan as m

FX = Path(__file__).parent / "fixtures"
CHUA = (FX / "uidump_lfo1_next_tat_chua_co_tay.xml").read_text(encoding="utf-8")
CO = (FX / "uidump_lfo1_next_tat_ban_tay.xml").read_text(encoding="utf-8")
ACT = "x.language.language1.VslTemplate4Language14Activity"


def _chay(monkeypatch, dumps, activity=ACT, xml=CHUA):
    goi = []

    async def gia_dump(client, serial):
        goi.append(1)
        return dumps[min(len(goi) - 1, len(dumps) - 1)]

    monkeypatch.setattr(m.ui_dump, "dump", gia_dump)
    monkeypatch.setattr(m, "NHIP", 0.01)
    monkeypatch.setattr(m, "CHO_TOI_DA", 0.2)
    return asyncio.run(m.cho_tay(None, "s", activity, xml)), len(goi)


def test_tay_hien_o_lan_dump_thu_hai(monkeypatch):
    kq, n = _chay(monkeypatch, [CHUA, CO])
    assert kq == CO and n == 2


def test_app_khong_co_tay_het_gio_giu_dump_dau(monkeypatch):
    kq, n = _chay(monkeypatch, [CHUA])
    assert kq == CHUA and n >= 2


def test_man_khac_hoac_da_co_tay_khong_dump_them(monkeypatch):
    assert _chay(monkeypatch, [CO], activity="x.QuestionActivity") == (CHUA, 0)
    assert _chay(monkeypatch, [CHUA], xml=CO) == (CO, 0)
