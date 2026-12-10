"""Case cua tab tool khong tu chay duoc (khong co cap key=value RC) van phai len report, cho cham tay.

Truoc day chay ca tab chi truyen case chay duoc vao `--case`, case con lai bien mat khoi report ma khong ai biet
(AIP886 2.9.0 10/12/2026: tab "TC SDK 3.7.2" 120 case, report chi co 54 - 46 case SDKNG + 20 case AH khong chay).
Lượt chay ca tab (moi case chay duoc cua tab deu trong `--case`) thi them record NEEDS_HUMAN cho tung case con lai
cua tab do: report dem dung tong so case, lượt chi xong khi cac case nay da cham tay (rc-check.md muc 5b).
"""

from __future__ import annotations

from .bo_case_thieu_cong_thuc import record_bo_qua

LY_DO = "tool không tự chạy được case này (không có cặp key=value Remote Config trong Test Data) — đo tay theo 5b"


def tab_chay_ca(rows: list[dict], case_arg: str) -> set[str]:
    """Cac tab ma `--case` phu het moi case tool chay duoc cua tab (= lượt chay ca tab)."""
    chon = {k.strip() for k in (case_arg or "").split(",") if k.strip()}
    chon |= {k.split("#")[-1] for k in chon}
    ra = set()
    for tab in {r.get("tab") for r in rows}:
        chay_duoc = [r for r in rows if r.get("tab") == tab and r.get("runnable")]
        if chay_duoc and all(r["key"] in chon or str(r.get("n")) in chon for r in chay_duoc):
            ra.add(tab)
    return ra


def bo_sung(rows: list[dict], case_arg: str, da_co: set[str]) -> list[dict]:
    """Record NEEDS_HUMAN cho case khong tu chay duoc cua tab chay ca, chua co ket qua trong `da_co`."""
    tabs = tab_chay_ca(rows, case_arg)
    ra = []
    for r in rows:
        if r.get("tab") in tabs and not r.get("runnable") and r["key"] not in da_co:
            ly_do = f"{LY_DO}: {r.get('needs_human')}" if r.get("needs_human") else LY_DO
            chosen = {"expects": r.get("expects") or (), "precondition": r.get("precondition") or ""}
            ra.append(record_bo_qua(r["key"], r, chosen, ly_do))
    return ra
