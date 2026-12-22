"""Dong plan tuan can len report cuoi ngay: app Android do Duyen phu trach, trang thai Released / Testing / Fixing.

Bang plan nam tren cung cua tab tuan (tieu de "Tên dự án/task | App version | PIC | Trạng thái | Release thực tế").
Cot PIC o bang plan (khong co o bang report). Dong khong thuoc PIC Duyen hoac la iOS / Web bi bo han (khong len tin bao).
Released chi tinh khi "Release thực tế" = hom nay: dong da Released tu hom truoc van nam trong tab nhung khong phai viec cua ngay.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata

from . import build_ma_app, plan_tuan, report_hang_ngay_chu as chu

VER_RE = re.compile(r"(\d+\.\d+\.\d+)")
PIC = "duyen"


def bo_dau(s) -> str:
    s = unicodedata.normalize("NFD", str(s or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if not unicodedata.combining(c)).casefold()


def la_pic_duyen(pic) -> bool:
    """Cot PIC co "Duyên" / "Duyen" / "DuyenLTA" (khong phan biet hoa thuong va dau), lan trong "Duyên,Mơ" van tinh."""
    return PIC in bo_dau(pic)


def la_android(os_, loai) -> bool:
    return "android" in bo_dau(os_) or "android" in bo_dau(loai)


def _ngay(v) -> dt.date | None:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", str(v or ""))
    return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def tab_tuan(wb, ngay: dt.date):
    """Tab tuan chua `ngay` (cung cach chon voi `plan_tuan.yeu_cau`)."""
    return next((w for w in wb.worksheets if (t := plan_tuan.tuan_cua_tab(w.title)) and t[0] <= ngay <= plan_tuan.het_tuan(t[1])), None)


def doc_plan(ws) -> list[dict]:
    """Moi dong bang plan co ma app: {ma, version, os, loai, pic, trang_thai, release, dong}. Bang plan = tu dong tieu de
    co cot "Trạng thái" toi dong tieu de ke tiep (bang Report co cot "Tên dự án" nhung khong co "Trạng thái")."""
    ra, cot = [], {}
    for hang in ws.iter_rows():
        gt = [c.value for c in hang]
        chuan_ = [plan_tuan.chuan_tieu_de(v) for v in gt]
        if "tên dự án" in chuan_:
            cot = {k: chuan_.index(k) for k in ("tên dự án", "app version", "pic", "trạng thái", "release thực tế", "os", "loại dự án")
                   if k in chuan_} if "trạng thái" in chuan_ else {}
            continue
        if not cot:
            continue

        def o(k):
            i = cot.get(k, -1)
            return gt[i] if 0 <= i < len(gt) else None
        ma = next((m.group(1).upper() for m in build_ma_app.MA_RE.finditer(str(o("tên dự án") or ""))), None)
        ver = VER_RE.search(str(o("app version") or ""))
        if ma:
            ra.append({"ma": ma, "version": ver.group(1) if ver else "", "os": str(o("os") or ""),
                       "loai": str(o("loại dự án") or ""), "pic": str(o("pic") or ""),
                       "trang_thai": str(o("trạng thái") or "").strip(), "release": _ngay(o("release thực tế")),
                       "dong": hang[0].row})
    return ra


def loc_hom_nay(dong: list[dict], ngay: dt.date) -> tuple[list[dict], list[dict]]:
    """(chon, bo_qua co ly do). Khong phai PIC Duyen / iOS / trang thai khac Released-Testing-Fixing / Released cua
    ngay khac -> bo han (khong vao ca hai danh sach)."""
    chon, bo = [], []
    for d in dong:
        if not (la_pic_duyen(d["pic"]) and la_android(d["os"], d["loai"])) or chu.chuan(d["trang_thai"]) not in chu.TRANG_THAI:
            continue
        if chu.chuan(d["trang_thai"]) == "released":
            if d["release"] is None:
                bo.append({"ma": d["ma"], "ly_do": f"Released nhưng ô Release thực tế (dòng {d['dong']}) trống"})
                continue
            if d["release"] != ngay:
                continue
        if not d["version"]:
            bo.append({"ma": d["ma"], "ly_do": f"dòng plan {d['dong']} chưa ghi App version"})
            continue
        chon.append(d)
    return chon, bo
