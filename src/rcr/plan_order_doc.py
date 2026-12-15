"""Doc sheet ORDER cua dev ("VisionLab Product Inhouse D0"): tab tuan hien tai + cac dong Android QA can test.

User chot 15/12/2026: copy dong Android cua ORDER sang plan tuan cua QA. Tab ORDER ten theo ngay, KHONG co nam
("14/12 - 18/12", "3/9 - 4/9", "20/04 - 25/04 + T3/T4"); tab khac ("Plan H1/2026") bo qua. Ban export xlsx cua Google
bo dau "/" trong ten tab ("1412 - 1812") nen doc ca hai dang. Nam suy tu hom nay (tuan vat qua nam moi 28/12 - 1/1).
Dong co "Ưu tiên Test" = 0 khong copy (user chot 15/12/2026). Cot tim theo ten tieu de, khong theo chi so co dinh.
"""

from __future__ import annotations

import datetime as dt
import re

from . import build_ma_app, plan_tuan, plan_tuan_ghi

ENV = "RC_PLAN_ORDER_SHEET"
ID_MAC_DINH = "1YFfjdR8A3vLYC0gBn36aFYoOMymxkvmw44GdR0eCOxE"
TAB_CO_GACH = re.compile(r"^\s*(\d{1,2})/(\d{1,2})\s*-\s*(\d{1,2})/(\d{1,2})(?!\d)")
TAB_BO_GACH = re.compile(r"^\s*(\d{2,4})\s*-\s*(\d{2,4})(?!\d)")
MUC_KHAC_RE = re.compile(r"\b(?:ios|web)\b")


def link_order(gia_tri: str = "") -> str:
    """Link sheet ORDER: bien RC_PLAN_ORDER_SHEET (link hoac id), khong dat thi dung sheet mac dinh."""
    g = (gia_tri or "").strip()
    if not g:
        g = ID_MAC_DINH
    return g if "/" in g else f"https://docs.google.com/spreadsheets/d/{g}"


def _cach_tach(chu: str):
    """'412' -> (4, 12) / (41, 2): ten tab export mat dau '/' nen thu moi cach tach ngay | thang."""
    for i in range(1, len(chu)):
        if i <= 2 and len(chu) - i <= 2:
            yield int(chu[:i]), int(chu[i:])


def _ung_vien(ten: str) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    m = TAB_CO_GACH.match(ten or "")
    if m:
        a, b, c, d = (int(x) for x in m.groups())
        return [((a, b), (c, d))]
    m = TAB_BO_GACH.match(ten or "")
    if not m:
        return []
    return [(x, y) for x in _cach_tach(m.group(1)) for y in _cach_tach(m.group(2))]


def khoang_cua_tab(ten: str, ngay: dt.date) -> tuple[dt.date, dt.date] | None:
    """Ten tab ORDER -> (dau, cuoi) cua tuan chua `ngay` (nam suy tu `ngay`, thu 7 / CN thuoc tuan vua qua nhu
    plan_tuan.het_tuan); khong chua `ngay` / khong phai tab tuan -> None."""
    tot = None
    for (d1, m1), (d2, m2) in _ung_vien(ten):
        for nam in (ngay.year, ngay.year + 1, ngay.year - 1):
            try:
                dau, cuoi = dt.date(nam - 1 if m1 > m2 else nam, m1, d1), dt.date(nam, m2, d2)
            except ValueError:
                continue
            # Tab tuan nam gon trong 1 tuan ISO; ten khong co nam nen tab nam cu ("15/12 - 21/12" cua 2025 la thu 3 -> thu 2
            # nam nay) bi loai o day, tab thu 2 -> thu 6 chon uu tien o `chon_tab`.
            if (dau <= cuoi and dau.isocalendar()[:2] == cuoi.isocalendar()[:2]
                    and dau <= ngay <= plan_tuan.het_tuan(cuoi)):
                if tot is None or (dau.weekday() == 0, dau) > (tot[0].weekday() == 0, tot[0]):
                    tot = (dau, cuoi)
    return tot


def chon_tab(ten_cac_tab: list[str], ngay: dt.date) -> str | None:
    """Tab tuan chua `ngay`; nhieu tab trung (ten khong co nam) thi uu tien tab bat dau thu 2, roi tab bat dau muon nhat."""
    co = [((k[0].weekday() == 0, k[0]), t) for t in ten_cac_tab if (k := khoang_cua_tab(t, ngay))]
    return max(co)[1] if co else None


def so_chuan(v) -> str:
    """O Uu tien: 18 / 18.0 / ' 18 ' -> '18'; chu thuong giu nguyen (bo khoang trang thua)."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    t = str(v).strip()
    try:
        f = float(t.replace(",", "."))
        return str(int(f)) if f.is_integer() else t
    except ValueError:
        return t


def chu_o(r, i: int) -> str:
    v = r[i] if 0 <= i < len(r) else None
    return "" if v is None else str(v).strip()


def gon(chu: str) -> str:
    return " ".join((chu or "").split())


def _cot_order(r) -> dict[str, int]:
    ten = {gon(str(v)).casefold(): i for i, v in enumerate(r) if v is not None}
    if not {"scope", "app version", "ưu tiên test"} <= ten.keys():
        return {}
    return {"ma": ten["scope"] - 1, "scope": ten["scope"], "ver": ten["app version"],
            "chi_tiet": ten.get("chi tiết", -1), "uu": ten["ưu tiên test"]}


def _gop(ra: dict, ma: str, ver: str, detail: str, uu: str) -> None:
    """Cung (ma, version) xuat hien nhieu dong (dong app + dong con) -> mot dong plan: detail noi nhau, uu tien lon nhat."""
    k = (ma, ver)
    if k not in ra:
        ra[k] = {"ma": ma, "version": ver, "detail": detail, "uu_tien": uu}
        return
    c = ra[k]
    c["detail"] = "\n".join(x for x in (c["detail"], detail) if x)
    if uu.isdigit() and (not c["uu_tien"].isdigit() or int(uu) > int(c["uu_tien"])):
        c["uu_tien"] = uu


def doc_order(path, ngay: dt.date) -> dict:
    """-> {tab, lydo, dong: [{ma, version, detail, uu_tien}], bo_qua_0}. Khong co tab tuan / muc Android -> dong rong + lydo."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ten = chon_tab([w.title for w in wb.worksheets], ngay)
        if ten is None:
            return {"tab": None, "lydo": f"sheet order chưa có tab tuần chứa ngày {ngay:%d/%m/%Y}", "dong": [], "bo_qua_0": 0}
        ra: dict = {}
        cot, trong_android, ma_hien, bo = {}, False, "", 0
        for r in wb[ten].iter_rows(values_only=True):
            if not cot:
                cot = _cot_order(r)
                continue
            o = [chu_o(r, i) for i in range(len(r))]
            if not any(o):
                continue
            if o[0] and sum(1 for x in o if x) == 1:        # dong muc: "Android App", "Apply SDK", "iOS App"...
                t = gon(o[0]).casefold()
                if MUC_KHAC_RE.search(t) and trong_android:
                    break
                trong_android = trong_android or "android" in t
                ma_hien = ""
                continue
            if not trong_android:
                continue
            m = build_ma_app.MA_RE.match(chu_o(r, cot["ma"])) if chu_o(r, cot["ma"]) else None
            if chu_o(r, cot["ma"]):
                ma_hien = m.group(1).upper() if m else ""   # o ma la chu la -> khong suy ma tu dong tren
            ver = plan_tuan_ghi.version_trong(chu_o(r, cot["ver"]))
            if not ma_hien or not ver:
                continue
            uu = so_chuan(chu_o(r, cot["uu"]))
            if uu == "0":
                bo += 1
                continue
            detail = "\n".join(x for x in (chu_o(r, cot["scope"]), chu_o(r, cot["chi_tiet"])) if x)
            _gop(ra, ma_hien, ver, detail, uu)
        if not cot:
            return {"tab": ten, "lydo": f"tab order {ten} không có dòng tiêu đề Scope / App version / Ưu tiên Test",
                    "dong": [], "bo_qua_0": 0}
        if not trong_android:
            return {"tab": ten, "lydo": f"tab order {ten} không có mục Android App", "dong": [], "bo_qua_0": 0}
        return {"tab": ten, "lydo": "", "dong": list(ra.values()), "bo_qua_0": bo}
    finally:
        wb.close()
