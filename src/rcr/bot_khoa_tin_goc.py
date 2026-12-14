"""Mot khoa asyncio cho moi tin goc cua job: cac cho SUA tin goc (ket qua, dung luot, dong tien do chia luot) xin khoa
nay de khong ghi de noi dung cua nhau (moi cho sua ghi de ca content)."""

from __future__ import annotations

import asyncio
import weakref

# Weak: khoa tu bien mat khi khong con ai giu (job cu), khong tich lai vo han.
_KHOA: "weakref.WeakValueDictionary[int, asyncio.Lock]" = weakref.WeakValueDictionary()


def khoa(msg_id: int) -> asyncio.Lock:
    """Khoa cua tin goc `msg_id`; goi trong `async with` (khong khoa long nhau)."""
    k = _KHOA.get(msg_id)
    if k is None:
        k = _KHOA[msg_id] = asyncio.Lock()
    return k
