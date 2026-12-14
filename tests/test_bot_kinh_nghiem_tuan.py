"""Vong tuan: lich Thu Hai 08:00, Claude loi / Discord loi, khong dang trung, khong goi Claude 2 lan."""

import asyncio
from datetime import datetime
from types import SimpleNamespace

import discord
import pytest

from rcr import bot_kinh_nghiem_tuan as w, kinh_nghiem_trang_thai as tt

T2_8H = datetime(2026, 12, 21, 8, 0)      # Thu Hai


def test_toi_luot():
    assert not w.toi_luot(datetime(2026, 12, 20, 9, 0), "")           # Chu nhat
    assert not w.toi_luot(datetime(2026, 12, 21, 7, 59), "")          # Thu Hai chua 08:00
    assert w.toi_luot(T2_8H, "2026-12-14")
    assert not w.toi_luot(T2_8H, "2026-12-21")                        # da chay hom nay
    assert w.toi_luot(datetime(2026, 12, 22, 3, 0), "2026-12-14")      # bot tat Thu Hai -> chay bu
    assert not w.toi_luot(datetime(2026, 12, 22, 3, 0), "2026-12-21")
    assert not w.toi_luot(datetime(2026, 12, 24, 9, 0), "2026-12-14")  # qua Thu Tu thi doi tuan sau


def test_co_tat_bang_env(monkeypatch):
    monkeypatch.setattr(w, "env", lambda k: "0")
    assert not w.bat()
    monkeypatch.setattr(w, "env", lambda k: "")
    assert w.bat()


class Kenh:
    def __init__(self, loi=False, thread_loi=False, id=5):
        self.id, self.loi, self.thread_loi, self.tin, self.con = id, loi, thread_loi, [], None

    async def send(self, noi_dung=None, **k):
        if self.loi:
            raise discord.HTTPException(SimpleNamespace(status=500, reason="x"), "boom")
        self.tin.append((noi_dung, k))
        m = SimpleNamespace(id=100 + len(self.tin))

        async def create_thread(**kw):
            if self.thread_loi:
                raise discord.Forbidden(SimpleNamespace(status=403, reason="x"), "no")
            self.con = Kenh(id=77)
            return self.con
        m.create_thread = create_thread
        return m


async def _aw(x):
    return x


def _bot(tmp_path, kenh):
    return SimpleNamespace(out=tmp_path, duyet={1}, q=SimpleNamespace(tin={}), bi_mat=lambda: [],
                           _kenh_qa=lambda: _aw(kenh), get_channel=lambda i: kenh.con)


def _mau(monkeypatch):
    monkeypatch.setattr(w, "gom_mau", lambda d: [{"id": "M01", "so_lan": 3}])


def _de(i="KN1", dau="d1"):
    return {"id": i, "van_de": "v", "bang_chung": ["M01"], "vi_du": [], "de_xuat_sua": "s", "loai": "khac",
            "file_lien_quan": [], "dau_van_tay": dau}


def test_khong_mau_khong_goi_claude_van_dang_so_do(tmp_path, monkeypatch):
    goi = []
    monkeypatch.setattr(w.kinh_nghiem_claude, "soat", lambda *a, **k: goi.append(1))
    k = Kenh()
    assert asyncio.run(w.chay_tuan(_bot(tmp_path, k), T2_8H)) == 0
    assert goi == [] and len(k.tin) == 1 and tt.doc(tmp_path)["lan_cuoi"] == "2026-12-21"


def test_claude_loi_van_dang_so_do(tmp_path, monkeypatch):
    _mau(monkeypatch)
    monkeypatch.setattr(w.kinh_nghiem_claude, "soat", lambda *a, **k: {"de_xuat": [], "loi": "Claude quá 15 phút"})
    k = Kenh()
    asyncio.run(w.chay_tuan(_bot(tmp_path, k), T2_8H))
    assert "Claude quá 15 phút" in k.tin[0][1]["embed"].description


def test_dang_thread_nut_va_trang_thai(tmp_path, monkeypatch):
    _mau(monkeypatch)
    monkeypatch.setattr(w.kinh_nghiem_claude, "soat", lambda *a, **k: {"de_xuat": [_de()], "loi": ""})
    k = Kenh()
    assert asyncio.run(w.chay_tuan(_bot(tmp_path, k), T2_8H)) == 1
    assert "<@1>" in k.tin[0][0] and len(k.con.tin) == 1
    ids = [b.custom_id for b in k.con.tin[0][1]["view"].children]
    assert ids == ["rcrkn:duyet:KN1", "rcrkn:bo:KN1", "rcrkn:sua:KN1"]
    d = tt.doc(tmp_path)
    assert d["de_xuat"]["KN1"]["trang_thai"] == "cho" and d["de_xuat"]["KN1"]["kenh_id"] == 77


def test_thieu_quyen_thread_dang_thang_qa_auto(tmp_path, monkeypatch):
    _mau(monkeypatch)
    monkeypatch.setattr(w.kinh_nghiem_claude, "soat", lambda *a, **k: {"de_xuat": [_de()], "loi": ""})
    k = Kenh(thread_loi=True)
    asyncio.run(w.chay_tuan(_bot(tmp_path, k), T2_8H))
    assert len(k.tin) == 2 and tt.doc(tmp_path)["de_xuat"]["KN1"]["kenh_id"] == 5


def test_discord_loi_khong_ghi_lan_cuoi_va_thu_lai_khong_goi_claude_2_lan(tmp_path, monkeypatch):
    _mau(monkeypatch)
    goi = []
    monkeypatch.setattr(w.kinh_nghiem_claude, "soat", lambda *a, **k: goi.append(1) or {"de_xuat": [_de()], "loi": ""})
    with pytest.raises(discord.HTTPException):
        asyncio.run(w.chay_tuan(_bot(tmp_path, Kenh(loi=True)), T2_8H))
    assert tt.doc(tmp_path)["lan_cuoi"] == ""
    k = Kenh()
    assert asyncio.run(w.chay_tuan(_bot(tmp_path, k), T2_8H)) == 1
    assert goi == [1] and tt.doc(tmp_path)["lan_cuoi"] == "2026-12-21"


def test_de_xuat_da_bo_khong_dang_lai(tmp_path, monkeypatch):
    _mau(monkeypatch)
    now = T2_8H.timestamp()
    tt.luu(tmp_path, {"lan_cuoi": "", "tom_tat": {}, "de_xuat": {"CU": {"dau_van_tay": "d1", "trang_thai": "bo",
                                                                       "luc_bam": now - 86400}}})
    monkeypatch.setattr(w.kinh_nghiem_claude, "soat", lambda *a, **k: {"de_xuat": [_de()], "loi": ""})
    k = Kenh()
    assert asyncio.run(w.chay_tuan(_bot(tmp_path, k), T2_8H)) == 0
    assert "KN1" not in tt.doc(tmp_path)["de_xuat"]


def test_loi_job_khong_giet_vong_lap(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "CHU_KY", 0)
    monkeypatch.setattr(w, "toi_luot", lambda *a: True)
    monkeypatch.setattr(w, "bat", lambda: True)
    n = []

    async def hong(bot, bay_gio=None):
        n.append(1)
        raise RuntimeError("boom")
    monkeypatch.setattr(w, "chay_tuan", hong)

    async def chay():
        async def san():
            return None
        bot = SimpleNamespace(out=tmp_path, wait_until_ready=san, is_closed=lambda: len(n) >= 2)
        await w.vong_lap(bot)
    asyncio.run(chay())
    assert len(n) == 2
