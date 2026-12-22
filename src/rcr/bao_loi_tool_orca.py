"""Bao LOI DO TOOL (exception cua chinh bot / tool, khong phai ket qua test cua app) sang webhook Orca.

Chi goi khi mot luot hong vi exception khong lien quan app va ha tang:
- KHONG gui: case FAIL / BLOCKED (di qua `kq`, khong phai exception), `BiDung` (QA bam Dung), loi mang / DNS /
  timeout, mat may (adb offline), loi API Discord - tieu chi bao thu: chi gui khi chuoi exception khong co loai
  ha tang nao (`_LOAI_HA_TANG`).
- URL tu `ORCA_WEBHOOK_LOI_TOOL` (env / bot.env). Trong -> bo qua im lang. Khong bao gio in URL / khoa ra log.
- Khong bao gio nem exception, timeout ngan; moi (luot, loai loi) chi gui mot lan.
- Bot phu (`RCR_VAI_TRO=phu`) khong gui, tru khi `ORCA_WEBHOOK_LOI_TOOL_CHO_PHU=1`.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import traceback
import urllib.request
from pathlib import Path

from .cau_hinh_bot import env

log = logging.getLogger("rcr-bot")

BIEN_URL = "ORCA_WEBHOOK_LOI_TOOL"
BIEN_CHO_PHU = "ORCA_WEBHOOK_LOI_TOOL_CHO_PHU"
HAN_GUI = 5                     # giay
MAX_LOI = 4000
_DA_GUI: set[tuple[str, str]] = set()
_MAX_DA_GUI = 1000

# Ten lop (theo MRO) coi la loi ha tang / nguoi dung, khong phai bug tool.
_LOAI_HA_TANG = frozenset({
    "ConnectionError", "TimeoutError", "gaierror", "herror", "timeout", "URLError", "ClientError",
    "AdbError", "BiDung", "HTTPException", "ConnectionClosed", "GatewayNotFound", "CancelledError",
})
# errno cua OSError mang: network unreachable / host unreachable / timed out / refused / reset...
_ERRNO_MANG = frozenset({101, 110, 111, 104, 113, 10051, 10053, 10054, 10060, 10061, 10065})
_BI_MAT_ENV = ("DISCORD_BOT_TOKEN", "DISCORD_WEBHOOK_URL", "JIRA_PERSONAL_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN",
               "CONFLUENCE_TOKEN", BIEN_URL)
_RE_TOKEN_DISCORD = re.compile(r"[\w-]{20,}\.[\w-]{5,8}\.[\w-]{20,}")
_RE_BEARER = re.compile(r"(?i)(bearer|token|authorization)(\s*[:=]\s*|\s+)[\w.~+/=-]{12,}")
_RE_WEBHOOK = re.compile(r"https?://\S*(?:webhook|hook)\S*", re.I)


def la_loi_ha_tang(exc: BaseException | None) -> bool:
    """Exception (hoac nguyen nhan goc / ngu canh) la loi mang / mat may / Discord / QA dung -> khong phai bug tool."""
    thay: set[int] = set()
    while exc is not None and id(exc) not in thay:
        thay.add(id(exc))
        if any(c.__name__ in _LOAI_HA_TANG for c in type(exc).__mro__):
            return True
        if isinstance(exc, OSError) and exc.errno in _ERRNO_MANG:
            return True
        exc = exc.__cause__ or exc.__context__
    return False


def che_bi_mat(text: str) -> str:
    """Xoa token / khoa / URL webhook truoc khi gui di."""
    for ten in _BI_MAT_ENV:
        gt = os.environ.get(ten, "") or env(ten)
        if len(gt) >= 6:
            text = text.replace(gt, "***")
    text = _RE_WEBHOOK.sub("***", text)
    text = _RE_TOKEN_DISCORD.sub("***", text)
    return _RE_BEARER.sub(lambda m: f"{m.group(1)}{m.group(2)}***", text)


def commit_hien_tai() -> str | None:
    """Git commit cua tool dang chay (thu muc repo), None neu khong doc duoc."""
    try:
        ra = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=Path(__file__).resolve().parent,
                            capture_output=True, text=True, timeout=3)
        return ra.stdout.strip() or None if ra.returncode == 0 else None
    except Exception:            # noqa: BLE001 - khong co git cung khong sao
        return None


def _post(url: str, data: bytes, han: float) -> None:
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=han):      # noqa: S310 - URL do chu bot cau hinh
        pass


def _tom_tat(exc: BaseException) -> str:
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    return che_bi_mat(tb)[-MAX_LOI:]


def bao(bot, job: dict, exc: BaseException, ten: str = "", serial: str = "", case: str | None = None) -> bool:
    """Gui bao loi tool cho luot `job`. True khi da gui. Chay dong bo (goi qua `asyncio.to_thread`); khong nem."""
    try:
        url = env(BIEN_URL)
        if not url:
            log.debug("khong co %s -> bo qua bao loi tool", BIEN_URL)
            return False
        if getattr(bot, "la_phu", False) and env(BIEN_CHO_PHU) != "1":
            return False
        if la_loi_ha_tang(exc):
            return False
        luot = job.get("msg_id")
        khoa = (str(luot), type(exc).__name__)
        if khoa in _DA_GUI:
            return False
        if len(_DA_GUI) >= _MAX_DA_GUI:
            _DA_GUI.clear()
        _DA_GUI.add(khoa)
        payload = {"kind": "tool_error", "luot": luot, "package": job.get("package"), "case": case,
                   "loi": _tom_tat(exc), "commit": commit_hien_tai(), "may": ten or serial or None}
        _post(url, json.dumps(payload, ensure_ascii=False).encode("utf-8"), HAN_GUI)
        return True
    except Exception as loi:     # noqa: BLE001 - bao loi hong khong duoc lam hong luot / bot
        log.warning("khong gui duoc bao loi tool: %s", che_bi_mat(f"{type(loi).__name__}: {loi}"))
        return False
