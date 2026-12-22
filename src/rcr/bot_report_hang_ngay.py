"""22:00 (gio Viet Nam) thu 2 den thu 6: bot chinh viet report cuoi ngay vao bang "Công việc hàng ngày" cua plan tuan.

Chay mot lan moi ngay: `lan_cuoi` ghi sau khi xong (restart bot khong chay lai). Bot tat luc 22:00 thi chay bu den het
ngay (23:59). Loi (sheet / Claude / Jira) thu lai moi CHU_KY; qua SO_LAN_LOI_TOI_DA lan thi bao 1 tin loi roi thoi,
ngay hom do khong chay lai. Tin bao gui o kenh qa-auto (khong ping ai) va nhan rieng chu bot. May phu khong chay.
Tat bang RCR_REPORT_HANG_NGAY=0 (hoac RC_PLAN_TUAN_GHI=0 / chua cau hinh plan tuan).
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import logging
from pathlib import Path

import discord

from . import plan_tuan_ghi, report_hang_ngay as report
from .cau_hinh_bot import env
from .report_hang_ngay_bug import MUI_GIO_VN

log = logging.getLogger("rcr-bot")
GIO_CHAY = 22
CHU_KY = 300
SO_LAN_LOI_TOI_DA = 3
TEN_STATE_NGAY = "bot-report-hang-ngay-lan-cuoi.json"
THU_SAU = 4          # weekday(): thu 2 = 0 ... thu 6 = 4


def bat() -> bool:
    return plan_tuan_ghi.bat() and (env("RCR_REPORT_HANG_NGAY") or "1").strip().lower() not in ("0", "false", "off", "no")


def _vn(bay_gio: dt.datetime) -> dt.datetime:
    """Gio khong co mui gio duoc hieu la gio Viet Nam; co mui gio thi doi sang VN (may Ubuntu hay de UTC)."""
    return bay_gio.replace(tzinfo=MUI_GIO_VN) if bay_gio.tzinfo is None else bay_gio.astimezone(MUI_GIO_VN)


def toi_luot(bay_gio: dt.datetime, lan_cuoi: str) -> bool:
    """Thu 2-6, tu 22:00 den het ngay (gio VN), va hom nay chua chay."""
    g = _vn(bay_gio)
    return g.weekday() <= THU_SAU and g.hour >= GIO_CHAY and lan_cuoi != g.date().isoformat()


def _doc_lan_cuoi(out: Path) -> str:
    try:
        return str(json.loads((out / TEN_STATE_NGAY).read_text(encoding="utf-8")).get("lan_cuoi", ""))
    except (OSError, ValueError, AttributeError):
        return ""


def _ghi_lan_cuoi(out: Path, ngay: dt.date) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / TEN_STATE_NGAY).write_text(json.dumps({"lan_cuoi": ngay.isoformat()}), encoding="utf-8")


async def _dm_chu_bot(bot, noi_dung: str) -> None:
    """Nhan rieng cho chu bot (DISCORD_DUYET_USER_IDS). DM hong (chan DM...) chi ghi log, khong lam hong luot."""
    for uid in getattr(bot, "duyet", set()):
        try:
            await (await bot.fetch_user(uid)).send(noi_dung[:2000], allowed_mentions=discord.AllowedMentions.none())
        except Exception as exc:          # noqa: BLE001
            log.warning("khong nhan rieng duoc chu bot %s: %s", uid, exc)


async def _gui(bot, noi_dung: str) -> None:
    await _dm_chu_bot(bot, noi_dung)
    await (await bot._kenh_qa()).send(noi_dung[:2000], allowed_mentions=discord.AllowedMentions.none())


async def chay_hom_nay(bot, bay_gio: dt.datetime) -> None:
    """Ghi report + gui 1 tin liet ke o da ghi / app bo qua. Loi thi nem ra (vong lap dem so lan thu lai)."""
    ngay = _vn(bay_gio).date()
    kh = await asyncio.to_thread(report.chay, bot.out, ngay, tin=dict(bot.q.tin))
    await _gui(bot, report.tom_tat(kh))          # luon bao chu bot, ke ca khi khong co o nao can ghi
    log.info("report cuoi ngay %s: ghi %d o, bo qua %d app", ngay, len(kh["da_ghi"]), len(kh["bo_qua"]))
    _ghi_lan_cuoi(Path(bot.out), ngay)


async def vong_lap(bot) -> None:
    if getattr(bot, "vai_tro", "chinh") == "phu":
        return
    await bot.wait_until_ready()
    loi: dict[str, int] = {}
    while not bot.is_closed():
        bay_gio = dt.datetime.now(MUI_GIO_VN)
        ngay = bay_gio.date()
        if bat() and toi_luot(bay_gio, _doc_lan_cuoi(Path(bot.out))):
            try:
                await chay_hom_nay(bot, bay_gio)
            except Exception as exc:          # noqa: BLE001 - sheet / Claude / Jira / Discord loi khong giet vong lap
                loi[ngay.isoformat()] = so = loi.get(ngay.isoformat(), 0) + 1
                log.warning("report cuoi ngay loi (lan %d): %s", so, exc)
                if so >= SO_LAN_LOI_TOI_DA:
                    try:
                        await _gui(bot, f"⛔ Report cuối ngày {ngay:%d/%m} không ghi được sau {so} lần thử: {exc}")
                    except Exception:         # noqa: BLE001
                        pass
                    _ghi_lan_cuoi(Path(bot.out), ngay)
        await asyncio.sleep(CHU_KY)
