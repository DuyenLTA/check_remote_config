"""Meta cua luot chia: moi thu helper can de chay dung nhu leader ma KHONG tu doc / tai gi them.

Helper khong duoc doc baseline Firebase (doc baseline go sach `testvsl`, xoa key leader dang giu), khong duoc tai
lai bo TC (sheet co the doi giua luot -> hai may cham theo hai ban khac nhau), khong duoc doan thu muc out cua leader.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from . import ad_units
from .models import RcBaseline
from .rc_firebase_app import WRITE_MODE

CO_CHIA = ("chuoi", "khong_chuoi", "no_walk", "full_walk", "no_dex_check", "co_build_dev", "no_actions", "dien_rong")


def chep_bo_tc(tc: str, thu_muc: Path) -> str:
    """Chep file bo TC vao thu muc luot, tra duong dan tuyet doi cua ban chep. Khong phai file (link, rong) -> giu
    nguyen. File dung chung `out/tc-<id>.xlsx` co the bi lenh khac tai lai giua luot; duong dan tuong doi lai tro
    ve thu muc khac o may helper."""
    if not tc or not Path(tc).is_file():
        return tc
    dich = Path(thu_muc) / "tc" / Path(tc).name
    dich.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(tc, dich)
    return str(dich.resolve())


def dung_meta(args, baseline, tc_info, bo_qua, phien_ban: dict, thu_muc: Path) -> dict:
    """Meta ghi vao queue.json. `thu_muc` = thu muc luot (cho ban chep bo TC)."""
    fb = dict(baseline.firebase or {})
    tc = getattr(args, "tc", "")
    return {
        "package": baseline.package, "serial": baseline.serial, "tc": chep_bo_tc(tc, thu_muc), "tc_nguon": tc,
        "tab": getattr(args, "tab", ""), "sdk": (tc_info or {}).get("sdk", ""), "bo_qua": sorted(bo_qua),
        "co": {c: bool(getattr(args, c, False)) for c in CO_CHIA},
        "out_dir": str(Path(getattr(args, "out_dir", None) or ".").resolve()),
        "ad_units": dict(ad_units._SHEET.get(baseline.package, {})),
        # Baseline sach cua leader (doc luc dau luot, truoc khi gan key nao): helper dung lai, khong doc Firebase.
        "firebase": fb, "rc_project": fb.get("project", ""), "rc_app_id": getattr(baseline, "app_id", ""),
        "rc_configs": dict(baseline.configs), **phien_ban,
    }


def baseline_tu_meta(meta: dict, serial: str, package: str) -> RcBaseline | None:
    """RcBaseline ban release cua helper dung tu meta; None neu luot khong phai ban release (doc may nhu thuong)."""
    fb = meta.get("firebase")
    if not isinstance(fb, dict) or not fb.get("project"):
        return None
    return RcBaseline(package=package, serial=serial, app_id=meta.get("rc_app_id") or fb.get("app_id", ""),
                      activate_name="", settings_name="", activate_raw="", settings_raw="",
                      configs=dict(meta.get("rc_configs") or {}), write_mode=WRITE_MODE, firebase=dict(fb))
