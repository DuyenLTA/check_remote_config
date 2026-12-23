"""Kiem tra connector Google Sheets truoc 22:00: chi doc, khong ghi; thieu connector thi bao som o qa-auto."""

import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from rcr import bot_report_hang_ngay as w
from rcr import report_hang_ngay_kiem_connector as k

VN = timezone(timedelta(hours=7))
SID = "1" * 30


def claude_tra(tra_loi, ma=0):
    goi = []

    def chay(cmd, **kw):
        goi.append((cmd, kw))
        return SimpleNamespace(stdout=json.dumps({"result": tra_loi}), returncode=ma)

    chay.goi = goi
    return chay


def test_connector_ok():
    chay = claude_tra('xong\nKET_QUA: {"ok": true}')
    assert k.kiem_tra(SID, chay) == ""
    cmd, kw = chay.goi[0]
    assert "update_values" in " ".join(cmd)          # dung chung lenh voi luc ghi (cung quyen tool)
    assert "update_values" not in kw["input"]        # nhung prompt chi doc, khong ghi


def test_connector_chua_xac_thuc():
    chay = claude_tra('KET_QUA: {"ok": false, "loi": "Connector Google Sheets chua xac thuc"}')
    assert "chưa xác thực" in k.kiem_tra(SID, chay).lower() or "chua xac thuc" in k.kiem_tra(SID, chay)


def test_claude_khong_tra_ket_qua():
    assert k.kiem_tra(SID, claude_tra("", ma=1))


def test_claude_khong_chay_duoc():
    def chay(*a, **kw):
        raise OSError("khong co claude")

    assert "khong co claude" in k.kiem_tra(SID, chay)


def test_toi_luot_kiem_tra_21h30_thu_hai_den_thu_sau():
    t3 = datetime(2026, 12, 22, 21, 30, tzinfo=VN)
    assert w.toi_luot_kiem_tra(t3, "")
    assert not w.toi_luot_kiem_tra(datetime(2026, 12, 22, 21, 29, tzinfo=VN), "")
    assert not w.toi_luot_kiem_tra(datetime(2026, 12, 22, 22, 0, tzinfo=VN), "")     # den gio ghi thi khong kiem tra nua
    assert not w.toi_luot_kiem_tra(t3, "2026-12-22")
    assert not w.toi_luot_kiem_tra(datetime(2026, 12, 19, 21, 30, tzinfo=VN), "")    # thu 7


class Kenh:
    def __init__(self):
        self.tin = []

    async def send(self, noi_dung=None, **k):
        self.tin.append(noi_dung)


def _bot(tmp_path, kenh):
    async def _kenh_qa():
        return kenh

    return SimpleNamespace(vai_tro="chinh", out=tmp_path, _kenh_qa=_kenh_qa, duyet={42})


def test_thieu_connector_thi_bao_qa_auto_tag_chu(monkeypatch, tmp_path):
    kenh = Kenh()
    monkeypatch.setattr(w.kiem_tra, "kiem_tra", lambda sid, *a, **kw: "Connector Google Sheets chua xac thuc")
    monkeypatch.setenv("RC_PLAN_TUAN_SHEET", f"https://docs.google.com/spreadsheets/d/{SID}/edit")
    asyncio.run(w.kiem_tra_connector(_bot(tmp_path, kenh), datetime(2026, 12, 22, 21, 30, tzinfo=VN)))
    assert len(kenh.tin) == 1 and kenh.tin[0].startswith("<@42>") and "Google Sheets" in kenh.tin[0]
    assert "22:00" in kenh.tin[0]


def test_connector_ok_thi_im_lang(monkeypatch, tmp_path):
    kenh = Kenh()
    monkeypatch.setattr(w.kiem_tra, "kiem_tra", lambda sid, *a, **kw: "")
    monkeypatch.setenv("RC_PLAN_TUAN_SHEET", f"https://docs.google.com/spreadsheets/d/{SID}/edit")
    asyncio.run(w.kiem_tra_connector(_bot(tmp_path, kenh), datetime(2026, 12, 22, 21, 30, tzinfo=VN)))
    assert kenh.tin == []
