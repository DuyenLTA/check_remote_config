"""Bao dev check bug xong -> cot "Trạng thái" cua dong plan tuan (dung ma app + version): "Testing" -> "Fixing".

User chot 10/12/2026: "sau khi bao dev check bug thi vao sheet plan doi trang thai testing thanh fixing".
Ap dung cho ca 2 cho bot gui tin "Nho dev check bug": log bug Jira xong va verify con bug FAIL; VA tin QA tu nhan
o kenh project tag dev nho check bug ("@DungNT2-Assistant check bug AIP886-44" - user them 10/12/2026). Tin QA
thuong khong ghi version -> tim dong duy nhat cua ma app trong tab tuan (giong tin "test pass").
Trang thai nao cung doi sang "Fixing" (user chot 15/12/2026: QA hay quen doi sang "Testing" truoc khi test),
TRU "Released" (test pass roi thi giu Released) va o da la "Fixing" (khong ghi thua).
Cach ghi dung chung `plan_tuan_san_build.doi_trang_thai` (code tim o, `claude -p` ghi DUNG 1 o).
Tat rieng bang RC_PLAN_FIXING=0 (tat chung RC_PLAN_TUAN_GHI=0). Loi chi log, khong lam hong luong bao dev.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import re
import subprocess
from pathlib import Path

from . import plan_tuan_ghi, plan_tuan_san_build
from . import bot_tin_goc as tin_goc
from .cau_hinh_bot import env

log = logging.getLogger("rcr-bot")
ENV_TAT = "RC_PLAN_FIXING"
TRUOC = None   # moi trang thai deu doi, tru BO_QUA va "Fixing" san
BO_QUA = ("Released",)
GIA_TRI = "Fixing"
CHECK_BUG_RE = re.compile(r"\b(?:check|xem|fix|sửa|sua)\s+(?:giúp\s+|giup\s+|hộ\s+|ho\s+)?bugs?\b", re.I)
TAG_RE = re.compile(r"<@!?\d+>")


def la_tin_check_bug(chu: str, ma: str) -> bool:
    """Tin QA tag dev + nho check bug: co tag nguoi VA ("check bug" hoac key Jira cua app, vd AIP886-44)."""
    if not TAG_RE.search(chu or ""):
        return False
    key = bool(ma) and re.search(rf"\b{re.escape(ma)}-\d+\b", chu, re.I)
    return bool(CHECK_BUG_RE.search(chu) or key)


async def nhan_tin_qa(bot, m, ma_kenh: str, chu: str, out_dir: Path) -> bool:
    """Tin QA o kenh project nho dev check bug -> plan "Testing" thanh "Fixing", ghi duoc thi tha reaction 📋.
    True khi la tin check bug (da xu ly)."""
    if not ma_kenh or not la_tin_check_bug(chu, ma_kenh):
        return False
    if not bot.q.bao_lan_dau(f"fixing|{m.id}"):     # quet lai tin lo sau restart: da xu ly roi
        return True
    if await danh_dau({"ma": ma_kenh, "version": chu}, None, out_dir):
        try:
            await m.add_reaction("📋")
        except Exception as exc:  # noqa: BLE001 - chi thieu dau bao
            log.warning("khong tha duoc reaction plan Fixing: %s", exc)
    return True


def bat() -> bool:
    return plan_tuan_ghi.bat() and env(ENV_TAT) != "0"


def ghi_fixing(ma: str, version: str, ngay: dt.date, out_dir: Path, chay=subprocess.run) -> dict | None:
    """Dong plan chua la "Fixing"/"Released" -> ghi "Fixing". Tra {tab, dong, truoc}; da Fixing/Released -> None;
    loi -> RcError."""
    return plan_tuan_san_build.doi_trang_thai(ma, version, ngay, out_dir, TRUOC, GIA_TRI, chay, BO_QUA)


def cau_bao(ma: str, version: str, kq: dict) -> str:
    return plan_tuan_san_build.cau_bao(ma, version, kq, GIA_TRI)


async def danh_dau(c: dict, tin_qa, out_dir: Path) -> str | None:
    """Goi ngay sau khi gui tin "Nho dev check bug". Ghi duoc -> them 1 dong vao tin goc `tin_qa`, tra cau bao."""
    if not bat() or not c.get("ma"):
        return None
    # Version tren tin build / job kem so build ("2.9.0 (22)") -> chi lay "2.9.0" de khop cot App version
    ma = c["ma"]
    # Khong co version (tin QA chi ghi key bug) -> "" : tim dong duy nhat cua ma app trong tab tuan
    ver = plan_tuan_ghi.version_trong(str(c.get("version") or ""))
    try:
        kq = await asyncio.to_thread(ghi_fixing, ma, ver, dt.date.today(), out_dir)
    except Exception as exc:      # noqa: BLE001 - ghi plan hong khong duoc lam hong luong bao dev
        log.warning("plan tuan fixing %s %s: %s", ma, ver, exc)
        return None
    if kq is None:
        log.info("plan tuan %s %s: trang thai khong phai Testing, giu nguyen", ma, ver)
        return None
    cau = cau_bao(ma, ver, kq)
    log.info("plan tuan %s %s -> Fixing (%s dong %s)", ma, ver, kq["tab"], kq["dong"])
    if tin_qa is not None:
        try:
            await tin_qa.edit(content=tin_goc.noi(tin_qa.content, cau))
        except Exception as exc:  # noqa: BLE001 - chi thieu dong bao
            log.warning("khong sua duoc tin goc de bao plan Fixing: %s", exc)
    return cau
