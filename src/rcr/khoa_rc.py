"""Khoa Remote Config theo package cho luot chia nhieu may (ban release).

Ban release doi RC bang cach gan gia tri vao dieu kien `testvsl` tren server, ma server chi co MOT bo gia tri cho
moi package -> hai may cung package khong duoc co gia tri cua minh tren server cung luc. "Cua so RC" = tu luc gan
key cua case toi luc app lay xong RC (sau pm clear + mo app); cua so giu khoa file `out/.rc-<package>.lock`, ra khoi
cua so thi tra dung key minh da gan -> server sach giua hai cua so, va nguoi sau khong thay key la.

Chi sua gia tri dieu kien `testvsl` qua `rc_firebase._sua` (gan them / go dung key cua minh): khong `dat` / `tra_het`
(hai ham do go key cua may khac), khong dong vao default hay dieu kien khac. Tien trinh chet giu key thi khoa do
OS nha, so `out/.rc-<package>.so.json` cho nguoi vao khoa sau biet key nao can don.
Trang thai theo tien trinh (moi may mot tien trinh) nen khong lan sang tien trinh khac.
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from . import rc_firebase
from .bot_hang_doi import _khoa_file, _mo_khoa_file
from .khoa_rc_cho_app_lay_rc import cho_app_lay_rc  # noqa: F401 - case_run goi qua khoa_rc
from .luot_file import ghi_nguyen_tu

OUT = Path(__file__).resolve().parents[2] / "out"
HAN_KHOA_S = 3600.0        # may kia chay mot case dai van xong trong gio nay; qua han thi bao loi chu khong treo mai
NHIP_S = 0.2
DK = rc_firebase.DIEU_KIEN
log = logging.getLogger(__name__)


class _TrangThai:
    def __init__(self) -> None:
        self.package: str | None = None
        self.dir_chia: Path | None = None
        self.reset_cua_so()

    def reset_cua_so(self) -> None:
        self.fd: int | None = None
        self.project: str | None = None    # project RC cua cua so dang mo (de `tat` / `nha_het` tra key)
        self.sau = 0                       # so lan vao long nhau (cua so case + giu_don_vi)
        self.so_case = False               # cua so cua case hien tai dang mo
        self.keys: set[str] = set()        # key minh dang gan tren server
        self.anh: dict[str, dict] = {}     # project -> gia tri server luc app lay RC


_st = _TrangThai()


def bat(package: str, dir_chia: Path) -> None:
    """Vao che do chia: tu day RC release di qua khoa package."""
    _st.package, _st.dir_chia = package, Path(dir_chia)
    _st.reset_cua_so()


def tat() -> None:
    """Het che do chia. Con giu khoa / key (cua so ro ri, loi giua chung) thi tra key + nha khoa truoc, khong de
    may khac cho toi het han khoa."""
    try:
        loi = nha_het()
        if loi:
            log.warning("tat chia luot: %s", loi)
    finally:
        _st.package = _st.dir_chia = None
        _st.reset_cua_so()


def dang_chia() -> bool:
    return _st.package is not None


def _so() -> Path:
    return OUT / f".rc-{_st.package}.so.json"


def _ghi_so(project: str, keys: set[str]) -> None:
    ghi_nguyen_tu(_so(), json.dumps({"project": project, "pid": os.getpid(), "keys": sorted(keys)}))


def _don_so_mo_coi() -> None:
    """Dang giu khoa ma so con key = nguoi giu truoc chet giua cua so -> go giup, server moi sach."""
    try:
        so = json.loads(_so().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if so.get("keys") and so.get("project"):
        rc_firebase.tra(so["project"], so["keys"])
    _so().unlink(missing_ok=True)


def _nha_khoa() -> None:
    # Nha khoa ma key chua tra duoc thi key nam lai trong so cho nguoi vao khoa sau don; ghi nho trong bo nho se
    # khien lan dat sau go nham key cung ten cua may khac.
    fd, _st.fd, _st.sau, _st.project, _st.keys = _st.fd, None, 0, None, set()
    if fd is not None:
        try:
            _mo_khoa_file(fd)
        finally:
            os.close(fd)


def _vao(project: str) -> None:
    if _st.sau > 0:                        # da giu (cua so case long trong giu_don_vi): khong cho lai khoa cua minh
        _st.sau += 1
        return
    path = OUT / f".rc-{_st.package}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT)
    han = time.monotonic() + HAN_KHOA_S
    from .khoa_rc_hang_cho import VeCho
    with VeCho(OUT, _st.package) as ve:     # ai cho truoc vao truoc: may vua nha khoa khong gianh lai ngay duoc
        while not (ve.den_luot() and _khoa_file(fd)):
            if time.monotonic() >= han:
                os.close(fd)
                raise TimeoutError(f"het {HAN_KHOA_S:g}s cho khoa RC {_st.package}")
            time.sleep(NHIP_S)
    _st.fd, _st.sau, _st.project = fd, 1, project
    try:
        _don_so_mo_coi()
    except BaseException:
        _nha_khoa()
        raise


def _don(project: str) -> None:
    """Tra key cua minh (neu con) roi xoa so. Khong co key = khong co gi de don, khong dung vao so cua nguoi khac."""
    if not _st.keys or _st.fd is None:     # khong giu khoa thi khong duoc dong vao server: de key trong so
        return
    rc_firebase.tra(project, sorted(_st.keys))
    _st.keys = set()
    try:
        if json.loads(_so().read_text(encoding="utf-8")).get("pid") == os.getpid():
            _so().unlink(missing_ok=True)
    except (OSError, ValueError):
        pass


def _ra(project: str) -> None:
    if _st.sau <= 0:
        return
    _st.sau -= 1
    if _st.sau == 0:
        try:
            _don(project)                  # tra key that bai thi so van con de nguoi sau don
        finally:
            _nha_khoa()


def nha_het(project: str | None = None) -> str:
    """Cuoi don vi (hoac het luot): tra key cua minh, dong moi cua so con mo (ke ca cua so tu mo ma khong ai dong),
    nha khoa. Khong raise: tra key hong thi key o lai so cho nguoi vao khoa sau don, tra ve thong bao loi."""
    project = project or _st.project
    loi = ""
    try:
        if project:
            _don(project)
    except Exception as exc:    # noqa: BLE001 - van phai nha khoa, khong thi may khac cho het han
        loi = f"chưa trả được key RC {sorted(_st.keys)} ({exc}); để lại sổ cho lượt sau dọn"
    finally:
        _st.so_case = False
        _nha_khoa()
    return loi


def dat_rieng(project: str, gia_tri: dict[str, str]) -> int:
    """Thay `rc_firebase.dat` khi chia: config cua case la tron bo nen go key CU CUA MINH, giu nguyen key nguoi khac."""
    if _st.sau == 0:                       # publish ngoai cua so (vd gan lai ID inter splash): tu mo, restore se dong
        _vao(project)
        _st.so_case = True
    moi = set(gia_tri)
    cu = set(_st.keys)
    _st.keys = cu | moi                    # ghi so TRUOC publish: chet giua chung thi nguoi sau van don duoc
    _ghi_so(project, _st.keys)
    version = rc_firebase._sua(
        project, lambda t: rc_firebase.gan(rc_firebase.go(t, sorted(cu - moi), DK), gia_tri, DK), DK)
    _st.keys = moi
    _st.anh.pop(project, None)             # server doi -> anh cu het gia tri
    _ghi_so(project, moi)
    return version


def tra_cua_minh(project: str) -> None:
    """Thay `rc_firebase.tra_het` khi chia: chi go key minh gan. Khoa van giu neu dang trong giu_don_vi."""
    _don(project)
    if _st.so_case:
        _st.so_case = False
        _ra(project)


def anh_server(project: str) -> dict | None:
    """Gia tri server luc app lay RC, dung khi minh da tra key (server khi do khong con phan anh case nua)."""
    return None if _st.keys else _st.anh.get(project)


def luu_anh(project: str, configs: dict) -> None:
    if dang_chia():
        _st.anh[project] = dict(configs)
