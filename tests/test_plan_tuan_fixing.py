"""Bao dev check bug xong -> o Trang thai plan tuan "Testing" thanh "Fixing" (user chot 10/12/2026)."""

from __future__ import annotations

import asyncio
import datetime as dt
import types

import pytest

from rcr import plan_tuan, plan_tuan_fixing, plan_tuan_ghi, plan_tuan_san_build
from rcr.models import RcError
from test_plan_tuan_san_build import LINK, _claude, _plan


@pytest.fixture
def plan(tmp_path, monkeypatch):
    monkeypatch.setattr(plan_tuan_san_build, "env", lambda k: LINK if k == plan_tuan.ENV else "")

    def dat(**kw):
        p = _plan(tmp_path, **kw)
        monkeypatch.setattr(plan_tuan, "tai", lambda link, out: p)
    return dat


@pytest.mark.parametrize("tt", ["Released", " released "])
def test_released_la_xong_khong_doi_sang_fixing(plan, tmp_path, tt):
    plan(trang_thai=tt)
    chay, goi = _claude()
    assert plan_tuan_fixing.ghi_fixing("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=chay) is None
    assert goi == []


@pytest.mark.parametrize("tt", ["Testing", "testing ", "Chưa có build", "sẵn build", ""])
def test_moi_trang_thai_deu_ghi_fixing_dung_o(plan, tmp_path, tt):
    plan(trang_thai=tt)
    chay, goi = _claude()
    kq = plan_tuan_fixing.ghi_fixing("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=chay)
    assert kq["dong"] == 2 and kq["truoc"].strip() == tt.strip() and len(goi) == 1
    assert "'<ten tab>'!I2 values [[\"Fixing\"]]" in goi[0]
    if tt.strip():
        assert f"Gia tri phai la '{tt.strip()}'" in goi[0]


@pytest.mark.parametrize("tt", ["Fixing", "fixing "])
def test_da_fixing_thi_khong_ghi_thua(plan, tmp_path, tt):
    plan(trang_thai=tt)
    chay, goi = _claude()
    assert plan_tuan_fixing.ghi_fixing("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=chay) is None
    assert goi == []


def test_danh_dau_noi_dong_vao_tin_goc_va_loi_khong_nem(monkeypatch, tmp_path):
    monkeypatch.setattr(plan_tuan_fixing, "bat", lambda: True)
    goi = []

    def ghi(ma, ver, *a):
        goi.append(ver)
        return {"tab": "0712-11122026", "dong": 12, "truoc": "Testing"}
    monkeypatch.setattr(plan_tuan_fixing, "ghi_fixing", ghi)
    sua = []

    async def edit(**kw):
        sua.append(kw["content"])
    tin = types.SimpleNamespace(content="🔁 Verify bug Jira", edit=edit)
    cau = asyncio.run(plan_tuan_fixing.danh_dau({"ma": "AIP886", "version": "2.9.0 (22)"}, tin, tmp_path))
    assert goi == ["2.9.0"]                 # bo so build truoc khi tim dong plan
    assert "**Fixing**" in cau and "trước: Testing" in cau and sua and cau in sua[0]

    def hong(*a):
        raise RcError("plan chưa có tab của tuần này")
    monkeypatch.setattr(plan_tuan_fixing, "ghi_fixing", hong)
    sua.clear()
    assert asyncio.run(plan_tuan_fixing.danh_dau({"ma": "AIP886", "version": "2.9.0"}, tin, tmp_path)) is None
    assert sua == []


def test_tat_bang_env(monkeypatch):
    monkeypatch.setattr(plan_tuan_ghi, "bat", lambda: True)
    monkeypatch.setattr(plan_tuan_fixing, "env", lambda k: "0" if k == "RC_PLAN_FIXING" else "")
    assert not plan_tuan_fixing.bat()


@pytest.mark.parametrize("chu,ok", [
    ("<@1564540486864216194> check bug AIP886-44", True),
    ("<@1564540486864216194> AIP886-44 AIP886-45 nhé", True),
    ("<@!1564540486864216194> check giúp bugs bản 2.9.0", True),
    ("check bug AIP886-44", False),                       # khong tag dev
    ("<@1564540486864216194> test pass v2.9.0 (22) rls", False),
    ("<@1564540486864216194> AIP999-3", False),            # key app khac, khong co "check bug"
])
def test_nhan_dien_tin_qa_nho_check_bug(chu, ok):
    assert plan_tuan_fixing.la_tin_check_bug(chu, "AIP886") is ok


def _bot():
    da = []
    return types.SimpleNamespace(q=types.SimpleNamespace(
        bao_lan_dau=lambda k: (k not in da) and not da.append(k)))


def test_tin_qa_doi_fixing_tha_reaction_va_khong_lam_lai(monkeypatch, tmp_path):
    goi, react = [], []

    async def danh_dau(c, tin, out):
        goi.append(c)
        return "📋 ..."
    monkeypatch.setattr(plan_tuan_fixing, "danh_dau", danh_dau)

    async def add_reaction(e):
        react.append(e)
    m = types.SimpleNamespace(id=7, add_reaction=add_reaction)
    bot, chu = _bot(), "<@1564540486864216194> check bug AIP886-44"
    assert asyncio.run(plan_tuan_fixing.nhan_tin_qa(bot, m, "AIP886", chu, tmp_path))
    assert goi == [{"ma": "AIP886", "version": chu}] and react == ["📋"]
    assert asyncio.run(plan_tuan_fixing.nhan_tin_qa(bot, m, "AIP886", chu, tmp_path))   # quet lai: khong ghi lai
    assert len(goi) == 1
    assert not asyncio.run(plan_tuan_fixing.nhan_tin_qa(bot, m, "AIP886", "test pass v2.9.0", tmp_path))


def test_tin_qa_khong_ghi_version_thi_tim_theo_ma(monkeypatch, tmp_path):
    monkeypatch.setattr(plan_tuan_fixing, "bat", lambda: True)
    ver = []
    monkeypatch.setattr(plan_tuan_fixing, "ghi_fixing", lambda ma, v, *a: ver.append(v))
    asyncio.run(plan_tuan_fixing.danh_dau({"ma": "AIP886", "version": "<@1> check bug AIP886-44"}, None, tmp_path))
    assert ver == [""]


def test_ghi_fixing_khong_version_lay_dong_duy_nhat_cua_ma(plan, tmp_path):
    plan(trang_thai="Testing")
    chay, goi = _claude()
    kq = plan_tuan_fixing.ghi_fixing("AIP886", "", dt.date(2026, 12, 9), tmp_path, chay=chay)
    assert kq["dong"] == 2 and "[[\"Fixing\"]]" in goi[0]
