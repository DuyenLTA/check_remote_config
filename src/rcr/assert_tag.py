"""Cham dong "Nhan = gia tri" bang log cua tag da doc o buoc "Xem logcat tag ..." (tag_logcat).

Tim theo NHAN, khong theo gia tri ky vong (29/10/2026 AIP805: chi tim "1.2.9" khong thay roi ghi NOT_VERIFIABLE,
that ra build in "Version Lib Ads: 1.2.10" - phai ra FAIL kem gia tri that).
"""

from __future__ import annotations

import re
from contextvars import ContextVar

from .verdict_levels import FAIL, NEEDS_HUMAN, PASS, out

DONG_RE = re.compile(r"^\s*(?P<nhan>[^=:]{2,50}?)\s*[=:]\s*(?P<gt>.+?)\s*\.?\s*$")
# "SDK = visionlab:tutorial 3.6.1" -> so voi "Using version 3.6.1" cua tag FirstOpenSDK.
SDK_RE = re.compile(r"tutorial\s*v?(\d+(?:\.\d+)+(?:-\w+)?)", re.I)
USING_RE = re.compile(r"Using version\s+(\S+)", re.I)
# "SDK = 3.5.4-alpha02" (TC 3.5.4 R01-01): nhan tran "SDK" + so phien ban = ban SDK FO, KHONG phai dong
# "Target SDK: 36" (API Android) cua FOR_TESTER_CONFIG - so theo nhan thi khop nham dong do (AIP999 04/11/2026).
BAN_RE = re.compile(r"^v?(\d+(?:\.\d+)+(?:-\w+)?)$", re.I)
TAG_SDK = "VslTemplate4FirstOpenSDK"

# Case cua tab SDK moi chep nguyen tu tab cu (tab 3.7.2 co `SDK361-RG01-01` ghi "SDK 3.6.1 / Version Lib Ads 1.2.10"):
# dong version cham theo so SDK cua TAB dang chay, khong theo so cu trong TC - build 3.7.2 in "Using version
# 3.7.2-alpha01" + "Version Lib Ads: 2.0.1-alpha01" la PASS, khong phai bug (user chot 19/11/2026, AIP938).
# run_batch dat gia tri cho tung case (ban_chep(key)); "" = case dung tab cua no.
BAN_TAB: ContextVar[str] = ContextVar("rcr_ban_tab_chep", default="")
MA_SDK_RE = re.compile(r"SDK(\d)(\d)(\d)", re.I)
TAB_BAN_RE = re.compile(r"\d+\.\d+\.\d+")


def ban_chep(case_key: str) -> str:
    """'3.7.2#SDK361-RG01-01' -> '3.7.2' (ma case thuoc ban 3.6.1, tab la 3.7.2: dong chep tu tab cu); khac -> ''."""
    tab, _, ma = (case_key or "").partition("#")
    t, m = TAB_BAN_RE.search(tab), MA_SDK_RE.match(ma.strip())
    if not t or not m:
        return ""
    return t.group(0) if ".".join(m.groups()) != t.group(0) else ""


# "3.6.2 hay 3.6.2-alpha x đều được" (TC 3.6.2 R01-01, AIP862 11/11/2026): moi ban ke ra deu dung; "-alpha x" /
# "-alpha*" = alpha so may cung duoc. Truoc day chi so ban dau tien -> build 3.6.2-alpha01 ra FAIL gia.
BAN_KE_RE = re.compile(r"(\d+(?:\.\d+)+)(?:-(alpha|beta|rc)(\d+|\s*x\b|\*)?)?", re.I)


def khop_ban(thay: str, mong: str, dau: str) -> bool:
    """`thay` (Using version) co nam trong cac ban `mong` ke ra khong; khong ke them ban nao thi so voi `dau`."""
    if thay == dau:
        return True
    for m in BAN_KE_RE.finditer(mong):
        goc, loai, so = m.group(1), m.group(2), (m.group(3) or "").strip()
        if not loai:
            if thay == goc:
                return True
        elif so in ("x", "*"):
            if re.fullmatch(re.escape(goc) + "-" + loai + r"\d*", thay, re.I):
                return True
        elif thay.casefold() == f"{goc}-{loai}{so}".casefold():
            return True
    return False


def _gia_tri_sau_nhan(nhan: str, dongs: list[str]) -> str | None:
    mau = re.compile(re.escape(nhan.strip()) + r"\s*[:=]\s*(.+)$", re.I)
    for d in dongs:
        m = mau.search(d)
        if m:
            return m.group(1).strip()
    return None


def cham(text: str, drive: dict) -> dict | None:
    tag_log = (drive or {}).get("tag_log") or {}
    if not tag_log:
        return None
    m = DONG_RE.match(text or "")
    if not m:
        return None
    nhan, mong = m.group("nhan").strip(), m.group("gt").strip()
    sdk = SDK_RE.search(mong) or (BAN_RE.match(mong) if nhan.casefold() == "sdk" else None)
    ban = BAN_TAB.get()
    if sdk and ban:                  # dong chep tu tab cu: so theo ban cua tab dang chay
        thay = next((USING_RE.search(d).group(1) for d in tag_log.get(TAG_SDK, []) if USING_RE.search(d)), None)
        if thay is None:
            return out(NEEDS_HUMAN, f"log tag {TAG_SDK} không có dòng 'Using version'", "")
        v = PASS if khop_ban(thay, f"{ban} hay {ban}-alpha x", ban) else FAIL
        return out(v, f"tag {TAG_SDK}: 'Using version {thay}' — dòng chép từ tab cũ ({mong}), chấm theo SDK "
                      f"của tab {ban}", thay)
    if sdk:
        thay = next((USING_RE.search(d).group(1) for d in tag_log.get(TAG_SDK, []) if USING_RE.search(d)), None)
        if thay is None:
            return out(NEEDS_HUMAN, f"log tag {TAG_SDK} không có dòng 'Using version'", "")
        v = PASS if khop_ban(thay, mong, sdk.group(1)) else FAIL
        return out(v, f"tag {TAG_SDK}: 'Using version {thay}' — kỳ vọng {mong if v == PASS else sdk.group(1)}", thay)
    for tag, dongs in tag_log.items():
        thay = _gia_tri_sau_nhan(nhan, dongs)
        if thay is not None and ban and "lib" in nhan.casefold():
            # Ban Lib Ads di theo SDK cua tab, so trong dong chep (1.2.10 cua 3.6.1) khong con dung
            return out(PASS, f"tag {tag}: '{nhan}: {thay}' — dòng chép từ tab cũ (kỳ vọng cũ {mong}), "
                             f"bản Lib theo SDK {ban}", thay)
        if thay is not None:
            v = PASS if thay.casefold() == mong.casefold() else FAIL
            return out(v, f"tag {tag}: '{nhan}: {thay}' — kỳ vọng {mong}", thay)
    if "=" not in text:
        return None             # "OB2: 'FR - OB2 title'" khong phai dong tag - luat khac cham
    return out(NEEDS_HUMAN, f"không thấy nhãn {nhan!r} trong log các tag đã đọc ({', '.join(tag_log)}; "
                            f"{sum(len(d) for d in tag_log.values())} dòng) — tester mode chưa bật?", "")
