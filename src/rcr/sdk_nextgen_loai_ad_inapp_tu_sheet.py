"""Loai ad in-app (banner / native / rewarded...) cua app, doc tu muc "3. ID ads inapp" sheet "Check thong so KT".

Luong tutorial khong di toi Home nen checklist Next-Gen tung gan cung "Khong ap dung - chi co trong app" cho
banner / rewarded / native danh sach. Sai khi app THAT SU co loai do trong app (AIP805 1.5.0 co banner Home,
15/12/2026). Sheet la nguon QA ghi vi tri in-app -> doc no de biet loai nao app co.

Muc in-app co hai khuon (do 15/12/2026, 35 tab):
  - hang ngan `501_home_banner | ca-app-pub-...` (AIP805) hoac `show_reward_chat | ca-app-pub-...` (AIP931)
  - bang nhieu cot `Screen | Ad Name | Priority | Ad description | Ad Type | Ad ID | Key remote` - hang bac
    thap (`native_loading | 2.0 | ca-app-pub-...`) thuong bo trong cot Ad Type -> lay theo hang `_high` cung ten.
"""

from __future__ import annotations

import os
import re

from . import ad_units_sheet, tc_source

BANNER, COLLAPSIBLE, NATIVE, NATIVE_LIST = "banner", "collapsible", "native", "native_list"
REWARDED, REWARDED_INTER, INTER = "rewarded", "rewarded_inter", "interstitial"
TEN_LOAI = {BANNER: "banner", COLLAPSIBLE: "collapsible banner", NATIVE: "native", NATIVE_LIST: "native danh sách",
            REWARDED: "rewarded", REWARDED_INTER: "rewarded interstitial", INTER: "interstitial"}

_MUC_INAPP = re.compile(r"^\s*3\s*\.\s*id\s*ads\s*in\s*-?\s*app", re.I)
_MUC_BAT_KY = re.compile(r"^\s*\d+\s*\.\s+\S")      # "4. ID ads resume" ket thuc muc in-app; "1.0" (cot No.) thi khong
_TEN = re.compile(r"^[A-Za-z0-9]+(?:[_-][A-Za-z0-9]+)+$")
# Cot Ad Type QA go tay, co ca loi chinh ta ("Intersitial") -> so sau khi bo dau cach / gach.
_AD_TYPE = {"banner": BANNER, "collapsible": COLLAPSIBLE, "collapsiblebanner": COLLAPSIBLE, "native": NATIVE,
            "nativelist": NATIVE_LIST, "interstitial": INTER, "intersitial": INTER, "inter": INTER,
            "reward": REWARDED, "rewarded": REWARDED, "rewardvideo": REWARDED, "rewardedvideo": REWARDED,
            "rewardedinterstitial": REWARDED_INTER, "rewardinterstitial": REWARDED_INTER,
            "rewardinter": REWARDED_INTER, "rewardedinter": REWARDED_INTER}


def _chuan_ten(o: str) -> str:
    """`show_reward_chat_high` -> `reward_chat` (goc chung cua hai bac gia, de hang bac thap muon Ad Type)."""
    t = re.sub(r"^show[-_]", "", o.strip().lower())
    return re.sub(r"[-_]high\d*$", "", t)


def loai_tu_ten(ten: str) -> str:
    """Suy loai tu ten vi tri. Khong ro (vd `result_img_vid`) -> '' (khong doan bua)."""
    tu = set(re.split(r"[-_]", ten.lower()))
    if any(t.startswith("collap") for t in tu):
        return COLLAPSIBLE
    if "banner" in tu:
        return BANNER
    if "native" in tu:
        return NATIVE_LIST if tu & {"list", "feed", "items"} else NATIVE
    thuong, inter = bool(tu & {"reward", "rewarded"}), bool(tu & {"inter", "interstitial"})
    if thuong:
        return REWARDED_INTER if inter else REWARDED
    return INTER if inter else ""


def _loai_hang(ten: str, ad_type: str, da_biet: dict[str, str]) -> str:
    """Cot Ad Type thang ten (`banner_chat_character` ma Ad Type Native la native); ten chi lam ro them
    collapsible / native danh sach. Hang khong co Ad Type -> muon cua hang cung goc, roi moi suy tu ten."""
    theo_ten = loai_tu_ten(ten) if ten else ""
    if ad_type:
        if ad_type == BANNER and theo_ten == COLLAPSIBLE or ad_type == NATIVE and theo_ten == NATIVE_LIST:
            return theo_ten
        return ad_type
    if not ten:
        return ""
    return da_biet.get(_chuan_ten(ten)) or theo_ten


def doc_muc_inapp(rows: list[list[str]]) -> dict[str, list[tuple[str, str]]] | None:
    """{loai: [(vi tri, ID)]} cua muc "3. ID ads inapp". Khong co tieu de muc -> None (khuon la, khong ket luan)."""
    bat_dau = next((i for i, r in enumerate(rows) if r and _MUC_INAPP.match(r[0])), None)
    if bat_dau is None:
        return None
    ra: dict[str, list[tuple[str, str]]] = {}
    da_biet: dict[str, str] = {}
    for r in rows[bat_dau + 1:]:
        if r and _MUC_BAT_KY.match(r[0]):
            break
        ma = next((c for c in r if ad_units_sheet.ID_RE.match(c)), "")
        if not ma:
            continue
        ten = next((c for c in r if _TEN.match(c) and not ad_units_sheet.ID_RE.match(c)), "")
        ad_type = next((_AD_TYPE[k] for c in r if (k := re.sub(r"[\s_-]+", "", c.lower())) in _AD_TYPE), "")
        loai = _loai_hang(ten, ad_type, da_biet)
        if ten and loai:
            da_biet.setdefault(_chuan_ten(ten), loai)
        if loai:
            ra.setdefault(loai, []).append((re.sub(r"^show[-_]", "", ten, flags=re.I) or "?", ma))
    return ra


def doc_tab(path, package: str) -> dict[str, list[tuple[str, str]]] | None:
    """Muc in-app cua tab co dong "Package name" = `package`. Khong co tab / khong co muc -> None."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            rows = [[str(v).strip() for v in r if v not in (None, "") and str(v).strip()]
                    for r in ws.iter_rows(values_only=True)]
            if any(len(r) >= 2 and r[0].lower() == "package name" and r[1] == package for r in rows):
                return doc_muc_inapp([r for r in rows if r])
        return None
    finally:
        wb.close()


def _tai_file(out_dir) -> str:
    """Tach rieng de test chan mang (conftest thay ham nay)."""
    return tc_source.tai_ve(os.environ.get("RC_AD_UNITS_SHEET") or ad_units_sheet.LINK, out_dir)


def tai(package: str, out_dir) -> dict[str, list[tuple[str, str]]] | None:
    """Tai ban MOI NHAT sheet roi doc muc in-app. Tai hong / file hong / khong co tab -> None: khong lui ve ban
    cu vi QA sua sheet lien tuc (cung luat `ad_units_sheet.tai`)."""
    try:
        return doc_tab(_tai_file(out_dir), package)
    except Exception:  # noqa: BLE001 - mang loi (RcError) / xlsx hong (BadZipFile) -> chua doc duoc, khong giet luot cham
        return None


def co(loai: dict | None, can: tuple[str, ...]) -> list[tuple[str, str]]:
    """Cac (vi tri, ID) thuoc mot trong cac loai `can`."""
    return [x for k in can for x in (loai or {}).get(k, [])]
