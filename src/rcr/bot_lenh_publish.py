"""Lenh slash /publish-report: publish file report HTML dinh kem mot tin cua bot thanh artifact claude.ai.

Bot chay luot bang `claude -p` - khong co tool Artifact nen khong tu publish duoc. User chot 02/12/2026: publish khi
QA goi, khong chay vong `/loop` thuong truc (ton token). Cach lam:

  1. QA go `/publish-report link_tin:<link tin goc>` -> bot tai file .html dinh kem tin do vao `out/publish-discord/`,
     ghi hang cho `bot_cho_publish` (kenh + tin goc) va them dong CHO vao tin goc.
  2. Bot danh thuc phien Claude Code tuong tac dang ngoi cho tren may bot (tmux `rcr-publish`, khong /loop - ngoi
     yen khong ton token): go `/clear` roi `/publish-report hang-cho`.
  3. Phien do publish tung file trong hang cho, `rcr-publish xong <id> <url>`; vong `bot_cho_publish.vong_lap` thay
     dong CHO trong tin goc bang link, cho qua lau thi mo lai phien + canh bao QA.
"""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import subprocess
from pathlib import Path

import discord
from discord import app_commands

from . import bot_cho_publish

log = logging.getLogger("rcr-bot")
LINK_TIN_RE = re.compile(r"discord(?:app)?\.com/channels/(\d+|@me)/(\d+)/(\d+)")
THU_MUC = "publish-discord"
PHIEN = "rcr-publish"            # tmux session do deploy/cai-phien-publish-ubuntu.sh tao
LENH_PHIEN = "/publish-report hang-cho"


def tach_link_tin(link: str) -> tuple[int, int] | None:
    """Link tin Discord -> (kenh_id, msg_id); sai dang -> None."""
    m = LINK_TIN_RE.search(link or "")
    return (int(m.group(2)), int(m.group(3))) if m else None


def file_html(tin) -> list:
    """Cac file .html dinh kem tin (report luot cham)."""
    return [a for a in getattr(tin, "attachments", []) or [] if (a.filename or "").lower().endswith(".html")]


def them_dong_cho(content: str) -> str:
    """Them dong CHO cuoi tin goc (mot lan) - vong hang cho thay bang link khi co. Tin Discord toi da 2000 ky tu."""
    content = content or ""
    if bot_cho_publish.CHO in content:
        return content
    them = f"\n{bot_cho_publish.CHO}"
    return (content[: 2000 - len(them)] + them).lstrip("\n")


def danh_thuc_phien(chay=subprocess.run) -> str:
    """Go lenh vao phien Claude Code `rcr-publish` trong tmux. -> '' neu da go, khong thi ly do (vd may khong cai)."""
    if not shutil.which("tmux"):
        return "máy bot không có tmux / phiên publish"
    try:
        if chay(["tmux", "has-session", "-t", PHIEN], capture_output=True, timeout=10).returncode:
            # Phien chet: mo lai service (no tu tao tmux session) roi cho Claude Code len.
            if chay(["systemctl", "--user", "restart", PHIEN], capture_output=True, timeout=60).returncode:
                return f"không mở được phiên `{PHIEN}` (chưa chạy deploy/cai-phien-publish-ubuntu.sh?)"
            return "đã mở lại phiên publish, vòng hàng chờ sẽ gọi lại"
        for lenh in ("/clear", LENH_PHIEN):     # /clear: moi lan publish mot context moi, khong phinh dan
            chay(["tmux", "send-keys", "-t", PHIEN, "-l", lenh], capture_output=True, timeout=10)
            chay(["tmux", "send-keys", "-t", PHIEN, "Enter"], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"lỗi gọi phiên publish: {exc}"
    return ""


async def lenh_publish(bot, it: discord.Interaction, link_tin: str) -> None:
    if not bot._duoc_duyet(it.user):
        await it.response.send_message("Chỉ QA được duyệt mới dùng được /publish-report.", ephemeral=True)
        return
    ids = tach_link_tin(link_tin)
    if ids is None:
        await it.response.send_message("Link tin không đúng dạng. Chuột phải tin gốc có file report → "
                                       "**Copy Message Link** rồi dán vào.", ephemeral=True)
        return
    await it.response.defer(ephemeral=True, thinking=True)
    kenh_id, msg_id = ids
    try:
        kenh = bot.get_channel(kenh_id) or await bot.fetch_channel(kenh_id)
        tin = await kenh.fetch_message(msg_id)
    except discord.HTTPException as exc:
        await it.followup.send(f"Không đọc được tin đó: {exc}", ephemeral=True)
        return
    html = file_html(tin)
    if not html:
        await it.followup.send("Tin đó không có file report `.html` đính kèm.", ephemeral=True)
        return
    if tin.author.id != bot.user.id:            # link chi thay duoc vao tin cua bot
        await it.followup.send("Chỉ publish được report đính kèm tin của bot (tin gốc kết quả lượt check / verify).",
                               ephemeral=True)
        return
    d = Path(bot.out) / THU_MUC
    d.mkdir(parents=True, exist_ok=True)
    da = []
    for a in html:
        f = d / f"{msg_id}_{a.filename}"
        await a.save(f)
        bot_cho_publish.them(bot.out, f, kenh_id, msg_id, a.filename, nguoi_id=it.user.id)
        da.append(a.filename)
    try:
        await tin.edit(content=them_dong_cho(tin.content))
    except discord.HTTPException as exc:
        log.warning("khong them dong cho vao tin %s: %s", msg_id, exc)
    loi = await asyncio.to_thread(danh_thuc_phien)
    chu = f"Đã xếp hàng publish {', '.join(f'`{x}`' for x in da)}. Link sẽ thay vào tin gốc khi xong (thường vài phút), bot tag bạn ngay dưới tin gốc."
    if loi:
        chu += f"\n⚠️ {loi}."
    await it.followup.send(chu, ephemeral=True)


def dang_ky(bot) -> None:
    @bot.tree.command(name="publish-report", description="Publish file report HTML của một tin thành link artifact")
    @app_commands.describe(link_tin="Link tin gốc có file report .html (chuột phải tin → Copy Message Link)")
    async def publish_report(it: discord.Interaction, link_tin: str):
        await lenh_publish(bot, it, link_tin)
