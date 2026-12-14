"""Nhac chu bot menu bug mo qua lau chua duyet (do 14/12/2026: ~65% menu bug khong ai bam Log / Khong co bug that).

Menu "mo" = tin build co `bugs` ma `jira` van None. Moi menu nhac dung 1 lan cho moi `luc_menu`: cho vao tin chinh
`nhac_luc_menu` de restart bot khong nhac lai; menu dung lai (luot chay lai -> `luc_menu` moi) thi duoc nhac lai.
Tin cu khong co `luc_menu` bi bo qua de khong spam menu truoc ngay trien khai.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time

import discord

from . import bot_forum

log = logging.getLogger("rcr-bot")

CHU_KY = 600            # 10 phut quet 1 lan
GIO_MAC_DINH = 24
TOI_DA_DONG = 20        # DM khong dai: qua so nay chi ghi "... con N menu"


def gio() -> float:
    """So gio menu mo thi bi nhac. 0 (hoac gia tri hong am) = tat."""
    try:
        return max(0.0, float(os.environ.get("RCR_NHAC_MENU_BUG_GIO", GIO_MAC_DINH)))
    except ValueError:
        log.warning("RCR_NHAC_MENU_BUG_GIO khong phai so, dung mac dinh %d", GIO_MAC_DINH)
        return float(GIO_MAC_DINH)


def can_nhac(tin: dict, bay_gio: float, so_gio: float, dang_log=()) -> list[dict]:
    """Cac tin menu mo qua `so_gio` gio ma chua nhac o dot mo menu nay. Ham thuan de test."""
    ra = []
    for c in tin.values():
        luc = c.get("luc_menu")
        if not (c.get("bugs") and c.get("jira") is None and isinstance(luc, (int, float)) and luc):
            continue                                   # da duyet / khong co menu / menu cu khong co moc gio
        if bay_gio - luc < so_gio * 3600 or c.get("nhac_luc_menu") == luc:
            continue
        if c.get("msg_id") in dang_log:                # dang log Jira: sap duyet xong, dung nhac
            continue
        ra.append(c)
    return sorted(ra, key=lambda c: c["luc_menu"])


def _dong(bot, c: dict, link_kenh: str) -> str:
    """Link dung tu id (nhu bot_forum.link_tin), khong fetch tin: fetch qua _tin_qa se mo lai bai Forum da archive."""
    ten = f"{c.get('ma', '?')} {c.get('version', '')}".strip()
    mo_ta = f"**{ten}** — {len(c.get('bugs') or [])} bug"
    if not link_kenh:
        return mo_ta
    return f"{mo_ta} — {bot_forum.link_tin(bot, c, link_kenh)}"


async def _link_kenh(bot) -> str:
    try:
        kenh = await bot._kenh_qa()
        return f"https://discord.com/channels/{kenh.guild.id}/{kenh.id}"
    except Exception:                    # noqa: BLE001 - mat quyen / kenh la: van nhac, chi thieu link
        return ""


async def nhac(bot, bay_gio: float | None = None) -> int:
    """Gom moi menu den han thanh 1 DM cho chu bot. Tra so menu da nhac (0 neu khong co / gui hong het)."""
    so_gio = gio()
    chon = can_nhac(bot.q.tin, bay_gio or time.time(), so_gio, bot.dang_log) if so_gio else []
    if not chon:
        return 0
    link_kenh = await _link_kenh(bot)
    dong = [_dong(bot, c, link_kenh) for c in chon[:TOI_DA_DONG]]
    if len(chon) > TOI_DA_DONG:
        dong.append(f"… còn {len(chon) - TOI_DA_DONG} menu")
    noi_dung = (f"📋 {len(chon)} menu bug mở quá {so_gio:g} giờ chưa duyệt (Log Jira / Không có bug thật):\n"
                + "\n".join(dong))
    da_gui = 0
    for uid in getattr(bot, "duyet", set()):
        try:
            await (await bot.fetch_user(uid)).send(noi_dung, allowed_mentions=discord.AllowedMentions.none())
            da_gui += 1
        except discord.HTTPException:
            log.warning("khong nhac duoc chu bot %s (menu bug quen duyet)", uid)
    if not da_gui:
        return 0                                       # khong ai nhan duoc -> khong danh dau, nhip sau thu lai
    for c in chon:                                     # sau cac await: lay ban ghi HIEN TAI, khong ghi ban chup cu
        hien = bot.q.tin_cua(c["msg_id"])
        if hien is not None and hien.get("luc_menu") == c["luc_menu"]:
            hien["nhac_luc_menu"] = c["luc_menu"]      # menu da dung lai (luc_menu moi) thi de nhip sau nhac theo moc moi
            bot.q.nho_tin(hien)
    return len(chon)


async def vong_lap(bot) -> None:
    await bot.wait_until_ready()
    while not bot.is_closed():
        try:
            n = await nhac(bot)
            if n:
                log.info("nhac %d menu bug quen duyet", n)
        except Exception as exc:              # noqa: BLE001 - loi Discord/file khong duoc giet vong lap, 10 phut thu lai
            log.warning("nhac menu bug loi: %s", exc)
        await asyncio.sleep(CHU_KY)
