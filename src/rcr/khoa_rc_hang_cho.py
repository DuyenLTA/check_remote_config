"""Xep hang cong bang cho khoa RC: ai bat dau cho truoc thi vao truoc.

Khoa file cua he dieu hanh khong co thu tu: may vua nha khoa quay lai xin ngay (case ke tiep) luon nhanh hon may dang
cho (thu lai moi NHIP_S) -> may kia doi khoa ca chuc phut (do 14/12/2026: Pixel dung khong ~6 phut trong luot 15 case).

Moi tien trinh dang cho tao mot ve `.rc-<pkg>.cho-<ns>-<pid>` va GIU khoa OS tren chinh file ve. Ve nao con khoa la
nguoi cho con song; ve khong ai giu (tien trinh chet) thi bo qua va don. Chi duoc lay khoa RC khi khong con ve song
nao nhieu tuoi hon ve cua minh.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from .bot_hang_doi import _khoa_file, _mo_khoa_file


def _ten_ve(package: str) -> str:
    return f".rc-{package}.cho-{time.time_ns():020d}-{os.getpid()}"


def _ve_con_song(path: Path) -> bool:
    """Thu khoa ve cua nguoi khac: khoa duoc = nguoi do da chet -> don ve, tra False."""
    try:
        fd = os.open(path, os.O_RDWR)
    except OSError:
        return False
    try:
        if not _khoa_file(fd):
            return True
        _mo_khoa_file(fd)
    finally:
        os.close(fd)
    try:
        path.unlink()
    except OSError:
        pass
    return False


def co_nguoi_cho_truoc(out: Path, package: str, ve_minh: str) -> bool:
    for p in Path(out).glob(f".rc-{package}.cho-*"):
        if p.name < ve_minh and _ve_con_song(p):
            return True
    return False


class VeCho:
    """Ve xep hang cua tien trinh nay; `with` de chac chan go ve ca khi loi / het han."""

    def __init__(self, out: Path, package: str):
        self.out, self.package = Path(out), package
        self.ten = _ten_ve(package)
        self.path = self.out / self.ten
        self.fd: int | None = None

    def __enter__(self) -> "VeCho":
        self.out.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT)
        _khoa_file(self.fd)
        return self

    def den_luot(self) -> bool:
        return not co_nguoi_cho_truoc(self.out, self.package, self.ten)

    def __exit__(self, *_):
        if self.fd is not None:
            try:
                _mo_khoa_file(self.fd)
            finally:
                os.close(self.fd)
                self.fd = None
        try:
            self.path.unlink()
        except OSError:
            pass
