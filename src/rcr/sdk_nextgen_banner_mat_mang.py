"""Do banner Home khi mat mang cho checklist SDK Next-Gen (HT-01 "banner loi thi an di").

Ban cu tat mang tu splash nen khong bao gio toi Home co banner -> khong do duoc (AIP919 2.4.0, 22/12/2026).
App that (log BannerAdHelper): tat mang +5s adBannerState(Fail), +15s o AD bien mat; RC banner_fail_time=3,
spec dev: o an sau ~30s. Khoang 4s sau mat mang app con bat bottom sheet "No Connection" che day man hinh
-> phai BACK dong truoc khi dump, neu khong thay ad con la do sheet che.

Luot: di toi Home CO mang -> cho banner Home load (co o AD) -> tat wifi + data -> dump/chup o +5s, +10s (chi la
bang chung) va moc cuoi >= 40s (qua banner_fail_time x 10s reload) -> bat lai mang (ke ca khi loi).
Chi cham Sai khi o AD CON o moc cuoi.
"""

from __future__ import annotations

import asyncio
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Awaitable, Callable

from . import net_ctl

MOC_S = (5, 10, 40)         # giay ke tu luc tat mang; moc cuoi la moc cham diem
CHO_BANNER_LOAD_S = 30.0    # cho banner Home load (co o AD) truoc khi tat mang
NHIP_S = 1.0
DUMP_REMOTE = "/sdcard/rcr_banner_off.xml"

_NODE = re.compile(r"<node [^>]*>")
_BOUNDS = re.compile(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"')
_CLASS = re.compile(r'class="([^"]*)"')


def _hop(node: str) -> tuple[int, int, int, int] | None:
    m = _BOUNDS.search(node)
    return tuple(map(int, m.groups())) if m else None  # type: ignore[return-value]


_ID_BANNER = re.compile(r"(^|[_/:])(banner|ad_?view)([_]|$)", re.I)   # iv_banner, banner_container, adView; khong khop header_view
_CLASS_ADVIEW = re.compile(r"AdView$|BannerView$|AdManagerAdView$")
_NHAN_AD = re.compile(r"^(test\s+)?ad$|^quảng cáo$", re.I)
_KY_TU_LOI = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
DUMP_THU_LAI = 3    # dump hong: thu lai toi da 3 lan, cach 1s
MIN_CAO_PX = 50     # khung id banner cao < 50px la khung rong, khong phai o AD


def _hop_node(n) -> tuple[int, int, int, int] | None:
    return _hop(f'<node bounds="{n.get("bounds", "")}">')


def _la_ad_trong_cay(goc) -> bool:
    """Cay con (ke ca chinh node) co AdView/WebView hoac nhan quang cao: bang chung that cua o AD."""
    for n in goc.iter("node"):
        if n.get("class", "") == "android.webkit.WebView" or _CLASS_ADVIEW.search(n.get("class", ""))                 or _NHAN_AD.match((n.get("text") or "").strip()):
            return True
    return False


def co_o_ad(xml: str) -> bool:
    """Co o banner tren man hinh (parse cay that). Theo thu tu:
      1. class AdView (com.google.android.gms.ads.AdView...) cao >= 50px;
      2. node id banner/adview (ranh gioi kieu, khong tinh "close") cao >= 50px VA cay con co AdView/WebView
         hoac nhan "Ad"/"Test Ad"/"Quang cao": banner quang ba / Premium cua app khong co cac dau hieu nay;
      3. phuong an phu: WebView (AdMob banner la WebView) rong >= 80% man hinh, cao <= 25% man hinh."""
    try:
        goc = ET.fromstring(_KY_TU_LOI.sub("", xml))
    except ET.ParseError:
        return False
    nodes = [(n, _hop_node(n)) for n in goc.iter("node")]
    hops = [h for _, h in nodes if h]
    if not hops:
        return False
    rong, cao = max(h[2] for h in hops), max(h[3] for h in hops)
    for n, h in nodes:
        if not h:
            continue
        w, ht = h[2] - h[0], h[3] - h[1]
        lop, rid = n.get("class", ""), n.get("resource-id", "")
        if w <= 0 or ht < MIN_CAO_PX:
            continue
        if _CLASS_ADVIEW.search(lop):
            return True
        if _ID_BANNER.search(rid.split("/")[-1]) and "close" not in rid.lower() and _la_ad_trong_cay(n):
            return True
    for n, h in nodes:
        if h and n.get("class", "") == "android.webkit.WebView":
            w, ht = h[2] - h[0], h[3] - h[1]
            if w >= 0.8 * rong and 0 < ht <= 0.25 * cao:
                return True
    return False


def cham_ht01(r: dict, bc: dict) -> dict:
    """Doi dong HT-01 theo `banner_off_*` cua bang-chung.json (luot banner mat mang tu Home).
    Chi dung bang chung luot nay: anh/log offline KT-01 (tat mang tu splash) khong lien quan toi banner Home.
    Khong co thong tin luot nay (luot cu) hoac khong do duoc -> giu dong cu (them ly do neu dang Do tay)."""
    from .sdk_nextgen_ket import DO_TAY, KHOP, SAI, kq
    ket, loi = bc.get("banner_off_ket"), bc.get("banner_off_loi")
    cuoi = str(MOC_S[-1])
    gio = ((bc.get("banner_off_moc") or {}).get(cuoi) or {}).get("gio_do_s")
    bang_chung = [f"dump-banner-off-{cuoi}s.xml", f"shot-banner-off-{cuoi}s.png",
                  "mốc sớm (+5s, +10s) chỉ là bằng chứng: dump/shot-banner-off-5s, -10s"]
    moc = f"mốc {cuoi}s sau khi tắt mạng" + (f" (đo lúc +{gio}s)" if gio else "")
    if ket == "FAIL":
        return kq(r["ma"], r["ten"], SAI, f"Home mất mạng: ô AD banner VẪN CÒN ở {moc} (banner lỗi phải ẩn đi) — banner_off", bang_chung)
    if ket == "PASS":
        return kq(r["ma"], r["ten"], KHOP, f"Home mất mạng: ô AD banner đã ẩn ở {moc} — banner_off", bang_chung)
    if loi and r["ket"] == DO_TAY:
        return {**r, "ly_do": f"{r['ly_do']} — lượt banner mất mạng không đo được: {loi}"}
    return r


def co_bottom_sheet(xml: str) -> bool:
    return 'text="No Connection"' in xml


async def _dump(client, serial: str) -> str:
    await client.shell(serial, "uiautomator", "dump", DUMP_REMOTE)
    out, _, _ = await client.shell(serial, "cat", DUMP_REMOTE)
    return out


def dump_hop_le(xml: str) -> bool:
    """Dump doc duoc va co it nhat mot node. Rong / cut ngang / "could not get idle state" la dump hong,
    KHONG phai "khong co o AD" (co_o_ad tra False ca hai truong hop)."""
    try:
        return ET.fromstring(_KY_TU_LOI.sub("", xml)).find(".//node") is not None
    except ET.ParseError:
        return False


async def _dump_tin_cay(client, serial: str, cho) -> str:
    """Dump, hong thi thu lai toi da DUMP_THU_LAI lan cach 1s. Van hong -> "" (khong ket luan)."""
    for lan in range(DUMP_THU_LAI + 1):
        xml = await _dump(client, serial)
        if dump_hop_le(xml):
            return xml
        if lan < DUMP_THU_LAI:
            await cho(NHIP_S)
    return ""


async def _chup(client, serial: str, out: Path, ten: str, xml: str) -> None:
    """Luu dump + anh lam bang chung (anh hong khong chan luot do)."""
    (out / f"dump-banner-off-{ten}.xml").write_text(xml, "utf-8")
    try:
        await client.shell(serial, "screencap", "-p", "/sdcard/rcr_banner_off.png")
        await client._run("-s", serial, "pull", "/sdcard/rcr_banner_off.png", str(out / f"shot-banner-off-{ten}.png"))
    except Exception:  # noqa: BLE001 - chi la bang chung phu
        pass


async def _dump_dong_sheet(client, serial: str, cho) -> tuple[str, bool]:
    """Dump; gap bottom sheet "No Connection" thi BACK dong roi dump lai. -> (xml, da_dong_sheet)."""
    xml = await _dump_tin_cay(client, serial, cho)
    if not co_bottom_sheet(xml):
        return xml, False
    await client.shell(serial, "input", "keyevent", "BACK")
    await cho(0.5)   # cho animation dong sheet
    return await _dump_tin_cay(client, serial, cho), True


async def chay(client, serial: str, package: str, out: Path, log_fn,
               ve_home: Callable[[], Awaitable[bool]], *,
               cho: Callable[[float], Awaitable] = asyncio.sleep, gio: Callable[[], float] = time.monotonic) -> dict:
    """-> dict `banner_off_*` de ghi vao bang-chung.json. `ve_home` lai app toi Home khi con mang."""
    ra: dict = {"banner_off_ket": None}
    if not await ve_home():
        ra["banner_off_loi"] = "không tới được Home khi còn mạng — không đo được banner mất mạng"
        return ra
    het = gio() + CHO_BANNER_LOAD_S
    xml = await _dump(client, serial)
    while not co_o_ad(xml) and gio() < het:
        await cho(NHIP_S)
        xml = await _dump(client, serial)
    if not co_o_ad(xml):
        ra["banner_off_loi"] = f"Home không có ô banner sau {CHO_BANNER_LOAD_S:.0f}s khi còn mạng — không có gì để đo"
        return ra
    await _chup(client, serial, out, "truoc", xml)
    moc: dict = {}
    t0 = gio()
    try:
        log_fn("  banner Home đã load, tắt mạng đo ô AD")
        ra["banner_off_mang_that_tat"] = not (await net_ctl.tat(client, serial))["thong"]
        for s in MOC_S:
            while gio() < t0 + s:
                await cho(min(NHIP_S, t0 + s - gio()))
            xml, dong = await _dump_dong_sheet(client, serial, cho)
            hong = not xml          # dump hong sau khi thu lai: ghi lai, khong coi la "het o AD"
            moc[str(s)] = {"co_ad": None if hong else co_o_ad(xml), "dong_sheet": dong, "gio_do_s": round(gio() - t0, 1)}
            if hong:
                moc[str(s)]["dump_hong"] = True
            await _chup(client, serial, out, f"{s}s", xml)
            tt = "dump hỏng" if hong else f"ô AD {'còn' if moc[str(s)]['co_ad'] else 'mất'}"
            log_fn(f"  +{s}s: {tt}" + (" (đã đóng sheet No Connection)" if dong else ""))
    finally:
        ra["banner_off_moc"] = moc or None
        ra["banner_off_bat_lai"] = await net_ctl.bat(client, serial)
    cuoi = moc[str(MOC_S[-1])]["co_ad"]
    if cuoi is None:
        ra["banner_off_loi"] = f"dump mốc {MOC_S[-1]}s hỏng (đã thử lại {DUMP_THU_LAI} lần) — không biết ô AD còn hay mất"
        return ra
    ra["banner_off_ket"] = "FAIL" if cuoi else "PASS"
    return ra
