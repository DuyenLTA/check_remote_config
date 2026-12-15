"""rcr-update-plan [--dry-run] [--ngay YYYY-MM-DD] [--out-dir out]: dong bo order (dev) -> plan tuan (QA).

--dry-run: doc ca hai sheet, in cac thao tac se lam (van ban + JSON), KHONG ghi gi. Chi goi Claude (tool DOC) khi sheet
order rieng tu khong tai duoc xlsx an danh.
Khong co --dry-run: dong bo that (can RC_PLAN_TUAN_SHEET, RC_PLAN_TUAN_GHI != 0, may dang nhap Claude co Google Sheets).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

from . import bot_update_plan, plan_order_dong_bo as dbo
from .models import RcError


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rcr-update-plan", description=__doc__.split("\n\n")[0])
    p.add_argument("--dry-run", action="store_true", help="chi in thao tac, khong goi Claude, khong ghi sheet")
    p.add_argument("--ngay", help="gia lap hom nay (YYYY-MM-DD)")
    p.add_argument("--out-dir", default="out")
    a = p.parse_args(argv)
    for luong in (sys.stdout, sys.stderr):     # console Windows cp1252 khong in duoc tieng Viet
        if hasattr(luong, "reconfigure"):
            luong.reconfigure(encoding="utf-8")
    try:
        ngay = dt.date.fromisoformat(a.ngay) if a.ngay else None
    except ValueError:
        p.error("--ngay phai dang YYYY-MM-DD")
    try:
        kh = dbo.ke_hoach(a.out_dir, ngay) if a.dry_run else dbo.dong_bo(a.out_dir, ngay)
    except RcError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    print(("[dry-run] " if a.dry_run else "") + bot_update_plan.tom_tat(kh, a.dry_run))
    if a.dry_run:
        print(json.dumps({k: v for k, v in kh.items() if k != "sheet_id"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
