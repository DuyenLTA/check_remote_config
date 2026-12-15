"""Doc sheet ORDER khi Google khong cho tai xlsx an danh (sheet rieng tu: HTTP 401) - chi DOC, qua `claude -p`.

Sheet order cua dev khong mo "ai co link cung xem", nen `tc_source.tai_ve` that bai; Claude tren may bot co ket noi Google
Sheets cua tai khoan duoc cap quyen. Chi cho 2 tool DOC (get_spreadsheet, get_values) - khong co update_values / insert.
Du lieu lay tu `tool_result` trong stream-json (nguyen van tool tra ve), KHONG de model chep lai noi dung o sheet.
Chay 2 luot: (1) liet ke ten tab -> code chon tab tuan (`plan_order_doc.chon_tab`), (2) doc dung tab do. Ket qua ghi ra
xlsx 1 tab (ten bo dau "/" nhu ban export) de `plan_order_doc.doc_order` dung nguyen. User chot 15/12/2026.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path

from . import plan_order_doc, plan_tuan_ghi
from .models import RcError

G = plan_tuan_ghi.G
TOOLS = [G + "get_spreadsheet", G + "get_values"]        # chi doc
MAX_TURNS = "8"
VUNG = "A1:Z400"


def lenh() -> list[str]:
    exe = shutil.which("claude") or "claude"
    return [exe, "-p", "--output-format", "stream-json", "--verbose", "--settings", '{"disableAllHooks": true}',
            "--max-turns", MAX_TURNS, "--allowedTools", *TOOLS]


def ket_qua_tool(stdout: str) -> list[dict]:
    """Cac `tool_result` dang JSON trong stream-json cua `claude -p` (dong khong phai JSON bi bo qua)."""
    ra = []
    for dong in (stdout or "").splitlines():
        try:
            d = json.loads(dong)
        except ValueError:
            continue
        nd = (d.get("message") or {}).get("content") if d.get("type") == "user" else None
        for c in nd if isinstance(nd, list) else []:
            if not (isinstance(c, dict) and c.get("type") == "tool_result"):
                continue
            x = c.get("content")
            if isinstance(x, list):
                x = "".join(p.get("text", "") for p in x if isinstance(p, dict))
            try:
                v = json.loads(x) if isinstance(x, str) else None
            except ValueError:
                continue
            if isinstance(v, dict):
                ra.append(v)
    return ra


def _chay(prompt: str, chay) -> str:
    from . import bot_chay_claude

    try:
        p = chay(lenh(), input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                 timeout=plan_tuan_ghi.TIMEOUT, env=bot_chay_claude.moi_truong())
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RcError(f"không chạy được Claude để đọc sheet order: {exc}") from None
    return p.stdout or ""


def _prompt(sid: str, buoc: str) -> str:
    return ("Luot nay do bot QA goi, KHONG co nguoi. CHI DOC, tuyet doi khong ghi / sua gi. Khong lam gi ngoai buoc duoi day.\n"
            f"spreadsheetId: {sid}\n{buoc}\nTra loi mot chu: XONG.")


def doc_qua_claude(sid: str, ngay: dt.date, out_dir, chay=subprocess.run) -> str:
    """-> duong dan xlsx 1 tab chua tab ORDER tuan chua `ngay`. Khong co tab / khong doc duoc -> RcError."""
    ds = ket_qua_tool(_chay(_prompt(sid, 'Goi get_spreadsheet voi fields ["sheets.properties.title"].'), chay))
    ten_tab = [s["properties"]["title"] for d in ds for s in (d.get("content") or {}).get("sheets", [])
               if isinstance(s, dict) and "title" in (s.get("properties") or {})]
    if not ten_tab:
        raise RcError("Claude không liệt kê được tab của sheet order")
    ten = plan_order_doc.chon_tab(ten_tab, ngay)
    if ten is None:
        # Giong ban xlsx: doc_order se bao "chua co tab tuan" voi 1 tab khong khop.
        return _ghi_xlsx([["(không có tab tuần)"]], "khong co tab tuan", sid, out_dir)
    gt = ket_qua_tool(_chay(_prompt(sid, f"Goi get_values DUNG MOT lan voi range \"'{ten}'!{VUNG}\"."), chay))
    luoi = next((d["values"] for d in gt if isinstance(d.get("values"), list)), None)
    if not luoi:
        raise RcError(f"Claude không đọc được tab order {ten}")
    return _ghi_xlsx(luoi, ten, sid, out_dir)


def _ghi_xlsx(luoi: list[list], ten_tab: str, sid: str, out_dir) -> str:
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = re.sub(r"[\\/?*\[\]:]", "", ten_tab)[:31] or "tab"       # ten tab xlsx khong co "/" nhu ban export Google
    for r in luoi:
        ws.append(list(r))
    dich = Path(out_dir) / f"order-{sid}.xlsx"
    dich.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dich)
    return str(dich)
