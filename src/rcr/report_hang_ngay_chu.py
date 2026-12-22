"""Chu o cua bang "Công việc hàng ngày" theo trang thai dong plan tuan (user chot 22/12/2026).

  Released -> "test v2.4.0(25) release"
  Testing  -> "test v2.4.0(25) doing"
  Fixing   -> "test v2.4.0(25) còn bug H/Hi/M/L"   (Highest/High/Medium/Low)
Trang thai khac khong co chu (bo qua). Chua biet versionCode thi ghi "v2.4.0" khong kem "(so)".
"""

from __future__ import annotations

TRANG_THAI = ("released", "testing", "fixing")


def chuan(trang_thai: str) -> str:
    return " ".join((trang_thai or "").split()).casefold()


def chu_o(trang_thai: str, version_name: str, version_code: int | None, so_bug: list[int] | None = None) -> str | None:
    tt = chuan(trang_thai)
    ver = f"v{version_name}" + (f"({version_code})" if version_code else "")
    if tt == "released":
        return f"test {ver} release"
    if tt == "testing":
        return f"test {ver} doing"
    if tt == "fixing":
        return f"test {ver} còn bug " + "/".join(str(n) for n in (so_bug or [0, 0, 0, 0]))
    return None
