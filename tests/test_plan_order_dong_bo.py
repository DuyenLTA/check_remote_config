"""Dong bo order (dev) -> plan tuan (QA): chon tab, loc dong, so khop, prompt ghi, vong gio. Offline, xlsx tu dung."""

from __future__ import annotations

import asyncio
import datetime as dt
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import openpyxl
import pytest

from rcr import bot_update_plan, cli_update_plan, plan_order_dong_bo as dbo, plan_order_doc as od, plan_order_ghi, plan_order_plan_doc as pp
from rcr.models import RcError

THU_BA = dt.date(2026, 12, 15)
THU_BAY = dt.date(2026, 12, 19)
DD = ["Agent cập nhật: x", "", "Scope", "Base version", "App version", "Chi tiết", "Store", "Ưu tiên Dev", "Ưu tiên Test", "PIC Dev"]
PLAN_TD = ["STT", "Loại dự án", "OS", "Tên dự án", "App version ", "Detail ", "Ưu tiên", "PIC", "Trạng thái"]
APPLY = "- Apply IAA\n- SDK Widget"


def _xlsx(tmp_path, ten_file, tabs: dict) -> str:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for ten, dong in tabs.items():
        ws = wb.create_sheet(ten)
        for r in dong:
            ws.append(r)
    f = tmp_path / ten_file
    wb.save(f)
    return str(f)


ORDER_TUAN = [
    DD, ["Android App"], ["Update in-app"],
    ["", "AIP872", APPLY, "1.9.1", "2.0.0", "", "", 18, 18, "DungNT2"],
    ["", "", "- Update ai service (thêm event tracking)", "1.0.1", "1.1.0", "", "", 0, 0],
    ["Apply SDK"],
    ["", "AIP900", "- SDK 3.7.2", "1.0.0", "v1.1.0", "chi tiết thêm", "", 5, 7],
    ["", "", "- dòng con", "1.0.0", "1.2.0", "", "", 3, 3],
    ["iOS App"],
    ["", "AIP999", "- ios", "1", "9.9.9", "", "", 1, 1],
]


def _order(tmp_path, dong=None):
    # Ten tab xlsx export mat dau "/" -> "1412 - 1812"
    return _xlsx(tmp_path, "order.xlsx", {"Plan H1 2026": [["x"]], "712 - 1112": [["cu"]], "1412 - 1812": dong or ORDER_TUAN})


def _plan_dong():
    return [
        ["Plan "], PLAN_TD,
        ["5", "VSL - Android", "Android", "AIP872", "2.0.0", APPLY, 18, "DungNT2", "Testing"],
        ["6", "VSL - iOS", "iOS", "AIP500", "7.9.3", "ios", 3],
        ["7", "VSL - Android", "Android", "AIP900", "1.1.0", "cũ", 7],
        ["8", "VSL - Android", "Android", "AIP777", "1.0.0", "chỉ plan", 1],
        ["9", "VSL - Web", "Web", "AIP555", "1.0.0", "web", ""],
        [], ["LINK ORDER: x"], ["Report"], ["", "", "", "Tên dự án", "Thứ 2"],
        ["", "", "", "AIP872", "2.0.0", "report"],
    ]


def _plan(tmp_path, dong=None):
    return _xlsx(tmp_path, "plan.xlsx", {"0712-11122026": [["cu"]], "1412-18122026": dong or _plan_dong()})


def _order_mot(uu=18, ver="2.0.0", scope=APPLY):
    return [DD, ["Android App"], ["", "AIP872", scope, "", ver, "", "", uu, uu]]


def _plan_mot(detail=APPLY, uu=18, loai="VSL - Android", os_="Android"):
    return [["Plan "], PLAN_TD, ["5", loai, os_, "AIP872", "2.0.0", detail, uu]]


# --- chon tab ORDER -----------------------------------------------------------------------
@pytest.mark.parametrize("ten,ngay,co", [
    ("14/12 - 18/12", THU_BA, True), ("1412 - 1812", THU_BA, True), ("14/12 - 18/12", THU_BAY, True),
    ("7/12 - 11/12", THU_BAY, False), ("7/12 - 11/12", dt.date(2026, 12, 13), True),
    ("3/9 - 4/9", dt.date(2026, 9, 3), True), ("39 - 49", dt.date(2026, 9, 4), True),
    ("20/04 - 25/04 + T3/T4", dt.date(2026, 4, 25), True), ("20/04 - 25/04 + T3/T4", dt.date(2026, 4, 26), True),
    ("Plan H1/2026", THU_BA, False), ("Plan H12026", THU_BA, False),
    ("28/12 - 1/1", dt.date(2027, 1, 1), True), ("28/12 - 1/1", dt.date(2026, 12, 29), True),
])
def test_chon_tab_order(ten, ngay, co):
    assert (od.chon_tab([ten], ngay) == ten) is co


def test_chon_tab_order_nhieu_tab_lay_dung_tuan():
    assert od.chon_tab(["Plan H1/2026", "7/12 - 11/12", "14/12 - 18/12"], THU_BA) == "14/12 - 18/12"


def test_chon_tab_order_bo_tab_nam_cu_trung_ten():
    # "15/12 - 21/12" la tab nam 2025 (thu 2 -> CN); nam nay la thu 3 -> thu 2 sau, khong duoc lay thay tab 14/12 - 18/12
    assert od.chon_tab(["15/12 - 21/12", "14/12 - 18/12"], THU_BA) == "14/12 - 18/12"
    assert od.chon_tab(["15/12 - 19/12", "14/12 - 18/12"], THU_BA) == "14/12 - 18/12"     # cung tuan ISO nhung bat dau thu 3


def test_link_order_mac_dinh_va_ghi_de():
    assert od.ID_MAC_DINH in od.link_order("")
    assert od.link_order("abc" * 8) == "https://docs.google.com/spreadsheets/d/" + "abc" * 8
    assert od.link_order("https://docs.google.com/spreadsheets/d/zzz/edit") == "https://docs.google.com/spreadsheets/d/zzz/edit"


# --- doc ORDER ----------------------------------------------------------------------------
def test_doc_order_bo_dong_uu_tien_0_ke_thua_ma_va_dung_o_ios(tmp_path):
    o = od.doc_order(_order(tmp_path), THU_BA)
    khoa = {(d["ma"], d["version"]): d for d in o["dong"]}
    assert o["tab"] == "1412 - 1812" and o["bo_qua_0"] == 1
    assert ("AIP872", "1.1.0") not in khoa            # "Update ai service" uu tien 0
    assert khoa[("AIP872", "2.0.0")]["detail"] == APPLY and khoa[("AIP872", "2.0.0")]["uu_tien"] == "18"
    assert khoa[("AIP900", "1.1.0")]["detail"] == "- SDK 3.7.2\nchi tiết thêm"          # "v" bi bo, them Chi tiet
    assert khoa[("AIP900", "1.2.0")]["uu_tien"] == "3"                                  # dong con ke thua ma
    assert not any(k[0] == "AIP999" for k in khoa)                                       # sau muc iOS


def test_doc_order_khong_co_tab_tuan(tmp_path):
    o = od.doc_order(_order(tmp_path), dt.date(2026, 11, 2))
    assert o["tab"] is None and o["dong"] == [] and "chưa có tab" in o["lydo"]


# --- so khop ------------------------------------------------------------------------------
def _kh(tmp_path, order=None, plan=None):
    return dbo.tinh(od.doc_order(_order(tmp_path, order), THU_BA), pp.doc_plan(_plan(tmp_path, plan), THU_BA))


def test_khop_sua_chen_va_chi_plan(tmp_path):
    kh = _kh(tmp_path)
    assert kh["co_viec"] and [s["dong"] for s in kh["sua"]] == [5]       # chi AIP900 1.1.0 (dong 5); AIP872 giong het
    assert kh["sua"][0]["ghi"] == [{"o": "F5", "cu": "cũ", "moi": "- SDK 3.7.2\nchi tiết thêm"}]   # uu tien 7 = 7 giu nguyen
    # AIP900 1.2.0 thieu -> chen sau dong Android cuoi (6), truoc dong Web
    assert kh["them"]["sau_dong"] == 6 and kh["them"]["ma_sau"] == "AIP777"
    d = kh["them"]["dong"][0]
    assert d["hang"] == 7 and len(d["ghi"]) == 1
    assert d["ghi"][0] == {"khoang": "B7:G7", "values": [["VSL - Android", "Android", "AIP900", "1.2.0", "- dòng con", 3]]}
    assert kh["chi_plan"] == ["AIP777 1.0.0"]                             # khong xoa, chi bao


def test_khong_dung_dong_khac_android_va_report(tmp_path):
    kh = _kh(tmp_path)
    assert {g["o"][1:] for s in kh["sua"] for g in s["ghi"]} == {"5"}
    assert "AIP555" not in str(kh) and "AIP500" not in str(kh)


def test_version_co_v_khop_va_uu_tien_doi(tmp_path):
    kh = _kh(tmp_path, _order_mot(uu=20, ver="v2.0.0"), _plan_mot())
    assert kh["them"] is None
    assert kh["sua"][0]["ghi"] == [{"o": "G3", "cu": "18", "moi": 20}]


def test_detail_khac_khoang_trang_xuong_dong_la_khop(tmp_path):
    kh = _kh(tmp_path, _order_mot(scope="- Apply IAA  - SDK Widget"), _plan_mot())
    assert not kh["co_viec"]


def test_dong_plan_trong_loai_os_duoc_dien(tmp_path):
    kh = _kh(tmp_path, _order_mot(), _plan_mot(loai="", os_=""))
    assert [g["o"] for g in kh["sua"][0]["ghi"]] == ["B3", "C3"]


def test_da_khop_thi_khong_co_viec(tmp_path):
    kh = _kh(tmp_path, _order_mot(), _plan_mot())
    assert kh == {"sua": [], "them": None, "chi_plan": [], "co_viec": False}


# --- ke hoach tong + dong bo --------------------------------------------------------------
def _gia_tai(monkeypatch, order, plan):
    monkeypatch.setenv("RC_PLAN_TUAN_SHEET", "https://docs.google.com/spreadsheets/d/" + "p" * 25)
    monkeypatch.setattr(dbo.tc_source, "tai_ve", lambda link, out: order)
    monkeypatch.setattr(dbo.plan_tuan, "tai", lambda link, out: plan)


def test_ke_hoach_khong_co_tab_plan_thi_khong_viec(monkeypatch, tmp_path):
    plan = _xlsx(tmp_path, "p2.xlsx", {"0712-11122026": [["cu"]]})
    _gia_tai(monkeypatch, _order(tmp_path), plan)
    kh = dbo.ke_hoach(tmp_path, THU_BA)
    assert not kh["co_viec"] and "plan chưa có tab" in kh["lydo"]
    assert "Không đồng bộ" in bot_update_plan.tom_tat(kh)


def test_dong_bo_khong_viec_khong_goi_claude(monkeypatch, tmp_path):
    order = _xlsx(tmp_path, "o2.xlsx", {"1412 - 1812": _order_mot()})
    plan = _xlsx(tmp_path, "p3.xlsx", {"1412-18122026": _plan_mot()})
    _gia_tai(monkeypatch, order, plan)
    monkeypatch.setenv("RC_PLAN_TUAN_GHI", "1")
    chay = MagicMock()
    kh = dbo.dong_bo(tmp_path, THU_BA, chay)
    assert not kh["co_viec"] and chay.call_count == 0
    assert "đã khớp" in bot_update_plan.tom_tat(kh)


def test_dong_bo_goi_claude_voi_prompt_co_kiem_tra(monkeypatch, tmp_path):
    _gia_tai(monkeypatch, _order(tmp_path), _plan(tmp_path))
    monkeypatch.setenv("RC_PLAN_TUAN_GHI", "1")
    chay = MagicMock(return_value=SimpleNamespace(
        stdout=json.dumps({"result": 'xong\nKET_QUA: {"ok": true, "tab": "14/12-18/12/2026"}'}), returncode=0))
    kh = dbo.dong_bo(tmp_path, THU_BA, chay)
    lenh = " ".join(chay.call_args.args[0])
    assert plan_order_ghi.BATCH in lenh and "get_values" in lenh and "update_values" in lenh
    prompt = chay.call_args.kwargs["input"]
    assert "KHONG ghi gi" in prompt and "phai chua ma app 'AIP900'" in prompt and "phai chua ma app 'AIP777'" in prompt
    assert "'Tên dự án'" in prompt and '"insertDimension"' in prompt and '"startIndex": 6, "endIndex": 7' in prompt
    # dong them giong dong tren (chep dinh dang) va o version la chu thuan, khong bi doan thanh ngay (user 15/12/2026)
    assert '"pasteType": "PASTE_FORMAT"' in prompt and '"numberFormat": {"type": "TEXT"}' in prompt
    assert "update_values" not in prompt.split("BUOC 4")[1].replace("khong dung update_values", "")
    assert '"- SDK 3.7.2\\nchi tiết thêm"' in prompt and '"rowIndex": 4, "columnIndex": 5' in prompt and "Report" in prompt
    assert plan_order_ghi.tao_prompt(kh) == prompt                         # tat dinh


def test_dong_bo_claude_bao_sai_thi_loi(monkeypatch, tmp_path):
    _gia_tai(monkeypatch, _order(tmp_path), _plan(tmp_path))
    monkeypatch.setenv("RC_PLAN_TUAN_GHI", "1")
    chay = MagicMock(return_value=SimpleNamespace(
        stdout=json.dumps({"result": 'KET_QUA: {"ok": false, "loi": "dong 5 khac"}'}), returncode=0))
    with pytest.raises(RcError, match="dong 5 khac"):
        dbo.dong_bo(tmp_path, THU_BA, chay)


def test_cong_tat_ghi_plan(monkeypatch, tmp_path):
    monkeypatch.setenv("RC_PLAN_TUAN_SHEET", "https://docs.google.com/spreadsheets/d/" + "p" * 25)
    monkeypatch.setenv("RC_PLAN_TUAN_GHI", "0")
    with pytest.raises(RcError, match="đang tắt"):
        dbo.dong_bo(tmp_path, THU_BA, MagicMock())


def test_cli_dry_run_khong_goi_claude(monkeypatch, tmp_path, capsys):
    _gia_tai(monkeypatch, _order(tmp_path), _plan(tmp_path))
    monkeypatch.setattr(plan_order_ghi, "ghi", MagicMock(side_effect=AssertionError("khong duoc ghi")))
    assert cli_update_plan.main(["--dry-run", "--ngay", "2026-12-15", "--out-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "[dry-run]" in out and "Sửa 1 dòng" in out and "Thêm 1 dòng" in out and "Xoá: không dòng nào" in out and "AIP777 1.0.0" in out


# --- Discord ------------------------------------------------------------------------------
def test_vong_gio_khong_lam_gi_o_may_phu():
    bot = SimpleNamespace(vai_tro="phu", wait_until_ready=AsyncMock(), is_closed=lambda: False)
    asyncio.run(asyncio.wait_for(bot_update_plan.vong_lap(bot), 1))
    bot.wait_until_ready.assert_not_called()


def test_vong_gio_chinh_chi_bao_khi_co_thay_doi(monkeypatch, tmp_path):
    kenh = SimpleNamespace(send=AsyncMock())
    dung = iter([False, False, True])
    bot = SimpleNamespace(vai_tro="chinh", wait_until_ready=AsyncMock(), is_closed=lambda: next(dung), out=tmp_path,
                          _kenh_qa=AsyncMock(return_value=kenh))
    kqs = iter([{"co_viec": False}, {"co_viec": True, "tab": "t", "tab_order": "o", "chi_plan": [], "them": None,
                                   "sua": [{"dong": 5, "ma": "A", "version": "1.0.0", "truong": ["Detail", "Ưu tiên"]}]}])
    monkeypatch.setattr(bot_update_plan.dbo, "dong_bo", lambda out: next(kqs))
    monkeypatch.setattr(bot_update_plan.plan_tuan_ghi, "bat", lambda: True)

    async def ngu(_):
        return None
    monkeypatch.setattr(bot_update_plan.asyncio, "sleep", ngu)
    asyncio.run(bot_update_plan.vong_lap(bot))
    assert kenh.send.await_count == 1 and "Sửa 1 dòng" in kenh.send.await_args.args[0] and "dòng 5: A 1.0.0 — Detail, Ưu tiên" in kenh.send.await_args.args[0]


def test_lenh_chi_qa_duoc_duyet():
    it = SimpleNamespace(user=SimpleNamespace(id=2), response=SimpleNamespace(send_message=AsyncMock()))
    asyncio.run(bot_update_plan.lenh_update_plan(SimpleNamespace(_duoc_duyet=lambda u: False), it))
    assert "Chỉ QA" in it.response.send_message.await_args.args[0]


# --- sheet order rieng tu: doc qua Claude (chi tool doc) -----------------------------------
def _stream(*ket_qua) -> str:
    dong = [json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "x"}]}}), "khong phai json"]
    for k in ket_qua:
        dong.append(json.dumps({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "1", "content": json.dumps(k, ensure_ascii=False)}]}}))
    return "\n".join(dong)


def test_order_rieng_tu_doc_qua_claude_chi_tool_doc(monkeypatch, tmp_path):
    from rcr import plan_order_doc_qua_claude as q

    luoi = [[c for c in r] for r in ORDER_TUAN]
    cac = iter([_stream({"content": {"sheets": [{"properties": {"title": "Plan H1/2026"}},
                                                 {"properties": {"title": "14/12 - 18/12"}}]}}),
                _stream({"range": "x", "values": luoi})])
    goi = []

    def chay(cmd, **k):
        goi.append((cmd, k["input"]))
        return SimpleNamespace(stdout=next(cac), returncode=0)

    def tai_loi(link, out):
        raise RcError("HTTP Error 401: Unauthorized")
    monkeypatch.setenv("RC_PLAN_TUAN_SHEET", "https://docs.google.com/spreadsheets/d/" + "p" * 25)
    monkeypatch.setattr(dbo.tc_source, "tai_ve", tai_loi)
    monkeypatch.setattr(dbo.plan_tuan, "tai", lambda link, out: _plan(tmp_path))
    kh = dbo.ke_hoach(tmp_path, THU_BA, chay)
    assert kh["co_viec"] and kh["tab_order"] == "1412 - 1812"
    assert len(goi) == 2 and all("update_values" not in " ".join(c) and "insert_dimension" not in " ".join(c) for c, _ in goi)
    assert "CHI DOC" in goi[0][1] and "'14/12 - 18/12'!A1:Z400" in goi[1][1]
    assert q.ket_qua_tool("khong phai json\n") == []


def test_order_rieng_tu_claude_cung_loi_thi_bao_loi(monkeypatch, tmp_path):
    monkeypatch.setenv("RC_PLAN_TUAN_SHEET", "https://docs.google.com/spreadsheets/d/" + "p" * 25)

    def tai_loi(link, out):
        raise RcError("HTTP Error 401: Unauthorized")
    monkeypatch.setattr(dbo.tc_source, "tai_ve", tai_loi)
    with pytest.raises(RcError, match="không đọc được sheet order"):
        dbo.ke_hoach(tmp_path, THU_BA, MagicMock(return_value=SimpleNamespace(stdout="", returncode=1)))


def test_dong_moi_ghi_version_dang_chu_va_chep_dinh_dang_dong_tren():
    from rcr import plan_order_ghi as g
    kh = {"so_cot": 13, "cot_ver": 4, "them": {"sau_dong": 28, "dong": [
        {"hang": 29, "o": {1: "VSL - Android", 2: "Android", 3: "AIP882", 4: "4.7.2", 5: "- Apply SDK 3.7.2", 6: 11}}]}}
    req = g._yeu_cau({**kh, "sua": []})
    assert req[0]["insertDimension"]["range"]["startIndex"] == 28 and req[0]["insertDimension"]["range"]["endIndex"] == 29
    cp = req[1]["copyPaste"]
    assert cp["source"]["startRowIndex"] == 27 and cp["destination"]["startRowIndex"] == 28 and cp["source"]["endColumnIndex"] == 13
    o = {r["updateCells"]["start"]["columnIndex"]: r["updateCells"]["rows"][0]["values"][0]["userEnteredValue"]
         for r in req if "updateCells" in r}
    assert o[4] == {"stringValue": "4.7.2"} and o[6] == {"numberValue": 11}


def test_doc_plan_tieu_de_ten_du_an_task(tmp_path):
    """Tab 2112-25122026: o tieu de "Tên dự án/task" van la cot ten (truoc day bao thieu dong tieu de)."""
    td = ["STT", "Loại dự án", "OS", "Tên dự án/task", "App version ", "Detail ", "Ưu tiên", "PIC", "Trạng thái"]
    dong = [["Plan "], td, ["5", "VSL - Android", "Android", "AIP893", "2.9.0", APPLY, 15, "Duyên", "Testing"]]
    plan = pp.doc_plan(_xlsx(tmp_path, "plan.xlsx", {"2112-25122026": dong}), dt.date(2026, 12, 21))
    assert plan["cot"]["ten"] == 3 and plan["dong"][0]["ma"] == "AIP893"
