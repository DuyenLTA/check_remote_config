"""Hang don vi case dung chung giua leader va may helper cua mot luot chia.

Thu muc luot: queue.json (trang thai), queue.lock (khoa ngan khi doc-sua-ghi), leader.lock (leader giu suot luot),
unit-<id>.lock (nguoi dang chay don vi giu suot don vi), dung-<serial> (co nha may).
Song/chet do bang khoa OS: tien trinh chet -> OS nha khoa -> don vi `chay` co khoa trong = chu bo, thu hoi duoc.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Callable

from .bot_hang_doi import _khoa_file, _mo_khoa_file, cho_khoa
from .luot_file import ghi_nguyen_tu

HAN_KHOA_S = 30.0
_LEADER_FD: dict[str, int] = {}     # leader giu fd suot luot; dong fd (hay chet) la nha


def _hang(d: Path) -> Path:
    return Path(d) / "queue.json"


def _doc(d: Path) -> dict:
    return json.loads(_hang(d).read_text(encoding="utf-8"))


def _ghi(d: Path, data: dict) -> None:
    ghi_nguyen_tu(_hang(d), json.dumps(data, ensure_ascii=False, indent=1))


def tao(goc: Path, meta: dict, don_vi: list[list[str]], giu_rc: list[bool]) -> Path:
    """Tao thu muc luot `goc`, ghi queue.json va giu leader.lock. Tra duong dan queue.json."""
    if len(don_vi) != len(giu_rc):
        raise ValueError("don_vi va giu_rc phai cung do dai")
    goc = Path(goc)
    goc.mkdir(parents=True, exist_ok=True)
    fd = os.open(goc / "leader.lock", os.O_RDWR | os.O_CREAT)
    if not _khoa_file(fd):
        os.close(fd)
        raise BlockingIOError(f"luot chia {goc.name} da co leader")
    _LEADER_FD[str(goc)] = fd
    _ghi(goc, {"meta": meta, "don_vi": [
        {"id": i, "keys": list(k), "giu_rc": bool(g), "trang_thai": "cho", "serial": "", "luc": 0.0}
        for i, (k, g) in enumerate(zip(don_vi, giu_rc))]})
    return _hang(goc)


def nha_leader(d: Path) -> None:
    """Leader xong luot: nha leader.lock (helper thay con_song False va thoat)."""
    fd = _LEADER_FD.pop(str(Path(d)), None)
    if fd is not None:
        try:
            _mo_khoa_file(fd)
        finally:
            os.close(fd)


def con_song(d: Path) -> bool:
    """Leader con giu leader.lock?"""
    fd = os.open(Path(d) / "leader.lock", os.O_RDWR | os.O_CREAT)
    try:
        if _khoa_file(fd):
            _mo_khoa_file(fd)
            return False
        return True
    finally:
        os.close(fd)


class KhoaDonVi:
    """Giu unit-<id>.lock tu luc `lay` toi khi thoat `with` / goi nha()."""

    def __init__(self, fd: int):
        self._fd: int | None = fd

    def nha(self) -> None:
        if self._fd is not None:
            try:
                _mo_khoa_file(self._fd)
            finally:
                os.close(self._fd)
                self._fd = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.nha()


def _thu_hoi_chu_bo(d: Path, data: dict) -> None:
    """Don vi `chay` ma khoa don vi dang trong = nguoi giu da chet -> ve `cho`."""
    for u in data["don_vi"]:
        if u["trang_thai"] != "chay":
            continue
        fd = os.open(Path(d) / f"unit-{u['id']}.lock", os.O_RDWR | os.O_CREAT)
        try:
            if _khoa_file(fd):
                _mo_khoa_file(fd)
                u.update(trang_thai="cho", serial="")
        finally:
            os.close(fd)


def lay(d: Path, serial: str, loc: Callable[[dict], bool] | None = None) -> dict | None:
    """Lay don vi `cho` dau tien (qua `loc` neu co). Tra don vi kem khoa `khoa` (KhoaDonVi, caller giu bang `with`);
    het viec -> None."""
    d = Path(d)
    with cho_khoa(d / "queue.lock", HAN_KHOA_S):
        data = _doc(d)
        _thu_hoi_chu_bo(d, data)
        for chon in (u for u in data["don_vi"] if u["trang_thai"] == "cho" and (loc is None or loc(dict(u)))):
            fd = os.open(d / f"unit-{chon['id']}.lock", os.O_RDWR | os.O_CREAT)
            if not _khoa_file(fd):  # `cho` ma khoa dang ban (vua thu hoi / nguoi khac xen vao): thu don vi ke tiep
                os.close(fd)
                continue
            try:
                chon.update(trang_thai="chay", serial=serial, luc=time.time())
                _ghi(d, data)
            except BaseException:   # ghi hong: khong duoc de fd (va khoa don vi) ro ri
                try:
                    _mo_khoa_file(fd)
                finally:
                    os.close(fd)
                raise
            return {**chon, "khoa": KhoaDonVi(fd)}
        _ghi(d, data)               # khong don vi nao lay duoc (het viec / dang ban): luu phan thu hoi
        return None


def hoan_thanh(d: Path, don_vi: dict) -> None:
    """Danh dau xong ROI moi nha khoa don vi. Nguoc thu tu thi giua hai buoc tien trinh khac thay don vi `chay` ma
    khoa trong -> tuong nguoi giu da chet, thu hoi va chay lai lan nua (mot case chay hai may)."""
    try:
        xong(d, don_vi["id"])
    finally:
        don_vi["khoa"].nha()


def xong(d: Path, don_vi_id: int) -> None:
    """Chi goi khi VAN dang giu khoa don vi - dung `hoan_thanh`."""
    d = Path(d)
    with cho_khoa(d / "queue.lock", HAN_KHOA_S):
        data = _doc(d)
        for u in data["don_vi"]:
            if u["id"] == don_vi_id:
                u["trang_thai"] = "xong"
        _ghi(d, data)


def co_don_vi_dang_giu(d: Path) -> bool:
    """Con don vi `chay` ma nguoi giu van song (khoa don vi dang bi giu)? Helper co the dang chay du leader da chet."""
    d = Path(d)
    data = None
    for _ in range(5):
        try:
            data = _doc(d)
            break
        except (OSError, ValueError):
            time.sleep(0.1)         # queue.json duoc os.replace: tren Windows doc trung luc thay co the loi thoang qua
    if data is None:
        return False
    for u in data.get("don_vi") or []:
        if u.get("trang_thai") != "chay":
            continue
        fd = os.open(d / f"unit-{u['id']}.lock", os.O_RDWR | os.O_CREAT)
        try:
            if _khoa_file(fd):
                _mo_khoa_file(fd)
            else:
                return True
        finally:
            os.close(fd)
    return False


def tien_do(d: Path) -> dict:
    d = Path(d)
    with cho_khoa(d / "queue.lock", HAN_KHOA_S):
        data = _doc(d)
    chay: dict[str, int] = {}
    for u in data["don_vi"]:
        if u["trang_thai"] == "chay":
            chay[u["serial"]] = chay.get(u["serial"], 0) + 1
    dem = lambda tt: sum(1 for u in data["don_vi"] if u["trang_thai"] == tt)  # noqa: E731
    return {"tong": len(data["don_vi"]), "xong": dem("xong"), "chay": chay, "cho": dem("cho")}


def dat_dung(d: Path, serial: str) -> None:
    """Xin helper `serial` nha may sau don vi dang chay (bot co job khac cho may)."""
    (Path(d) / f"dung-{serial}").write_text(str(time.time()), encoding="utf-8")


def xoa_dung(d: Path, serial: str) -> None:
    """Helper vua vao: co nha may cua lan vao truoc (cung may, cung luot) khong con ap dung cho lan nay."""
    (Path(d) / f"dung-{serial}").unlink(missing_ok=True)


def bi_dung(d: Path, serial: str) -> bool:
    return (Path(d) / f"dung-{serial}").exists()
