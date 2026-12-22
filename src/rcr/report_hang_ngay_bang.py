"""Tim bang "Công việc hàng ngày" (bang Report duoi bang plan tuan) theo TIEU DE, khong hardcode toa do.

Tieu de bang gop o nhieu dong: o "Công việc hàng ngày" (gop ngang E:I), ngay duoi la dong "Thứ 2 ... Thứ 6", cot
"Tên dự án" gop doc A33:A36... Bang plan o tren cung co cot "Tên dự án/task" nhung khong co dong Thu 2..Thu 6, nen
neo vao dong Thu 2..Thu 6 de khong lan hai bang.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import build_ma_app, plan_tuan

TIEU_DE_BANG = "công việc hàng ngày"
THU = [f"thứ {n}" for n in range(2, 7)]          # weekday() 0..4
DONG_TIEU_DE_TOI_DA = 4                          # khoi tieu de gop cao toi da (A33:A36)
VER_RE = re.compile(r"(?<![\d.])(\d+\.\d+\.\d+)(?![\d.])")


@dataclass
class Bang:
    cot_thu: dict[int, int]     # weekday (0 = Thu 2) -> chi so cot (1-based)
    cot_ten: int                # cot "Tên dự án"
    dong_dau: int               # dong ngay duoi dong "Thứ 2..Thứ 6"


def _chu(o) -> str:
    return " ".join(str(o).split()).casefold() if o is not None else ""


def tim_bang(ws) -> Bang | None:
    """Bang dau tien co o "Công việc hàng ngày" va ngay duoi/cung khoi do la dong Thu 2..Thu 6. Khong co -> None."""
    for hang in ws.iter_rows():
        goc = next((c for c in hang if _chu(c.value) == TIEU_DE_BANG), None)
        if goc is None:
            continue
        for r in range(goc.row, goc.row + DONG_TIEU_DE_TOI_DA):
            cot_thu = {i: c.column for c in ws[r] if (i := next((k for k, t in enumerate(THU) if _chu(c.value) == t), None)) is not None}
            if len(cot_thu) != len(THU):
                continue
            # "Tên dự án" nam trong khoi tieu de (dong goc-1 .. dong Thu), cot dau tien khop
            for rr in range(max(1, goc.row - 2), r + 1):
                ten = next((c.column for c in ws[rr] if plan_tuan.chuan_tieu_de(c.value) == "tên dự án"), None)
                if ten:
                    return Bang(cot_thu, ten, r + 1)
    return None


def _o(ws, row: int, col: int) -> str:
    v = ws.cell(row, col).value
    return "" if v is None else str(v).strip()


def tim_dong(ws, bang: Bang, ma: str, version: str) -> tuple[int | None, str]:
    """Dong cua app `ma` trong bang report -> (so dong, ""); khong thay / khong chon duoc -> (None, ly do).
    App co nhieu dong (cung ma, moi version mot dong): chon dong co ghi `version` o cac cot Thu; khong dong nao ghi
    version nay thi chon dong duy nhat chua ghi version nao; con lai la nhap nhang -> bo qua."""
    ung = []
    for r in range(bang.dong_dau, ws.max_row + 1):
        ten = _o(ws, r, bang.cot_ten)
        if any(m.group(1).upper() == ma.upper() for m in build_ma_app.MA_RE.finditer(ten)):
            ung.append(r)
    if not ung:
        return None, "không có dòng của app trong bảng report"
    if len(ung) == 1:
        return ung[0], ""
    vers = {r: {v for c in bang.cot_thu.values() for v in VER_RE.findall(_o(ws, r, c))} for r in ung}
    khop = [r for r in ung if version in vers[r]]
    if len(khop) == 1:
        return khop[0], ""
    trong = [r for r in ung if not vers[r]]
    if not khop and len(trong) == 1:
        return trong[0], ""
    return None, f"nhiều dòng của app trong bảng report, không phân biệt được version {version}"
