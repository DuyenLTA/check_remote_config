"""Nut Dong y / Bo / Sua lai tren de xuat rut kinh nghiem; CHI chu bot (DISCORD_DUYET_USER_IDS) bam duoc.

custom_id `rcrkn:<hanh_dong>:<id>` (khong dung `rcr:` vi bot_nut_bam coi `rcr:<hd>:<id>` la id tin build). Trang thai
nam trong file, view timeout=None, moi tuong tac di qua on_interaction -> restart bot nut cu van chay.
Ghi chu "Sua lai" chi luu file + di kem hang cho; KHONG bao gio vao prompt Claude cua bot (kinh_nghiem_claude chi nhan mau).
Bam lan 2 / de xuat da xu ly -> tra loi rieng, khong doi gi.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import discord

from . import bot_hoi_dap, bot_nut_bam, kinh_nghiem_trang_thai as tt

log = logging.getLogger("rcr-bot")
TIEN_TO = "rcrkn"
HANG_CHO = "hang-cho-lam.jsonl"
MAX_GHI_CHU = 1000
DA_XU_LY = "Đề xuất này đã được xử lý hoặc không còn trong sổ — bot không đổi gì."


def view(de_xuat_id: str) -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    for hd, nhan, kieu in (("duyet", "Đồng ý", discord.ButtonStyle.success), ("bo", "Bỏ", discord.ButtonStyle.secondary),
                           ("sua", "Sửa lại", discord.ButtonStyle.primary)):
        v.add_item(discord.ui.Button(label=nhan, style=kieu, custom_id=f"{TIEN_TO}:{hd}:{de_xuat_id}"))
    return v


def view_da_duyet(de_xuat_id: str) -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    v.add_item(discord.ui.Button(label="Đã làm xong", style=discord.ButtonStyle.success,
                                 custom_id=f"{TIEN_TO}:xong:{de_xuat_id}"))
    return v


def _modal(de_xuat_id: str) -> discord.ui.Modal:
    m = discord.ui.Modal(title="Sửa lại đề xuất", timeout=None, custom_id=f"{TIEN_TO}:suagui:{de_xuat_id}")
    m.add_item(discord.ui.TextInput(label="Ghi chú cho phiên Claude làm", style=discord.TextStyle.paragraph,
                                    max_length=MAX_GHI_CHU, custom_id="ghi_chu", required=True))
    return m


def doc_ghi_chu(du_lieu: dict) -> str:
    """Gia tri o TextInput trong `data` cua modal_submit (khong can modal con song)."""
    for hang in (du_lieu or {}).get("components") or []:
        for c in hang.get("components") or []:
            if c.get("custom_id") == "ghi_chu":
                return str(c.get("value") or "").strip()[:MAX_GHI_CHU]
    return ""


def _them_hang_cho(out: Path, d: dict) -> None:
    f = Path(out) / tt.THU_MUC / HANG_CHO
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(d, ensure_ascii=False) + "\n")


async def _sua_tin(it: discord.Interaction, noi_dung: str, view_moi, file: discord.File | None = None) -> None:
    kw = {"content": noi_dung, "view": view_moi}
    if file is not None:
        kw["attachments"] = [file]
    try:
        await it.response.edit_message(**kw)
    except discord.HTTPException as e:       # tin bi xoa / het han: trang thai da ghi, chi bao rieng
        log.warning("sua tin de xuat loi: %s", e)
        try:
            await it.response.send_message(noi_dung[:1900], ephemeral=True)
        except discord.HTTPException as e2:        # interaction het han / da tra loi: trang thai da ghi, chi mat loi bao
            log.warning("bao rieng sau khi sua tin loi cung that bai: %s", e2)


def _duyet(out: Path, de_xuat_id: str, uid: int, ghi_chu: str = "") -> dict:
    d = tt.cap_nhat(out, de_xuat_id, trang_thai="duyet", ai_bam=uid, luc_bam=time.time(),
                    **({"ghi_chu_chu": ghi_chu} if ghi_chu else {}))
    _them_hang_cho(out, {"id": de_xuat_id, "luc_duyet": d["luc_bam"], "ai_duyet": uid,
                         "ghi_chu_chu": d.get("ghi_chu_chu", ""), "de_xuat": d})
    return d


async def _chap_nhan(bot, it, out: Path, de_xuat_id: str, ghi_chu: str = "") -> None:
    d = _duyet(out, de_xuat_id, it.user.id, ghi_chu)
    f = Path(out) / tt.THU_MUC / f"de-xuat-{de_xuat_id}.json"
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    ghi = f"\n📝 Ghi chú: {d['ghi_chu_chu']}" if d.get("ghi_chu_chu") else ""
    await _sua_tin(it, f"✅ Đồng ý — <@{it.user.id}> — chờ phiên Claude làm (code + test){ghi}"[:1900],
                   view_da_duyet(de_xuat_id), discord.File(f))


async def xu_ly(bot, it: discord.Interaction) -> None:
    cid = (it.data or {}).get("custom_id", "")
    phan = cid.split(":", 2)
    if len(phan) != 3 or phan[0] != TIEN_TO:
        return
    _, hd, de_xuat_id = phan
    if not bot_hoi_dap.la_chu(bot, it.user):          # moi nhanh, ke ca modal gui (co the bi lam gia)
        if hd == "suagui":
            await it.response.send_message("Chỉ chủ bot dùng được nút này.", ephemeral=True)
        else:
            await bot_nut_bam.bao_chu_bam_nut(bot, it, hd)
        return
    out = Path(bot.out)
    d = tt.doc(out)["de_xuat"].get(de_xuat_id)
    cho_phep = {"duyet": "cho", "bo": "cho", "sua": "cho", "suagui": "cho", "xong": "duyet"}
    if d is None or hd not in cho_phep or d.get("trang_thai") != cho_phep[hd]:
        await it.response.send_message(DA_XU_LY, ephemeral=True)
        return
    if hd == "duyet":
        await _chap_nhan(bot, it, out, de_xuat_id)
    elif hd == "suagui":
        await _chap_nhan(bot, it, out, de_xuat_id, doc_ghi_chu(it.data) or "(không có ghi chú)")
    elif hd == "bo":
        tt.cap_nhat(out, de_xuat_id, trang_thai="bo", ai_bam=it.user.id, luc_bam=time.time())
        await _sua_tin(it, f"🗑 Bỏ — <@{it.user.id}>", None)
    elif hd == "sua":
        await it.response.send_modal(_modal(de_xuat_id))
    else:                                              # xong
        tt.cap_nhat(out, de_xuat_id, trang_thai="da_lam", ai_bam=it.user.id, luc_bam=time.time())
        await _sua_tin(it, f"🏁 Đã làm xong — <@{it.user.id}>", None)
