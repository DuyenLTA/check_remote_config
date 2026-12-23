"""Kiem tra connector Google Sheets cua Claude (bot goi `claude -p`) con dung duoc truoc gio ghi report.

Chi DOC (get_spreadsheet), khong ghi o nao. Dung chung lenh `plan_tuan_ghi.lenh()` voi luc ghi that nen cung quyen tool.
`kiem_tra` tra "" neu on, nguoc lai tra ly do ngan (khong nem loi).
"""

from __future__ import annotations

import json
import re
import subprocess

KET_QUA_RE = re.compile(r"KET_QUA:\s*(\{.*\})")
TIMEOUT = 120
PROMPT = (
    "Luot kiem tra do bot QA goi, KHONG co nguoi. CHI DOC, tuyet doi khong ghi o nao.\n"
    "spreadsheetId: {sid}\n"
    "Goi get_spreadsheet voi fields [\"sheets.properties.title\"]. Dong cuoi cung cua cau tra loi la DUNG MOT dong:\n"
    "KET_QUA: {{\"ok\": true}}  hoac  KET_QUA: {{\"ok\": false, \"loi\": \"<ly do ngan, vd connector chua xac thuc>\"}}"
)


def kiem_tra(sid: str, chay_claude=subprocess.run) -> str:
    from . import bot_chay_claude, bot_hoi_dap, plan_tuan_ghi

    try:
        p = chay_claude(plan_tuan_ghi.lenh(max_turns="3"), input=PROMPT.format(sid=sid), capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=TIMEOUT, env=bot_chay_claude.moi_truong())
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"không chạy được Claude: {exc}"
    tra_loi = bot_hoi_dap.doc_tra_loi(p.stdout or "")
    kq = KET_QUA_RE.findall(tra_loi)
    try:
        d = json.loads(kq[-1]) if kq else {}
    except ValueError:
        d = {}
    if d.get("ok"):
        return ""
    return d.get("loi") or (tra_loi[-200:] if tra_loi else f"Claude thoát mã {p.returncode}")
