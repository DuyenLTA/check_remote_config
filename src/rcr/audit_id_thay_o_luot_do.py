"""Gop log luot do (checklist / do tay) vao so "chua kiem duoc" cua check ID ads.

VI SAO: audit ID ads chi dua vao log luot quet cua chinh no. Dong sheet ma build co ID nhung luot quet chua toi man
load ID do -> "chua kiem duoc" (AIP931 1.3.0, 15/12/2026: muc "4. ID ads resume" 0/6 trong khi 503_inter
…/9919081916 load ro o luot do tay). Luot checklist / do tay cung build thuong da toi cac man do: app ban event
Firebase `track_ad_request` (`adunitid`) / `ad_load` / `ad_show` (`ad_unit_id`) co ID day du -> dong nao co ID
xuat hien o day thi chuyen sang khop. Request dung unit la du (no fill van tinh khop, luat 19/11).
Module thuan: chi doc file.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

# Cung nhom voi artifact_report_builder / bug_id_ads_lech_sheet: luot quet chua toi, chua chung minh sai.
LOAI_CHUA_KIEM = ("có trong build, chưa thấy app dùng", "chưa thấy trong log", "APK không kiểm được (ID nạp lúc chạy)")
_EVENT_AD = re.compile(r"name=(?:track_ad_request|ad_load|ad_show)\b")
_ID = re.compile(r"ca-app-pub-\d+/\d+")


def id_trong_log(files) -> set[str]:
    """ID ad day du tren dong FA "Logging event" cua event ad (request/load/show) trong cac file log."""
    ids: set[str] = set()
    for f in files:
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for dong in fh:
                    if _EVENT_AD.search(dong):
                        ids.update(_ID.findall(dong))
        except OSError:
            continue
    return ids


def _cung_audit(tt: dict, tri: dict) -> bool:
    # Triage va trang audit sinh cung mot lan chay; khac ngay (UTC) la triage cua lan audit khac -> khong ghep.
    return bool(tt.get("luc")) and str(tri.get("audited_at") or "")[:10] == str(tt["luc"])[:10]


def gop(tt: dict | None, triage: Path, logs) -> dict | None:
    """tt (audit_tom_tat.doc/tim) + triage.json + log luot do -> tt moi: dong chua kiem co ID load trong log thanh
    khop, ghi `da_thay_o_luot_do` ["label id", ...]. Da gop roi (co key) thi giu nguyen de chay lai khong cong don."""
    if not tt or "da_thay_o_luot_do" in tt:
        return tt
    try:
        tri = json.loads(Path(triage).read_text("utf-8"))
    except (OSError, ValueError):
        return tt
    if not _cung_audit(tt, tri):
        return tt
    nhom = tri.get("triage") or {}
    dong = [d for loai in LOAI_CHUA_KIEM for d in nhom.get(loai) or [] if isinstance(d, dict)]
    if not dong:
        return tt
    thay = id_trong_log(logs)
    chuyen = [d for d in dong if str(d.get("value") or "") in thay]
    if not chuyen:
        return {**tt, "da_thay_o_luot_do": []}
    n = len(chuyen)
    chua, lech = tt.get("chua_kiem") or 0, tt["lech"]
    # Trang cu khong co the "chua kiem" (dem chung vao lech) -> tru vao lech.
    tru_chua = min(n, chua)
    return {**tt, "khop": tt["khop"] + n, "chua_kiem": chua - tru_chua, "lech": max(0, lech - (n - tru_chua)),
            "da_thay_o_luot_do": [f"{d.get('label') or '(cặp normal)'} {d.get('value')}" for d in chuyen]}


def log_luot(thu_muc: Path, package: str, ngay: date) -> list[Path]:
    """Log cua luot checklist (`log-*.txt`) + log do tay cung package cung ngay o `<out>/scratch-YYMMDD/<pkg>-*/`."""
    thu_muc = Path(thu_muc)
    files = sorted(thu_muc.glob("log-*.txt"))
    scratch = thu_muc.parent / f"scratch-{ngay.strftime('%y%m%d')}"
    if package and scratch.is_dir():
        for d in sorted(scratch.glob(f"{package}-*")):
            if d.is_dir():
                files += sorted(f for f in d.rglob("log*.txt") if f.is_file())
    return files
