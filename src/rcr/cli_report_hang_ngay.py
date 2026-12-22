"""rcr-report-hang-ngay [--dry-run] [--ngay YYYY-MM-DD] [--out-dir out]: viet report cuoi ngay vao bang
"Công việc hàng ngày" cua plan tuan (app Android do Duyen phu trach, trang thai Released / Testing / Fixing).

--dry-run: doc plan + dem bug Jira, in cac o SE ghi, KHONG goi Claude, KHONG ghi sheet, KHONG gui Discord.
Khong co --dry-run: ghi that (can RC_PLAN_TUAN_SHEET, RC_PLAN_TUAN_GHI != 0, may dang nhap Claude co Google Sheets);
khong gui Discord (tin bao la viec cua bot luc 22:00).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

from . import plan_tuan_ghi, report_hang_ngay as report
from .models import RcError


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rcr-report-hang-ngay", description=__doc__.split("\n\n")[0])
    p.add_argument("--dry-run", action="store_true", help="chi in cac o se ghi, khong ghi sheet")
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
    if not a.dry_run and not plan_tuan_ghi.bat():
        print("Lỗi: chưa cấu hình RC_PLAN_TUAN_SHEET hoặc RC_PLAN_TUAN_GHI=0", file=sys.stderr)
        return 1
    try:
        kh = report.chay(a.out_dir, ngay, dry_run=a.dry_run)
    except RcError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    print(("[dry-run] " if a.dry_run else "") + report.tom_tat(kh, a.dry_run))
    if a.dry_run:
        print(json.dumps(kh, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
