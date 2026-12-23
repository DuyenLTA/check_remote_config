"""Dev bao build dung dong plan tuan -> o Trang thai "Chưa có build" thanh "sẵn build" (user chot 09/12/2026)."""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import types

import pytest

from rcr import bot_nhan_build, plan_tuan, plan_tuan_ghi, plan_tuan_san_build
from rcr.models import RcError

LINK = "https://docs.google.com/spreadsheets/d/abc123def456ghi789jkl012/edit"


def _plan(tmp_path, trang_thai="Chưa có build", version="v2.9.0"):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "0712-11122026"
    ws.append(["STT", "Loại dự án", "OS", "Tên dự án", "App version", "Detail", "Ưu tiên", "PIC", "Trạng thái",
               "Dev done", "Lịch Release", "Release thực tế"])
    ws.append([1, "VSL - Android", "Android", "AIP886", version, "- SDK 3.7.2", 1, "x", trang_thai])
    p = tmp_path / "plan.xlsx"
    wb.save(p)
    return p


def _claude(ok=True, loi=""):
    goi = []

    def chay(cmd, input, **kw):
        goi.append(input)
        kq = {"ok": True, "tab": "07/12-11/12/2026"} if ok else {"ok": False, "loi": loi}
        return types.SimpleNamespace(stdout=json.dumps({"result": f"xong\nKET_QUA: {json.dumps(kq)}"}), returncode=0)
    return chay, goi


@pytest.fixture
def plan(tmp_path, monkeypatch):
    monkeypatch.setattr(plan_tuan_san_build, "env", lambda k: LINK if k == plan_tuan.ENV else "")

    def dat(**kw):
        p = _plan(tmp_path, **kw)
        monkeypatch.setattr(plan_tuan, "tai", lambda link, out: p)
    return dat


def test_chua_co_build_thi_ghi_san_build_dung_o(plan, tmp_path):
    plan()
    chay, goi = _claude()
    kq = plan_tuan_san_build.ghi_san_build("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=chay)
    assert kq["dong"] == 2 and kq["truoc"] == "Chưa có build"
    assert "'<ten tab>'!I2 values [[\"sẵn build\"]]" in goi[0] and "'<ten tab>'!D2" in goi[0]
    assert "Release" not in goi[0].split("4.")[1].split("\n")[0]     # chi ghi 1 o Trang thai


@pytest.mark.parametrize("tt", ["Released", " released "])
def test_released_la_xong_khong_doi_lai(plan, tmp_path, tt):
    plan(trang_thai=tt)
    chay, goi = _claude()
    assert plan_tuan_san_build.ghi_san_build("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=chay) is None
    assert goi == []


@pytest.mark.parametrize("tt", ["Fixing", "fixing ", "Chưa có build", "Testing", ""])
def test_trang_thai_nao_cung_doi_sang_san_build(plan, tmp_path, tt):
    plan(trang_thai=tt)
    chay, goi = _claude()
    kq = plan_tuan_san_build.ghi_san_build("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=chay)
    assert kq["truoc"].strip() == tt.strip() and len(goi) == 1
    assert "[[\"sẵn build\"]]" in goi[0]
    if tt.strip():
        assert f"Gia tri phai la '{tt.strip()}'" in goi[0]


@pytest.mark.parametrize("tt", ["sẵn build", "Sẵn Build "])
def test_da_san_build_thi_khong_ghi_thua(plan, tmp_path, tt):
    plan(trang_thai=tt)
    chay, goi = _claude()
    assert plan_tuan_san_build.ghi_san_build("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=chay) is None
    assert goi == []


def test_sai_version_hoac_claude_ghi_hong_la_loi(plan, tmp_path):
    plan(version="v3.0.0")
    with pytest.raises(RcError, match="không thấy dòng"):
        plan_tuan_san_build.ghi_san_build("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=_claude()[0])
    plan()
    with pytest.raises(RcError, match="không chứa mã"):
        plan_tuan_san_build.ghi_san_build("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path,
                                          chay=_claude(ok=False, loi="không chứa mã")[0])


def test_bot_bao_vao_tin_goc_va_loi_khong_lam_hong_luong(monkeypatch, tmp_path):
    monkeypatch.setattr(plan_tuan_san_build, "bat", lambda: True)
    them = []

    async def canh_bao(bot, c, kenh, dong):
        them.append((c["msg_id"], dong))
    monkeypatch.setattr(bot_nhan_build, "_canh_bao", canh_bao)
    bot = types.SimpleNamespace(q=types.SimpleNamespace(tin={1: {"ma": "AIP886", "version": "2.9.0 (22)", "msg_id": 5},
                                                             2: {"ma": "AIP886", "version": "2.9.0 (22)", "msg_id": 9}}))
    tin = {"ma": "AIP886", "version": "2.9.0 (22)"}
    monkeypatch.setattr(plan_tuan_san_build, "ghi_san_build",
                        lambda *a: {"tab": "0712-11122026", "dong": 12, "truoc": "Chưa có build"})
    asyncio.run(bot_nhan_build.danh_dau_san_build(bot, tin, None, tmp_path))
    assert them and them[0][0] == 9 and "sẵn build" in them[0][1]

    def hong(*a):
        raise RcError("plan chưa có tab của tuần này")
    monkeypatch.setattr(plan_tuan_san_build, "ghi_san_build", hong)
    them.clear()
    asyncio.run(bot_nhan_build.danh_dau_san_build(bot, tin, None, tmp_path))   # khong nem loi
    assert them == []


def test_tat_bang_env(monkeypatch):
    monkeypatch.setattr(plan_tuan_ghi, "bat", lambda: True)
    monkeypatch.setattr(plan_tuan_san_build, "env", lambda k: "0" if k == "RC_PLAN_SAN_BUILD" else "")
    assert not plan_tuan_san_build.bat()


def test_trang_thai_chua_dien_cung_doi_sang_san_build(plan, tmp_path):
    """AIP805 1.5.0 (15/12/2026): o Trang thai trong, dev bao build -> van ghi "sẵn build"."""
    plan(trang_thai=None)
    chay, goi = _claude()
    kq = plan_tuan_san_build.ghi_san_build("AIP886", "2.9.0", dt.date(2026, 12, 9), tmp_path, chay=chay)
    assert kq is not None and len(goi) == 1
    assert "Gia tri phai la rong (o trong" in goi[0] and "[[\"sẵn build\"]]" in goi[0]


def test_version_kem_so_build_van_tim_thay_dong(plan, tmp_path):
    """Tin build ghi "2.9.0 (25)", plan ghi "2.9.0": truoc 15/12/2026 so ca chuoi nen khong bao gio tim thay dong."""
    plan()
    chay, goi = _claude()
    kq = plan_tuan_san_build.ghi_san_build("AIP886", "2.9.0 (25)", dt.date(2026, 12, 9), tmp_path, chay=chay)
    assert kq["dong"] == 2 and len(goi) == 1


def test_tieu_de_ten_du_an_task_van_tim_thay_dong(tmp_path, monkeypatch):
    """Tab 2112-25122026: o tieu de ghi "Tên dự án/task" (khong chi "Tên dự án") -> truoc day moi build deu bao
    "không có dòng tiêu đề" va khong dong nao duoc doi sang "sẵn build". Bang Report phia duoi cung co tieu de
    "Tên dự án" va khong duoc tinh la dong plan."""
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "2112-25122026"
    ws.append(["Plan"])
    ws.append(["STT", "Loại dự án", "OS", "Tên dự án/task", "App version ", "Detail ", "Ưu tiên", "PIC", "Trạng thái",
               "Dev done", "Lịch Release", "Release thực tế"])
    ws.append([1, "VSL - Android", "Android", "AIP892", "2.5.0", "- Apply SDK 3.7.2", 12, "Rong", "Chưa có build"])
    ws.append([2, "VSL - Android", "Android", "AIP933", "2.5.0", "- Apply SDK 3.7.2", 17, "Mơ", "Chưa có build"])
    ws.append(["Report"])
    ws.append(["STT", "Loại dự án", "OS", "Tên dự án", "Dự án", "Vấn đề phát sinh"])
    ws.append([1, "VSL - Android", "Android", "AIP892", "test v2.5.0 doing"])
    p = tmp_path / "plan.xlsx"
    wb.save(p)
    monkeypatch.setattr(plan_tuan_san_build, "env", lambda k: LINK if k == plan_tuan.ENV else "")
    monkeypatch.setattr(plan_tuan, "tai", lambda link, out: p)
    chay, goi = _claude()
    kq = plan_tuan_san_build.ghi_san_build("AIP892", "2.5.0 (22)", dt.date(2026, 12, 21), tmp_path, chay=chay)
    assert kq["dong"] == 3 and kq["truoc"] == "Chưa có build" and len(goi) == 1
    assert "'<ten tab>'!I3 values [[\"sẵn build\"]]" in goi[0]
    kq = plan_tuan_san_build.ghi_san_build("AIP933", "2.5.0 (17)", dt.date(2026, 12, 21), tmp_path, chay=chay)
    assert kq["dong"] == 4
