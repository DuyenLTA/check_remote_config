"""Sheet plan tuan mau (xlsx) dung chung cho test report cuoi ngay: cung bo cuc voi sheet that (doc 22/12/2026).

Bang plan o tren (tieu de dong 2, cot "Tên dự án/task", PIC o cot H, Trạng thái cot I, Release thực tế cot L);
bang "Report" o duoi: tieu de gop o (A33:A36 ... E34:I34 "Công việc hàng ngày", E35:I35 = Thứ 2..Thứ 6).
"""

from __future__ import annotations

import datetime as dt

import openpyxl

TAB = "2112-25122026"
HOM_NAY = dt.date(2026, 12, 22)          # Thu Ba -> cot F cua bang report


def plan(ten, version, pic, tt, os_="Android", loai=None, rel=None):
    return {"ten": ten, "version": version, "pic": pic, "tt": tt, "os": os_,
            "loai": loai or f"VSL - {os_}", "rel": rel}


def report(ten, os_="Android", **thu):
    """thu: t2..t6 -> chu."""
    return {"ten": ten, "os": os_, "loai": f"VSL - {os_}", **thu}


PLAN_MAC_DINH = [
    plan("[IIP032] Artimind", "Ver 7.9.8", "Duyên", "Fixing", os_="iOS"),
    plan("AIP919", "2.4.0", "Duyên", "Testing"),
    plan("AIP872", "2.1.0", "Duyên", "Released", rel=HOM_NAY),
    plan("AIP882", "4.7.0", "Mơ", "Testing"),
    plan("AIP931", "1.3.0", "Duyên,Mơ", "Fixing"),
    plan("AIP508", "1.3.0", "Duyen", "Pending"),
    plan("AIP940", "1.3.0", "DuyenLTA", "Released", rel=HOM_NAY - dt.timedelta(days=1)),
]
REPORT_MAC_DINH = [
    report("[IIP032] Artimind", "iOS", t2="test v7.9.8(2) doing"),
    report("AIP919", t2="test v2.4.0 doing"),
    report("AIP872", t2="test v2.1.0 doing"),
    report("AIP882"),
    report("AIP931"),
    report("AIP508"),
    report("AIP940"),
    report("AIP872"),
]


def tao_sheet(path, plan_rows=None, report_rows=None, tab=TAB):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = tab
    ws["A1"] = "Plan "
    for i, h in enumerate(["STT", "Loại dự án", "OS", "Tên dự án/task", "App version ", "Detail ", "Ưu tiên", "PIC",
                           "Trạng thái", "Dev done", "Lịch Release", "Release thực tế", "Vấn đề phát sinh"], 1):
        ws.cell(2, i, h)
    plan_rows = PLAN_MAC_DINH if plan_rows is None else plan_rows
    for n, p in enumerate(plan_rows):
        r = 3 + n
        for c, v in ((2, p["loai"]), (3, p["os"]), (4, p["ten"]), (5, p["version"]), (8, p["pic"]), (9, p["tt"]),
                     (12, p["rel"] and dt.datetime.combine(p["rel"], dt.time()))):
            if v:
                ws.cell(r, c, v)
    top = 3 + len(plan_rows) + 4                 # "Report" cach bang plan vai dong, nhu sheet that
    ws.cell(top - 1, 1, "Report")
    for c, h in ((1, "   STT"), (2, "Loại dự án"), (3, "OS"), (4, "Tên dự án"), (5, "Dự án"), (10, "Vấn đề phát sinh")):
        ws.cell(top, c, h)
    ws.cell(top + 1, 5, "Công việc hàng ngày")
    for i, t in enumerate(["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6"]):
        ws.cell(top + 2, 5 + i, t)
    for c in "ABCD":
        ws.merge_cells(f"{c}{top}:{c}{top + 3}")
    ws.merge_cells(f"E{top}:I{top}")
    ws.merge_cells(f"E{top + 1}:I{top + 1}")
    ws.merge_cells(f"J{top}:J{top + 3}")
    for n, rp in enumerate(REPORT_MAC_DINH if report_rows is None else report_rows):
        r = top + 4 + n
        ws.cell(r, 1, float(n + 1))
        ws.cell(r, 2, rp["loai"])
        ws.cell(r, 3, rp["os"])
        ws.cell(r, 4, rp["ten"])
        for i, k in enumerate(["t2", "t3", "t4", "t5", "t6"]):
            if rp.get(k):
                ws.cell(r, 5 + i, rp[k])
    wb.save(path)
    return path, top + 4          # dong dau tien cua du lieu report
