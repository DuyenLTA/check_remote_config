"""Phia leader cua luot chia nhieu may: dung hang don vi, lay tung don vi cho vong case cua `run_batch`, gop record
cua may helper vao file luot cua leader. Claude van thay MOT lenh rcr-check, MOT file luot, MOT report."""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from pathlib import Path

from . import chia_luot_don_vi, chia_luot_hang, chia_luot_meta, khoa_rc, khoa_rc_cua_so, luot_file, tc_select
from .adb_parsers import AdbError

NHIP_S = 5.0                # nhip cho don vi cua helper ve
TRAN_CHO_S = 3600.0         # cho mot don vi cua helper qua tran nay thi xin helper nha may
THEM_SAU_DUNG_S = 600.0     # sau khi xin dung ma van khong ve: bo cuoc, luot ket thuc voi cac case da co
TOI_THIEU_MAC_DINH = 6


def dang_bat() -> bool:
    return os.environ.get("RCR_CHIA_LUOT", "").strip() == "1"


def _toi_thieu() -> int:
    try:
        return int(os.environ.get("RCR_CHIA_LUOT_TOI_THIEU", TOI_THIEU_MAC_DINH))
    except ValueError:
        return TOI_THIEU_MAC_DINH


def _thu_muc_goc() -> Path:
    return khoa_rc.OUT / "chia-luot"


def _key_an_toan(runnable: dict, wanted: str) -> str:
    try:
        return tc_select.pick(runnable, wanted)
    except Exception:       # noqa: BLE001 - go sai: de vong chay bao loi nhu cu
        return wanted


async def _phien_ban_app(client, serial: str, package: str) -> dict:
    """versionName / versionCode ban dang cai tren may leader: helper phai cai dung ban nay."""
    try:
        info, _, _ = await client.shell(serial, "dumpsys", "package", package)
    except AdbError:
        return {"versionName": "", "versionCode": ""}
    ten = re.search(r"versionName=(\S+)", info)
    ma = re.search(r"versionCode=(\d+)", info)
    return {"versionName": ten.group(1) if ten else "", "versionCode": ma.group(1) if ma else ""}


async def mo(args, runnable, tc_info, baseline, bo_qua, log_fn, client=None) -> "NguonChia | None":
    """Mo luot chia, hoac None neu khong nen chia (co tat, la helper, che do dac biet, qua it case)."""
    if (not dang_bat() or getattr(args, "tro_giup", None) or getattr(args, "khung", False)
            or getattr(args, "keep", False) or getattr(args, "set", None)):
        return None
    cac_case = [k.strip() for k in (args.case or "").split(",") if k.strip()]
    # Case da co ket qua (--tiep) khong dem: chia viec khong con la vo nghia.
    chua = [k for k in cac_case if k not in bo_qua and _key_an_toan(runnable, k) not in bo_qua]
    if len(chua) < _toi_thieu():
        return None
    don_vi = chia_luot_don_vi.chia(chua, runnable)
    giu_rc = [any(k in runnable and chia_luot_don_vi.can_giu_rc_ca_case(runnable[k]) for k in u) for u in don_vi]
    serial = baseline.serial
    goc = _thu_muc_goc() / f"{baseline.package}-{serial}-{time.strftime('%H%M%S')}"
    phien_ban = {} if client is None else await _phien_ban_app(client, serial, baseline.package)
    try:
        meta = chia_luot_meta.dung_meta(args, baseline, tc_info, bo_qua, phien_ban, goc)
    except OSError as exc:       # khong chep duoc bo TC: khong chia, chay mot may nhu cu
        log_fn(f"Chia lượt: không chép được bộ TC vào thư mục lượt ({exc}) -> chạy một máy")
        return None
    # Che do chuoi leader thuc su dung (gom ca tu bat theo case 'Tiep noi'): ghi vao meta de helper khong tu quyet lai
    # theo tung don vi nho (don vi chi co 1 phan case co the khong thay case 'Tiep noi' -> helper chay khac leader).
    from .run_batch import tu_bat_chuoi
    chuoi = bool(getattr(args, "chuoi", False)) or (
        not getattr(args, "khong_chuoi", False) and tu_bat_chuoi(runnable, args.case))
    meta["co"]["chuoi"], meta["co"]["khong_chuoi"] = chuoi, not chuoi
    chia_luot_hang.tao(goc, meta, don_vi, giu_rc)
    tro = _thu_muc_goc() / f"dang-chay-{serial}.json"
    luot_file.ghi_nguyen_tu(tro, json.dumps({"dir": str(goc), "package": baseline.package, "serial": serial}))
    khoa_rc.bat(baseline.package, goc)
    log_fn(f"Chia lượt: {len(don_vi)} đơn vị / {sum(map(len, don_vi))} case, hàng chung {goc}")
    return NguonChia(goc, tro, baseline, log_fn)


class NguonChia:
    def __init__(self, thu_muc: Path, tro: Path, baseline, log_fn):
        self.dir, self._tro, self._baseline, self._log = Path(thu_muc), tro, baseline, log_fn
        self._don_vi: dict | None = None        # don vi leader dang chay
        self._giu_rc = None                     # cua so RC giu ca don vi (ban release, don vi can giu)

    async def _nha_don_vi(self) -> None:
        """Xong don vi truoc: nha RC (tra key) ROI moi danh dau xong - helper thay `xong` thi RC da sach."""
        u, self._don_vi = self._don_vi, None
        cm, self._giu_rc = self._giu_rc, None
        try:
            # Tra key hong khong duoc giet luot: key o lai so cho nguoi vao khoa sau don, don vi van xong.
            loi = await khoa_rc_cua_so.nha_cuoi_don_vi(self._baseline, cm)
            if loi:
                self._log(f"Chia lượt: {loi}")
        finally:
            if u is not None:
                await asyncio.to_thread(chia_luot_hang.hoan_thanh, self.dir, u)

    async def lay_don_vi(self) -> list[str]:
        """Don vi ke tiep cho leader; [] khi moi don vi da xong (hoac helper treo qua tran)."""
        await self._nha_don_vi()
        bat_dau, da_dung = time.monotonic(), False
        while True:
            u = await asyncio.to_thread(chia_luot_hang.lay, self.dir, self._baseline.serial)
            if u is not None:
                self._don_vi = u
                if u["giu_rc"] and self._baseline.firebase:
                    cm = khoa_rc_cua_so.giu_don_vi(self._baseline)
                    await cm.__aenter__()
                    self._giu_rc = cm
                return list(u["keys"])
            tien = await asyncio.to_thread(chia_luot_hang.tien_do, self.dir)
            if not tien["chay"] and not tien["cho"]:
                return []
            cho = time.monotonic() - bat_dau
            if cho >= TRAN_CHO_S and not da_dung:
                da_dung = True
                for serial in tien["chay"]:
                    chia_luot_hang.dat_dung(self.dir, serial)
                self._log(f"Chia lượt: chờ helper quá {TRAN_CHO_S / 60:g} phút -> xin helper nhả máy")
            if cho >= TRAN_CHO_S + THEM_SAU_DUNG_S:
                self._log("Chia lượt: helper không trả đơn vị -> bỏ đơn vị đó, case chưa có kết quả chạy lại bằng --tiep")
                return []
            await asyncio.sleep(NHIP_S)

    def record_tro_giup(self) -> list[dict]:
        """Record moi nhat cac helper da ghi (kq-<serial>.luot.json); file dang ghi do / hong -> bo lan nay."""
        ra: list[dict] = []
        for p in sorted(self.dir.glob("kq-*.luot.json")):
            try:
                ra.extend(json.loads(p.read_text(encoding="utf-8")).get("records") or [])
            except (OSError, ValueError):
                continue
        return ra

    async def dong(self) -> None:
        """Ket thuc luot (ke ca loi giua chung): tra RC, bo tro, nha leader.lock cho helper thay va thoat.
        Don vi dang do khong danh dau xong: khoa don vi nha -> nguoi khac thu hoi duoc."""
        u, self._don_vi = self._don_vi, None
        try:
            cm, self._giu_rc = self._giu_rc, None
            loi = await khoa_rc_cua_so.nha_cuoi_don_vi(self._baseline, cm)
            if loi:
                self._log(f"Chia lượt: {loi}")
        finally:
            if u is not None:
                u["khoa"].nha()
            # Nha khoa leader + tat chot RC truoc: unlink file tro co the bi PermissionError tren Windows (bot dang
            # doc file do), khong duoc de no chan viec nha khoa.
            try:
                chia_luot_hang.nha_leader(self.dir)
                khoa_rc.tat()
            finally:
                try:
                    self._tro.unlink(missing_ok=True)
                except OSError:
                    pass          # file tro mo: luot_dang_chay bo qua vi con_song False, don o lan sau


def sap_theo_case(records: list[dict], case_arg: str, runnable: dict) -> list[dict]:
    """Report cua luot chia co thu tu y het chay mot may: theo thu tu `--case`; record khong thuoc danh sach
    (case tool khong tu chay, record cu) giu o dau nhu `luot_file.gop` van de."""
    thu_tu: dict[str, int] = {}
    for i, k in enumerate(x.strip() for x in (case_arg or "").split(",") if x.strip()):
        thu_tu.setdefault(_key_an_toan(runnable, k), i)
    return sorted(records, key=lambda r: thu_tu.get(r["key"], -1))
