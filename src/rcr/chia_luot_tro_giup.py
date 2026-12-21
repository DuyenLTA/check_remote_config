"""May helper cua luot chia: `rcr-check --tro-giup <thu muc luot>` chay tren may RANH cung PC voi leader.

Helper khong tai gi (bo TC, bang ID ads do leader tai dau luot, ghi trong meta) nen ca luot cham cung mot ban sheet
va khong tranh ghi file tai ve. No dung lai dung vong case cua `run_batch`, chi khac nguon case: lay tung don vi tu
hang chung. Ket qua ghi `kq-<serial>.luot.json` de leader gop.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import types
from pathlib import Path

from . import (
    ad_units, chia_luot_hang, chia_luot_leader, chia_luot_meta, device_app, fo_ngon_ngu, khoa_rc, khoa_rc_cua_so,
    luot_file, precond_android, precond_guards, preflight, rc_baseline, rc_dex_keys, run_batch, tc_select,
)
from .models import RcError


def doc_meta(thu_muc: Path) -> dict:
    return json.loads((Path(thu_muc) / "queue.json").read_text(encoding="utf-8"))["meta"]


async def _tu_choi(client, serial: str, package: str, meta: dict, out_dir) -> str:
    """Ly do helper khong nen chay tren may nay ("" = chay duoc): may hong / khac ban app voi leader."""
    # Helper khong doc Firebase RC (doc baseline go key cua leader): baseline lay tu meta cua leader.
    muc = await preflight.kiem_may(client, serial, package, out_dir, doc_firebase=False)
    loi = [f"{m['ten']}: {m['chi_tiet']}" for m in muc if m["trang_thai"] == preflight.LOI]
    if loi:
        return "máy helper chưa sẵn sàng - " + "; ".join(loi)
    # Helper khoa RC theo `package` cua minh va xuat ban vao project cua leader: lech package la gan key sai app.
    if package != meta.get("package"):
        return f"package helper {package} khác package của lượt ({meta.get('package') or '?'})"
    # Meta khong ghi phien ban (leader khong doc duoc) thi khong co gi de doi chieu -> khong giup.
    if not meta.get("versionName") or not meta.get("versionCode"):
        return "meta của lượt không ghi versionName/versionCode của leader -> không đối chiếu được bản app"
    # Khac versionCode / APK = build khac (dev day lai cung version): ket qua lan hai ban vao mot report la sai.
    co = await chia_luot_leader._phien_ban_app(client, serial, package)
    for truong in ("versionName", "versionCode", "apkSha256"):
        if meta.get(truong) and co.get(truong, "") != meta[truong]:
            return f"app trên máy helper {truong}={co.get(truong) or '?'} khác leader ({meta[truong]})"
    return ""


def _args_don_vi(meta: dict, keys: list[str], thu_muc: Path, out_dir) -> argparse.Namespace:
    """Tham so cua leader + danh sach case cua don vi. `tro_giup` set de `chia_luot_leader.mo` tra None (helper khong
    chia lai viec) va de record ghi kem may."""
    co = meta.get("co") or {}
    return types.SimpleNamespace(
        case=",".join(keys), tc=meta.get("tc", ""), tab=meta.get("tab", ""), sdk=meta.get("sdk", ""),
        report="", app_label="", keep=False, out_dir=str(out_dir), set=None, khung=False,
        tro_giup=str(thu_muc), **{c: bool(co.get(c)) for c in chia_luot_meta.CO_CHIA})


async def _dung_bo_case(client, baseline, meta: dict, out_dir, log_fn):
    """Bo case y het leader (`cli_check`): cung bo TC, cung tab, cung ban SDK, them key chi co trong DEX."""
    tc = meta["tc"]
    sdk = meta.get("sdk", "") if tc_select.needs_sdk(Path(tc)) else ""
    tab = meta.get("tab", "")
    dien_rong = bool((meta.get("co") or {}).get("dien_rong"))
    rows, runnable, notes = tc_select.load_cases(tc, baseline, sdk, tab, dien_rong)
    bi_loai = {k for r in rows for k in (*(r.get("ignored") or ()), *(r.get("can_tra_dex") or ()))}
    if bi_loai and not (meta.get("co") or {}).get("no_dex_check"):
        moi = await rc_dex_keys.bo_sung(client, baseline, bi_loai, out_dir, log_fn)
        if moi.dex_keys != baseline.dex_keys:
            baseline = moi
            rows, runnable, notes = tc_select.load_cases(tc, baseline, sdk, tab, dien_rong)
    return baseline, rows, runnable, {"file": tc, "sdk": sdk, "notes": notes, "total": len(rows),
                                      "runnable": len(runnable), "cases": rows}


def _khong_bi_chan(runnable: dict, android, may):
    """Loc don vi: don vi co case ma may NAY khong tao duoc dieu kien (phien ban Android, hang may) de lai cho leader,
    nhu hom nay chay mot may: leader ra dung ket qua BLOCKED / chay duoc tuy may cua no."""
    def loc(don_vi: dict) -> bool:
        for key in don_vi["keys"]:
            try:
                key = tc_select.pick(runnable, key)
            except Exception:       # noqa: BLE001 - go sai: de leader bao loi nhu cu
                return False
            tien_dk = fo_ngon_ngu.tien_dk_chuoi(key, runnable)
            if precond_android.thieu_android(tien_dk, *android) or precond_guards.thieu_may(tien_dk, *may):
                return False
        return True
    return loc


async def chay(args: argparse.Namespace, client, serial: str, log_fn=lambda _m: None) -> dict:
    thu_muc = Path(args.tro_giup)
    if not thu_muc.is_dir() or not (thu_muc / "queue.json").exists():
        return {"serial": serial, "loi": f"không thấy thư mục lượt chia {thu_muc}"}
    if not chia_luot_hang.con_song(thu_muc):
        return {"serial": serial, "bo_qua": "leader đã xong"}
    meta = doc_meta(thu_muc)
    # Thu muc out cua leader: duong dan anh / media trong record phai phan giai duoc o do khi leader dung report.
    out_dir = Path(meta.get("out_dir") or args.out_dir)
    ly_do = await _tu_choi(client, serial, args.package, meta, out_dir)
    if ly_do:
        return {"serial": serial, "loi": ly_do}

    try:
        baseline = chia_luot_meta.baseline_tu_meta(meta, serial, args.package)             or await rc_baseline.read(client, serial, args.package)
    except RcError as exc:
        return {"serial": serial, "loi": f"không dựng được baseline RC: {exc}"}
    ad_units._SHEET[args.package] = dict(meta.get("ad_units") or {})
    baseline, rows, runnable, tc_info = await _dung_bo_case(client, baseline, meta, out_dir, log_fn)
    may = await device_app.hang_may(client, serial)
    android = await precond_android.doc(client, serial)
    loc = _khong_bi_chan(runnable, android, may)

    path = thu_muc / f"kq-{serial}.luot.json"
    luot_meta = {"package": args.package, "serial": serial, "tc_nguon": meta.get("tc_nguon") or meta.get("tc", ""), "tab": meta.get("tab", ""),
                 "sdk": meta.get("sdk", ""), "helper_cua": thu_muc.name}
    # Cac don vi da xong truoc do cua chinh may nay (helper chay lai sau khi bi xin nha) van nam trong file.
    ghi: list[dict] = []
    if path.exists():
        try:
            ghi = json.loads(path.read_text(encoding="utf-8")).get("records") or []
        except (OSError, ValueError):
            ghi = []
    bo_qua = frozenset(meta.get("bo_qua") or ())
    so_don_vi = 0
    khoa_rc.bat(args.package, thu_muc)
    try:
        while not chia_luot_hang.bi_dung(thu_muc, serial) and chia_luot_hang.con_song(thu_muc):
            u = chia_luot_hang.lay(thu_muc, serial, loc=loc)
            if u is None:
                break
            log_fn(f"Helper {serial}: nhận đơn vị {u['id']} ({len(u['keys'])} case)")
            try:
                nha = contextlib.AsyncExitStack()
                try:
                    if u["giu_rc"] and baseline.firebase:
                        await nha.enter_async_context(khoa_rc_cua_so.giu_don_vi(baseline))
                    ghi = await run_batch.run_cases(
                        client, baseline, _args_don_vi(meta, u["keys"], thu_muc, out_dir), runnable, rows, tc_info,
                        log_fn, goc=ghi, bo_qua=bo_qua, luot={"path": path, "meta": luot_meta})
                finally:
                    # Tra key + dong moi cua so con mo ROI moi danh dau xong: leader thay `xong` thi RC da sach.
                    # Tra key hong khong lam don vi chay lai (key o lai so cho nguoi sau don).
                    loi_rc = await khoa_rc_cua_so.nha_cuoi_don_vi(baseline, nha)
                    if loi_rc:
                        log_fn(f"Helper {serial}: {loi_rc}")
                chia_luot_hang.hoan_thanh(thu_muc, u)
            finally:
                u["khoa"].nha()       # loi giua chung: khong danh dau xong, khoa nha -> leader thu hoi don vi
            so_don_vi += 1
    finally:
        khoa_rc.tat()
    return {"serial": serial, "so_don_vi": so_don_vi, "so_case": len(luot_file.da_xong(ghi))}
