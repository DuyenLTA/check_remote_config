"""Nut de xuat rut kinh nghiem: chi chu bot doi duoc trang thai; bam lai an toan; ghi chu Sua lai khong vao prompt."""

import asyncio
import inspect
from types import SimpleNamespace

from rcr import bot_nut_kinh_nghiem as n, kinh_nghiem_claude, kinh_nghiem_trang_thai as tt


def _bot(tmp_path, cho=True):
    gui = []

    async def fetch_user(uid):
        async def send(chu, **k):
            gui.append((uid, chu))
        return SimpleNamespace(send=send)
    tt.luu(tmp_path, {"lan_cuoi": "", "tom_tat": {}, "de_xuat": {
        "KN1": {"id": "KN1", "dau_van_tay": "d", "trang_thai": "cho" if cho else "bo"}}})
    return SimpleNamespace(out=tmp_path, duyet={1}, fetch_user=fetch_user), gui


def _it(uid, cid, data=None):
    tra = {"send": [], "edit": [], "modal": []}

    async def send_message(chu, **k):
        tra["send"].append((chu, k))

    async def edit_message(**k):
        tra["edit"].append(k)

    async def send_modal(m):
        tra["modal"].append(m)
    d = {"custom_id": cid, **(data or {})}
    it = SimpleNamespace(data=d, user=SimpleNamespace(id=uid, display_name="Dev A"),
                         message=SimpleNamespace(jump_url="https://x/1", components=[]),
                         response=SimpleNamespace(send_message=send_message, edit_message=edit_message,
                                                  send_modal=send_modal))
    return it, tra


def _hang_cho(tmp_path):
    f = tmp_path / "kinh-nghiem" / n.HANG_CHO
    return f.read_text(encoding="utf-8").splitlines() if f.exists() else []


def _trang_thai(tmp_path):
    return tt.doc(tmp_path)["de_xuat"]["KN1"]["trang_thai"]


def test_nguoi_khac_bam_dong_y_khong_doi_gi(tmp_path):
    bot, gui = _bot(tmp_path)
    it, tra = _it(2, "rcrkn:duyet:KN1")
    asyncio.run(n.xu_ly(bot, it))
    assert _trang_thai(tmp_path) == "cho" and _hang_cho(tmp_path) == [] and tra["edit"] == []
    assert tra["send"][0][1]["ephemeral"] is True
    assert gui and gui[0][0] == 1 and "Dev A" in gui[0][1]


def test_chu_bam_dong_y_va_bam_lai_khong_them_dong(tmp_path):
    bot, _ = _bot(tmp_path)
    it, tra = _it(1, "rcrkn:duyet:KN1")
    asyncio.run(n.xu_ly(bot, it))
    assert _trang_thai(tmp_path) == "duyet" and len(_hang_cho(tmp_path)) == 1
    assert (tmp_path / "kinh-nghiem" / "de-xuat-KN1.json").exists()
    assert tra["edit"][0]["view"].children[0].custom_id == "rcrkn:xong:KN1"
    it2, tra2 = _it(1, "rcrkn:duyet:KN1")
    asyncio.run(n.xu_ly(bot, it2))
    assert len(_hang_cho(tmp_path)) == 1 and tra2["send"][0][1]["ephemeral"] is True and tra2["edit"] == []


def test_chu_bam_bo_va_xong(tmp_path):
    bot, _ = _bot(tmp_path)
    it, tra = _it(1, "rcrkn:bo:KN1")
    asyncio.run(n.xu_ly(bot, it))
    assert _trang_thai(tmp_path) == "bo" and tra["edit"][0]["view"] is None and _hang_cho(tmp_path) == []
    tt.cap_nhat(tmp_path, "KN1", trang_thai="duyet")
    asyncio.run(n.xu_ly(bot, _it(1, "rcrkn:xong:KN1")[0]))
    assert _trang_thai(tmp_path) == "da_lam"


def test_sua_lai_mo_modal_roi_modal_gui_luu_ghi_chu(tmp_path):
    bot, _ = _bot(tmp_path)
    it, tra = _it(1, "rcrkn:sua:KN1")
    asyncio.run(n.xu_ly(bot, it))
    assert len(tra["modal"]) == 1 and tra["modal"][0].custom_id == "rcrkn:suagui:KN1" and _trang_thai(tmp_path) == "cho"
    comp = {"components": [{"components": [{"custom_id": "ghi_chu", "value": "  chi sua nguong thoi  "}]}]}
    it2, tra2 = _it(1, "rcrkn:suagui:KN1", comp)
    asyncio.run(n.xu_ly(bot, it2))
    d = tt.doc(tmp_path)["de_xuat"]["KN1"]
    assert d["trang_thai"] == "duyet" and d["ghi_chu_chu"] == "chi sua nguong thoi"
    assert "chi sua nguong thoi" in _hang_cho(tmp_path)[0]


def test_nguoi_khac_gui_modal_bi_chan(tmp_path):
    bot, _ = _bot(tmp_path)
    comp = {"components": [{"components": [{"custom_id": "ghi_chu", "value": "x"}]}]}
    it, tra = _it(2, "rcrkn:suagui:KN1", comp)
    asyncio.run(n.xu_ly(bot, it))
    assert _trang_thai(tmp_path) == "cho" and _hang_cho(tmp_path) == [] and tra["send"][0][1]["ephemeral"] is True


def test_de_xuat_khong_con_trong_so(tmp_path):
    bot, _ = _bot(tmp_path)
    it, tra = _it(1, "rcrkn:duyet:KN999")
    asyncio.run(n.xu_ly(bot, it))
    assert tra["send"][0][0] == n.DA_XU_LY and _hang_cho(tmp_path) == []


def test_ghi_chu_chu_khong_vao_prompt_claude():
    src = inspect.getsource(kinh_nghiem_claude)
    assert "ghi_chu_chu" not in src and "kinh_nghiem_trang_thai" not in src


def test_sua_tin_loi_va_gui_rieng_cung_loi_khong_nem_ra():
    import discord
    loi = discord.HTTPException(SimpleNamespace(status=404, reason="x"), "het han")
    it, _ = _it(1, "rcrkn:bo:KN1")

    async def hong(*a, **k):
        raise loi
    it.response.edit_message = hong
    it.response.send_message = hong
    asyncio.run(n._sua_tin(it, "noi dung", None))
