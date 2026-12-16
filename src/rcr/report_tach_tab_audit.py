"""Tach tab "Check ID ads" cua report thanh file rieng truoc khi publish artifact.

Report HTML nhung trang audit bang `<iframe srcdoc>` de file report tu chua (mo tren may / gui kem van du). Trinh
xem artifact claude.ai khong chay duoc `srcdoc` dung cach (khung hien lai chinh report, long hai lan tab "Check ID
ads"), va server artifact ghi ro trang con phai la file rieng nap bang `<iframe src>`. Nen luc publish (khong phai
luc sinh report): tach noi dung srcdoc ra `audit.html`, thay bang `src="audit.html"`, publish ca hai file.
"""

from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

TEN_TRANG = "audit.html"
# Khung do report_tab_audit sinh: class rt-frame, srcdoc la thuoc tinh cuoi (gia tri da escape, khong chua dau ").
_KHUNG = re.compile(r'(<iframe class="rt-frame"[^>]*?)\s+srcdoc="([^"]*)"')


def tach(file: Path, thu_muc: Path) -> list[Path]:
    """Ghi `index.html` (+ `audit.html` neu report co tab audit nhung) vao `thu_muc`; tra ve danh sach file can publish."""
    file, thu_muc = Path(file), Path(thu_muc)
    thu_muc.mkdir(parents=True, exist_ok=True)
    noi_dung = file.read_text("utf-8", errors="replace")
    m = _KHUNG.search(noi_dung)
    index = thu_muc / "index.html"
    if not m:
        shutil.copyfile(file, index)
        return [index]
    trang = thu_muc / TEN_TRANG
    trang.write_text(html.unescape(m.group(2)), "utf-8")
    index.write_text(noi_dung[:m.start()] + f'{m.group(1)} src="{TEN_TRANG}"' + noi_dung[m.end():], "utf-8")
    return [index, trang]
