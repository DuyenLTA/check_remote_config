"""rcr-kinh-nghiem gom [--ngay 7] [--json] [--out-dir out]: in so do tuan + mau lap tu so tin hieu.

Khong goi Claude, khong Discord: chu bot chay thu de xem du lieu that ra gi truoc khi bat vong tuan.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .tin_hieu_so_do_tuan import NGAY_GIAY, bang, chia_tuan, so_do
from .tin_hieu_tong_hop import doc_co_hong, gom_mau


def tinh(out: Path, ngay: int, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    dong, hong = doc_co_hong(out, now - 2 * ngay * NGAY_GIAY, now)
    nay, truoc = chia_tuan(dong, now, ngay)
    return {"ngay": ngay, "dong_hong": hong, "tuan_nay": so_do(nay), "tuan_truoc": so_do(truoc),
            "bang": bang(nay, truoc), "mau": gom_mau(nay)}


def _in_mau(mau: list[dict]) -> str:
    if not mau:
        return "Không có mẫu lặp nào (cần >= 2 lượt khác nhau)."
    ra = []
    for m in mau:
        vd = m["vi_du"][0] if m["vi_du"] else {}
        ra.append(f"{m['id']} [{m['loai']}] x{m['so_lan']} / {m['so_luot']} lượt: {m['khoa']}"
                  f"  (vd: {vd.get('ma', '')} {vd.get('version', '')} {vd.get('case', '')})")
    return "\n".join(ra)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rcr-kinh-nghiem", description=__doc__.split("\n\n")[0])
    p.add_argument("lenh", choices=["gom"])
    p.add_argument("--ngay", type=int, default=7, help="do dai 1 tuan (ngay)")
    p.add_argument("--json", action="store_true", help="in JSON thay vi bang chu")
    p.add_argument("--out-dir", default="out")
    a = p.parse_args(argv)
    for luong in (sys.stdout, sys.stderr):     # console Windows cp1252 khong in duoc tieng Viet
        if hasattr(luong, "reconfigure"):
            luong.reconfigure(encoding="utf-8")
    if a.ngay < 1:
        p.error("--ngay phai >= 1")
    kq = tinh(Path(a.out_dir), a.ngay)
    if a.json:
        print(json.dumps(kq, ensure_ascii=False))
        return 0
    if kq["dong_hong"]:
        print(f"(bỏ {kq['dong_hong']} dòng hỏng)", file=sys.stderr)
    print(kq["bang"])
    print()
    print(_in_mau(kq["mau"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
