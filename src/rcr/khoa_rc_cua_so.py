"""Cua so RC dang async cho case_run: giu khoa RC tu luc publish toi khi app lay xong RC (xem khoa_rc)."""

from __future__ import annotations

import asyncio
import functools
import logging
from contextlib import asynccontextmanager

from . import khoa_rc as kr

log = logging.getLogger(__name__)


@asynccontextmanager
async def cua_so(baseline):
    """Giu khoa RC trong khoi `async with`; ra khoi khoi ngoai cung thi tra key. Tai nhap duoc."""
    project = baseline.firebase["project"]
    await asyncio.to_thread(kr._vao, project)
    try:
        yield
    finally:
        await asyncio.to_thread(kr._ra, project)


# Don vi can giu RC ca case / ca chuoi: cung co che, chi khac cho vao khoi ngoai cung nen cua so case ben trong
# dong khong tra key, khoa duoc giu den het don vi.
giu_don_vi = cua_so


async def nha_cuoi_don_vi(baseline, giu=None) -> str:
    """Truoc khi danh dau xong don vi: thoat cua so giu ca don vi (`giu`, AsyncExitStack hoac context manager da vao),
    roi tra key cua minh + dong moi cua so con mo + nha khoa. Cua so tu mo (publish ngoai case, vd gan lai ID inter
    splash) khong ai dong se giu khoa toi het gio va may kia cho nhau. Khong raise: tra key hong thi key o lai so
    cho nguoi sau don; tra ve thong bao loi ("" = sach)."""
    if not getattr(baseline, "firebase", None):
        return ""
    loi = ""
    try:
        if giu is not None:
            await (giu.aclose() if hasattr(giu, "aclose") else giu.__aexit__(None, None, None))
    except Exception as exc:  # noqa: BLE001 - van phai don tiep va nha khoa
        loi = f"thoát cửa sổ RC lỗi: {exc}"
    return (loi + " " + await asyncio.to_thread(kr.nha_het, baseline.firebase["project"])).strip()


async def mo_cua_so(baseline) -> None:
    """Cua so cua case: mo truoc khi publish RC, dong sau khi app lay xong RC (hoac khi case loi)."""
    if not kr._st.so_case:
        await asyncio.to_thread(kr._vao, baseline.firebase["project"])
        kr._st.so_case = True


async def dong_cua_so(baseline) -> None:
    if kr._st.so_case:
        kr._st.so_case = False
        await asyncio.to_thread(kr._ra, baseline.firebase["project"])


def dong_khi_loi(ham):
    """Case nem loi giua cua so thi tra key + nha khoa, khong de may khac cho toi het gio."""
    @functools.wraps(ham)
    async def boc(*a, **kw):
        try:
            return await ham(*a, **kw)
        except BaseException:
            baseline = kw.get("baseline") or (a[1] if len(a) > 1 else None)
            if kr.dang_chia() and getattr(baseline, "firebase", None):
                try:
                    await dong_cua_so(baseline)
                except Exception as exc:  # noqa: BLE001 - loi goc quan trong hon loi don dep
                    log.warning("khong dong duoc cua so RC: %s", exc)
            raise
    return boc
