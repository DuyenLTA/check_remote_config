"""Cho toi khi app lay xong RC thi moi tra key khoi server (nha cua so RC cho may khac).

Ban release khong cho doc sandbox nen khong co dau hieu chac chan tren may; dung cach du phong.
"""

from __future__ import annotations

import asyncio
import logging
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


async def tin_hieu_log(client, baseline) -> bool | None:
    """Cho gan tin hieu "app lay xong RC" tu log SDK: True = xong, None = chua biet (dung cach du phong).
    Chua do duoc dong log dang tin tren may that nen tra None."""
    return None


async def cho_app_lay_rc(client, baseline, tu: float | None = None) -> str:
    """Tin hieu log neu co; khong thi du phong = qua SAN_S giay ke tu luc mo app VA da thay request ad dau tien;
    tran WAIT_FRC. `tu` = time.monotonic() luc app mo (mac dinh: luc goi). Tra ly do thoat de ghi log."""
    from . import device_reset
    bat_dau = tu if tu is not None else time.monotonic()
    while True:
        troi = time.monotonic() - bat_dau
        if troi >= device_reset.WAIT_FRC:
            return "tran"
        try:
            if await tin_hieu_log(client, baseline):
                return "log"
            if troi >= SAN_S and await da_request_ad(client, baseline):
                return "request_ad"
        except Exception as exc:  # noqa: BLE001 - doc log hong thi cho toi tran, khong lam hong case
            log.debug("cho app lay RC: %s", exc)
        await asyncio.sleep(device_reset.POLL_INTERVAL)
