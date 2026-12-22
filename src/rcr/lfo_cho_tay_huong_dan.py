"""Cho ban tay huong dan (`lottieHandPoint`) hien o LFO1 truoc khi chot dump.

`lottieHandPoint` la LottieAnimationView mac dinh `gone`, app bat len tre vai giay (AIP919 2.4.0 (25) 21/12/2026:
dump chup luc vua toi LFO1 chua co tay -> FAIL gia "khong co ban tay" du app co cursor). Dump lai toi khi thay tay
hoac het `CHO_TOI_DA` giay; app that su khong co tay thi chi ton them mot luot cho.
"""

from __future__ import annotations

import asyncio
import time

from . import ui_dump

TAY_ID = "lottieHandPoint"
CHO_TOI_DA = 6.0
NHIP = 1.0


def co_tay(xml: str) -> bool:
    return TAY_ID in (xml or "") and any(n.resource_id == TAY_ID and n.visible for n in ui_dump.parse_dump(xml))


async def cho_tay(client, serial: str, activity: str, xml: str) -> str:
    """Dump LFO1 chua co tay -> dump lai moi `NHIP` giay toi `CHO_TOI_DA`. Man khac / da co tay: giu nguyen."""
    if "Language1" not in (activity or "") or co_tay(xml):
        return xml
    han = time.monotonic() + CHO_TOI_DA
    while time.monotonic() < han:
        await asyncio.sleep(NHIP)
        moi = await ui_dump.dump(client, serial)
        if co_tay(moi):
            return moi
    return xml
