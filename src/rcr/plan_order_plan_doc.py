"""Doc phan "Plan" cua tab tuan trong sheet plan QA: dong Android, cot, vi tri chen dong moi.

Bang plan: ["STT", "Loại dự án", "OS", "Tên dự án", "App version ", "Detail ", "Ưu tiên", "PIC", "Trạng thái", ...]
(tieu de co khoang trang thua). Phan plan ket thuc o dong dau tien co o dau bat dau "LINK ORDER" hoac = "Report":
phan "Report" ben duoi khong bao gio doc / sua (user chot 15/12/2026).
"""

from __future__ import annotations

import datetime as dt
import re

from . import build_ma_app, plan_tuan
from .models import RcError
from .plan_order_doc import chu_o, gon, so_chuan

COT = {"loai": "loại dự án", "os": "os", "ten": "tên dự án", "ver": "app version", "detail": "detail", "uu": "ưu tiên"}
HET_PLAN_RE = re.compile(r"^(?:link order|report$)")


def chon_tab(wb, ngay: dt.date):
    """Tab plan tuan chua `ngay` (thu 7 / CN thuoc tuan vua qua); nhieu tab thi lay tab bat dau muon nhat."""
    co = [(t[0], w) for w in wb.worksheets if (t := plan_tuan.tuan_cua_tab(w.title)) and t[0] <= ngay <= plan_tuan.het_tuan(t[1])]
    return max(co, key=lambda c: c[0])[1] if co else None


def _kieu(loai: str, os_: str) -> str:
    """android / khac (iOS, Web...) / trong (chua dien Loai + OS)."""
    chu = f"{loai} {os_}".casefold()
    if "android" in chu:
        return "android"
    return "khac" if chu.strip() else "trong"


def doc_plan(path, ngay: dt.date) -> dict:
    """-> {tab, lydo, cot: {loai, os, ten, ver, detail, uu: chi so}, dong_tieu_de, cuoi_muc, cuoi_android, dong: [...]}.
    Moi dong: {dong, kieu, ma, versions, loai, os, detail, uu_tien}. Khong co tab -> tab None + lydo."""
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        ws = chon_tab(wb, ngay)
        if ws is None:
            return {"tab": None, "lydo": f"plan chưa có tab tuần chứa ngày {ngay:%d/%m/%Y}"}
        cot, h, cuoi_muc, dong = {}, 0, 0, []
        for hang in ws.iter_rows():
            r = [c.value for c in hang]
            n = hang[0].row
            if not cot:
                ten = {plan_tuan.chuan_tieu_de(str(v)): i for i, v in enumerate(r) if v is not None}
                if all(t in ten for t in COT.values()):
                    cot, h, cuoi_muc = {k: ten[t] for k, t in COT.items()}, n, n
                continue
            dau = gon(chu_o(r, 0)).casefold()
            if HET_PLAN_RE.match(dau):
                break
            if any(chu_o(r, i) for i in range(len(r))):
                cuoi_muc = n
            ten_du_an = chu_o(r, cot["ten"])
            m = build_ma_app.MA_RE.match(ten_du_an) if ten_du_an else None
            loai, os_ = chu_o(r, cot["loai"]), chu_o(r, cot["os"])
            dong.append({"dong": n, "kieu": _kieu(loai, os_), "ma": m.group(1).upper() if m else "",
                         "versions": re.findall(r"\d+\.\d+\.\d+", chu_o(r, cot["ver"])), "loai": loai, "os": os_,
                         "detail": chu_o(r, cot["detail"]), "uu_tien": so_chuan(chu_o(r, cot["uu"]))})
        if not cot:
            raise RcError(f"tab plan {ws.title.strip()} không có dòng tiêu đề «Loại dự án / OS / Tên dự án / App version / "
                          "Detail / Ưu tiên»")
        android = [d["dong"] for d in dong if d["kieu"] == "android" and d["ma"]]
        return {"tab": ws.title.strip(), "lydo": "", "cot": cot, "dong_tieu_de": h, "cuoi_muc": cuoi_muc,
                "cuoi_android": max(android) if android else None, "dong": dong}
    finally:
        wb.close()
