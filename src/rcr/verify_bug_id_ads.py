"""Verify bug ID ads lech sheet "Check thong so KT" (case `ID-ADS-NN`) bang code.

Luot verify chi chay lai buoc check ID ads (audit-fanout capture) tren build moi; bot doc trang audit moi
(bug_id_ads_lech_sheet.doc) roi so ID / vi tri ghi trong bug voi cac dong con lech:
  - ID hoac vi tri cua bug van CHAC CHAN lech (ID ngoai sheet, thieu trong build, sheet trong ma build co, khac) -> FAIL.
  - Vi tri cua bug chi con o loai "co trong build, chua thay app dung" -> khong ket luan (luot capture co the chua
    toi man), giu Reviewing cho QA xem.
  - Khong con dong nao cua bug -> PASS.
  - Khong co trang audit moi (audit hong / chua chay) hoac bug khong ghi ID / vi tri nao -> khong ket luan.
So `ID-ADS-NN` chi la thu tu trong menu cua luot cu, khong on dinh giua cac luot -> so theo noi dung bug, khong theo so.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import bug_id_ads_lech_sheet as lech

# Ma slot cua ad unit (phan sau "/"): bug co the ghi day du `ca-app-pub-x/123…` hoac rut gon `…/123…`.
_SLOT = re.compile(r"/(\d{6,})\b")
# Danh sach vi tri trong `thuc_te` do bug_id_ads_lech_sheet.nhap_bug soan.
_VI_TRI = re.compile(r"(?:Vị trí|Có trong APK nhưng app không load):\s*(.+)")
LY_DO_KHONG_AUDIT = "không có kết quả check ID ads mới của lượt này"


def _slot(id_ads: str) -> str:
    m = _SLOT.search(id_ads or "")
    return m.group(1) if m else ""


def dau_hieu(bug: dict) -> tuple[set[str], set[str]]:
    """(ma slot ID, vi tri) ma bug neu ra."""
    chu = "\n".join(str(bug.get(k) or "") for k in ("tieu_de", "thuc_te", "expected"))
    vi_tri: set[str] = set()
    for m in _VI_TRI.finditer(str(bug.get("thuc_te") or "")):
        vi_tri |= {x.strip() for x in m.group(1).split(",") if x.strip()}
    return set(_SLOT.findall(chu)), vi_tri


def ket(bug: dict, d: dict, co_audit: bool) -> tuple[str | None, str]:
    """-> (PASS | FAIL | None, cau thuc te tieng Viet)."""
    if not co_audit:
        return None, LY_DO_KHONG_AUDIT
    slots, vi_tri = dau_hieu(bug)
    if not slots and not vi_tri:
        return None, "bug không ghi ID / vị trí nào để đối chiếu — cần verify tay"
    chac = [x for x in d.get("lech") or [] if x["loai"] != lech.CO_MA_KHONG_DUNG]
    con_slot = {_slot(i): i for i in d.get("thua") or []} | {_slot(x["value"]): x["value"] for x in chac}
    con = sorted({con_slot[s] for s in slots if s in con_slot} | {x["label"] for x in chac if x["label"] in vi_tri})
    if con:
        return "FAIL", "Vẫn lệch sheet thông số KT: " + ", ".join(con[:lech.TOI_DA_DONG])
    chua = sorted({x["label"] for x in d.get("lech") or [] if x["loai"] == lech.CO_MA_KHONG_DUNG and x["label"] in vi_tri})
    if chua:
        return None, "Lượt check chưa thấy app dùng: " + ", ".join(chua) + " — cần xem tay"
    return "PASS", "Check lại ID ads trên build mới: ID / vị trí của bug không còn lệch sheet thông số KT"


def gan_ket(kq: dict, verify: list[dict], package: str, tu_luc: float, out: Path | None = None) -> dict:
    """Ghi verdict tung case ID-ADS vao kq["cases"] (thay verdict model tra ve neu co). None -> NEEDS_HUMAN
    (bot giu Reviewing)."""
    d = lech.doc(package, tu_luc=tu_luc, out=out)
    co_audit = bool(d.get("tong_muc")) or bool(d.get("lech")) or bool(d.get("thua"))
    ds = {c.get("case"): c for c in kq.get("cases") or []}
    for u in verify:
        vd, thuc_te = ket(u.get("bug") or {}, d, co_audit)
        ds[u["case"]] = {"case": u["case"], "verdict": vd or "NEEDS_HUMAN", "thuc_te": thuc_te}
    return {**kq, "cases": list(ds.values())}
