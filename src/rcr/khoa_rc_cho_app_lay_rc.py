"""Cho toi khi app lay xong RC thi moi tra key khoi server (nha cua so RC cho may khac).

Ban release khong doc duoc sandbox: dau hieu la dong log cua SDK FirstOpen sau khi ap RC; app khong co dong do thi
dung cach du phong (cho toi thieu + request ad dau tien, tran 45s).
"""

from __future__ import annotations

import asyncio
import logging
import re
import time

log = logging.getLogger(__name__)

SAN_S = 8.0     # app mo xong chua chac da fetch RC xong -> luon cho toi thieu chung nay


async def da_request_ad(client, baseline) -> bool:
    """Log ads da duoc xoa truoc khi mo app, nen request ad nao cung la cua lan mo nay."""
    from . import ad_log, sdk_probe
    pid = await sdk_probe.pid_of(client, baseline.serial, baseline.package)
    if not pid:
        return False
    parsed = ad_log.parse(await ad_log.read(client, baseline.serial, pid))
    return any("request" in e["event"].lower() for e in parsed["events"])


# SDK FirstOpen in dong nay ngay sau khi ap RC vao app - ca khi fetch loi (dung ban cache / default). Do 14/12/2026
# tren log da luu: 2632 dong "Handle remote config" / 2703 lan "Fetch firebase started"; Pixel 4 ADA895 ra o +1.9-2.3s
# sau khi mo app (cach du phong cu phai cho >= 8s).
DA_AP_RC_RE = re.compile(r"FirstOpenSDK\s*:\s*(Handle remote config|Fetch firebase successfully)")


def da_ap_rc(log_text: str) -> bool:
    return bool(DA_AP_RC_RE.search(log_text or ""))


async def tin_hieu_log(client, baseline) -> bool | None:
    """True = log SDK bao app da ap RC; None = chua thay (app khong dung SDK FirstOpen / chua toi) -> cach du phong.
    Log da duoc xoa truoc khi mo app nen dong nao cua pid nay cung la cua lan mo nay."""
    from . import ad_log, log_moc, sdk_probe
    pid = await sdk_probe.pid_of(client, baseline.serial, baseline.package)
    if not pid:
        return None
    out, _, _ = await client._run("-s", baseline.serial, "logcat", "-d", *log_moc.them(), "--pid", pid,
                                  "-s", "FirstOpenSDK:V", timeout=ad_log.LOGCAT_TIMEOUT)
    return True if da_ap_rc(out) else None


async def cho_app_lay_rc(client, baseline, tu: float | None = None) -> str:
    """Tin hieu log neu co; khong thi du phong = qua SAN_S giay ke tu luc mo app VA da thay request ad dau tien;
    tran WAIT_FRC. `tu` = time.monotonic() luc app mo (mac dinh: luc goi). Tra ly do thoat de ghi log."""
    from . import device_reset
    bat_dau = tu if tu is not None else time.monotonic()
    while True:
        troi = time.monotonic() - bat_dau
        if troi >= device_reset.WAIT_FRC:
            return "tran"
        # Hai nhanh thu rieng: doc log SDK hong khong duoc chan luon cach du phong.
        try:
            if await tin_hieu_log(client, baseline):
                return "log"
        except Exception as exc:  # noqa: BLE001 - doc log hong thi van con cach du phong
            log.debug("cho app lay RC (log SDK): %s", exc)
        try:
            if troi >= SAN_S and await da_request_ad(client, baseline):
                return "request_ad"
        except Exception as exc:  # noqa: BLE001 - doc log hong thi cho toi tran, khong lam hong case
            log.debug("cho app lay RC: %s", exc)
        await asyncio.sleep(device_reset.POLL_INTERVAL)
