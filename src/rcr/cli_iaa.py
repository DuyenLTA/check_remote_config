"""`rcr-iaa`: chay bo IAA theo nhom bien the (4 lan lai app thay vi moi case mot lan) + tu cham dong doc duoc tu log.

  rcr-iaa dat   --package P --serial S --bien-the bat|thuong|high|tat   # dat config bien the cho MOI vi tri (giu lai)
  rcr-iaa tra   --package P --serial S                                  # tra config (rcr-check --restore)
  rcr-iaa cham  --package P --luot out/run-x.luot.json --log bat=out/iaa-bat.log [--log tat=...] [--ghi-de]
  rcr-iaa chay  --package P --serial S --luot out/run-x.luot.json [--bien-the-ds bat,thuong,high,tat]
                # tu lai theo data/iaa_duong_lai.yaml cho tung bien the (dat -> lai + ghi log -> tra) roi cham

Cach lai app moi bien the + bay da gap: docs/rc-check/iaa-chay-theo-nhom.md.
"""

from __future__ import annotations

import argparse
import re
import json
import subprocess
import sys
from pathlib import Path

from . import bot_hang_doi
from . import cham_tay, iaa_cham_dong_mo_ta, iaa_cham_log, iaa_nhom, luot_file, run_batch, tc_iaa_tu_sheet_kt, tc_source, tc_tinh_nang_rieng
from .models import RcError
from .verdict_levels import FAIL, PASS

OUT_MAC_DINH = Path(__file__).resolve().parents[2] / "out"


def _rcr_check() -> str:
    return str(Path(sys.executable).with_name("rcr-check"))


def doc_vi_tri(package: str, out_dir: Path, unit_that: list[str] | None = None):
    """Tai lai sheet Check thong so KT (ban moi nhat moi lenh) -> vi tri muc 3 cua app.

    `unit_that` = ["<ten ad>=<ID that>", ...] (`--unit-that`): ID sheet lech build thi cham theo unit that."""
    goc = tc_source.tai_ve(tc_tinh_nang_rieng.link_goc("iaa"), out_dir)
    ds = tc_iaa_tu_sheet_kt.vi_tri_tu_workbook(goc, package)
    if not unit_that:
        return ds
    ds, doi = iaa_nhom.ap_unit_that(ds, _cap_unit(unit_that))
    print("Chấm theo unit thật (sheet lệch build): " + "; ".join(doi), file=sys.stderr)
    return ds


def _cap_unit(cap: list[str]) -> dict[str, str]:
    ra = {}
    for c in cap:
        ten, sep, uid = c.partition("=")
        if not sep or not re.fullmatch(r"ca-app-pub-\d+/\d+", uid.strip()):
            raise RcError(f"--unit-that phải dạng <tên ad>=ca-app-pub-…/…, nhận được {c!r}")
        ra[ten.strip()] = uid.strip()
    return ra


def dat(args, ds=None) -> dict:
    from . import iaa_khuon
    ds = ds if ds is not None else doc_vi_tri(args.package, args.out_dir)
    # Key dieu kien cua khuon (vd bat luong Uninstall) dat truoc, key show_* cua bien the thang neu trung.
    gt = {**iaa_khuon.rc_them(args.package), **iaa_nhom.gia_tri(ds, args.bien_the)}
    lenh = [_rcr_check(), "--package", args.package, "--keep", "--no-actions"]
    if args.serial:
        lenh += ["--serial", args.serial]
    if not args.khong_fresh:
        lenh.append("--fresh")              # pm clear: app fetch that config moi (old user giu cache, AIP886 02/11)
    for k, v in gt.items():
        lenh += ["--set", f"{k}={v}"]
    print(f"Đặt biến thể '{args.bien_the}' cho {len(ds)} vị trí ({len(gt)} key)...", file=sys.stderr)
    subprocess.run(lenh, check=True, stdout=sys.stderr)
    adb = ["adb"] + (["-s", args.serial] if args.serial else [])
    for tag in ("FA", "FA-SVC"):
        subprocess.run(adb + ["shell", "setprop", f"log.tag.{tag}", "VERBOSE"], check=False)
    subprocess.run(adb + ["logcat", "-c"], check=False)
    log = Path(args.out_dir) / f"iaa-{args.package}-{args.bien_the}.log"
    return {"bien_the": args.bien_the, "keys": gt, "log_goi_y": str(log),
            "ghi_log": f"{' '.join(adb)} logcat -v epoch -s FA-SVC:V > {log}",
            "vi_tri": [{"so": i, "man": v.man or v.goc, "loai": v.loai,
                        "high": v.high.id if v.high else "", "thuong": v.thuong.id if v.thuong else ""}
                       for i, v in enumerate(ds, 1)]}


def tra(args) -> dict:
    lenh = [_rcr_check(), "--package", args.package, "--restore"] + (["--serial", args.serial] if args.serial else [])
    subprocess.run(lenh, check=True, stdout=sys.stderr)
    return {"restored": True}


def _logs(cap: list[str]) -> dict[str, str]:
    ra = {}
    for c in cap or []:
        ten, sep, duong = c.partition("=")
        iaa_nhom.so_case(ten)
        if not sep or not Path(duong).is_file():
            raise RcError(f"--log phải dạng <biến thể>=<file log có>, nhận được {c!r}")
        ra[ten] = Path(duong).read_text(encoding="utf-8", errors="replace")
    return ra


def ket_qua(ds, logs: dict[str, str]) -> list[tuple[str, int, str, str]]:
    """[(ma case, so dong, PASS|FAIL, ly do)] tu cac log bien the."""
    units = iaa_nhom.ban_do_unit(ds)
    ev = {b: iaa_cham_log.su_kien(t, units) for b, t in logs.items()}
    da_toi = {i for e in ev.get("bat", []) for i in [e["vi_tri"]] if e["ten"] == "track_ad_request"}
    ra = []
    for i, v in enumerate(ds, 1):
        hid, tid = (v.high.id if v.high else ""), (v.thuong.id if v.thuong else "")
        if "bat" in ev and (kq := iaa_cham_log.cham_thu_tu(ev["bat"], i, hid, tid)):
            # Dong ID ghi "request dung unit <ID sheet>": app request unit khac sheet -> FAIL du thu tu high/thuong dung.
            if iaa_nhom.lech_sheet(v):
                kq = ("FAIL", f"app request unit khác ID sheet (thứ tự: {kq[0]} — {kq[1]})")
            ra.append((iaa_nhom.ma_case(i, "bat"), 0, *kq))      # 0 = dong cuoi (dong ID) cua case
        if hid and tid:
            for b, bat, tat, ub, ut in (("thuong", "thuong", "high", tid, hid), ("high", "high", "thuong", hid, tid)):
                if b in ev:
                    ra += [(iaa_nhom.ma_case(i, b), *x)
                           for x in iaa_cham_log.cham_mot_tang(ev[b], i, bat, tat, ub, ut, i in da_toi)]
        if "tat" in ev:
            ra += [(iaa_nhom.ma_case(i, "tat"), *x) for x in iaa_cham_log.cham_tat(ev["tat"], i, [hid, tid], i in da_toi)]
    return ra


def cham(args, ds=None) -> dict:
    ds = ds if ds is not None else doc_vi_tri(args.package, args.out_dir, getattr(args, "unit_that", None))
    logs = _logs(args.log)
    data = luot_file.doc(args.luot, args.package)
    records = data["records"]
    # Dong ID / bien the (ket_qua) + dong mo ta cua `-01` doc duoc tu log (thu tu, tat, reload, khoang cach show).
    kq = ket_qua(ds, logs) + iaa_cham_dong_mo_ta.ket_qua(ds, logs, records)
    # Moi ket luan kem bang chung ID sheet vs ID app cua vi tri, khop hay lech deu ghi.
    kq = [(ma, dong, ket, f"{ly} · {dc}" if (v := iaa_nhom.vi_tri_cua_ma(ds, ma)) and (dc := iaa_nhom.doi_chieu_id(v))
           else ly) for ma, dong, ket, ly in kq]
    theo_key = {r.get("key"): k for k, r in enumerate(records)}
    for r in records:
        if not r.get("overrides"):
            cfg = iaa_nhom.config_cua_case(ds, str(r.get("key") or ""))
            if cfg:
                r["overrides"] = cfg
                r["reset"] = r.get("reset") if r.get("reset") not in (None, "", "—") else "pm clear (rcr-iaa đặt theo biến thể)"
    ghi, bo = [], []
    for ma, dong, ket, ly in kq:
        k = theo_key.get(ma)
        if k is None:
            bo.append(f"{ma}: không có trong file lượt")
            continue
        lines = records[k].get("lines") or []
        dong = dong or len(lines)
        if dong > len(lines) or (lines[dong - 1].get("v") in (PASS, FAIL) and not args.ghi_de):
            bo.append(f"{ma} dòng {dong}: đã chấm, giữ nguyên")
            continue
        records[k] = cham_tay.cham(records[k], [dong], ket, f"rcr-iaa từ log lượt lái theo nhóm: {ly}", ai="Tool")
        ghi.append(f"{ma} dòng {dong}: {ket} — {ly}")
    meta = {k: v for k, v in data.items() if k not in ("records", "phien_ban", "xong")}
    if data.get("report"):
        run_batch.ghi_report(luot_file.baseline_tu(data), data.get("tc") or {}, records, data.get("app_label", ""),
                             data["report"], lambda m: print(m, file=sys.stderr))
    luot_file.ghi(Path(args.luot), meta, records, bool(data.get("xong")))
    con = [f"{r['key']} dòng {n}" for r in records for n, l in enumerate(r.get("lines") or [], 1)
           if l.get("v") not in (PASS, FAIL)]
    return {"da_ghi": ghi, "bo_qua": bo, "con_cham_tay": con, "report": data.get("report", "")}


def _log_cu(args, da_lai: dict) -> list[str]:
    """Log cua bien the KHONG lai trong lan nay nhung da lai o lan truoc (chay tiep `--bien-the-ds high,tat` sau khi
    lenh bi cat): thieu log `bat` thi moi dong "request high truoc / co request" bi cham FAIL gia (AIP893 16/11/2026)."""
    ra = []
    for b in iaa_nhom.BIEN_THE:
        f = Path(args.out_dir) / f"iaa-{args.package}-{b}.log"
        if b not in da_lai and f.is_file() and f.stat().st_size:
            ra.append(f"{b}={f}")
    return ra


def doan_hong(ket: dict | None) -> list[str]:
    """Ten cac doan duong lai chua xong trong ket qua `iaa_lai.lai` cua mot bien the."""
    return [d.get("ten") or "?" for d in (ket or {}).get("doan") or [] if not d.get("xong")]


def chay(args) -> dict:
    """4 bien the noi tiep tren MOT may: dat config -> lai FO toi Home + tu lai duong IAA (ghi log FA-SVC) -> tra -> cham."""
    import asyncio
    import time
    from . import iaa_khuon, iaa_lai
    from .adb_client import AdbClient
    client = AdbClient(None)
    bat_dau = time.monotonic()

    def _log(m: str) -> None:
        t = int(time.monotonic() - bat_dau)
        print(f"[+{t // 60:02d}:{t % 60:02d}] {m}", file=sys.stderr, flush=True)

    ds = doc_vi_tri(args.package, args.out_dir, getattr(args, "unit_that", None))      # tai sheet KT MOT lan cho ca luot (4 bien the + cham)
    logs, lai, nguon = [], {}, ""
    for b in [x.strip() for x in args.bien_the_ds.split(",") if x.strip()]:
        iaa_nhom.so_case(b)
        args.bien_the = b
        dat(args, ds)
        try:
            # pm clear (--fresh) dua app ve FO: lai FO toi Home roi moi nhan khuon / lai cac doan (doan nao cung tu Home).
            nhat_ky: list[str] = []
            nguon, doan = asyncio.run(iaa_khuon.chon(client, args.serial, args.package, nhat_ky))
            if not doan:
                raise RcError(f"{args.package}: Home không khớp khuôn nào trong src/rcr/data/iaa_duong_lai.yaml — thêm "
                              "chữ của app vào regex khuôn gần nhất (hoặc khai khuôn mới) theo "
                              "docs/rc-check/iaa-chay-theo-nhom.md.")
            if getattr(args, "doan", ""):
                # Lai lai rieng vai doan (vd Uninstall hong vi widget de len icon): log ghi file rieng, khong de log
                # day du cua bien the; cham thi noi hai file (`rcr-iaa cham --log b=<file noi>`).
                doan = [d for d in doan if re.search(args.doan, d.get("ten", ""), re.I)]
                if not doan:
                    raise RcError(f"--doan {args.doan!r}: không đoạn nào của khuôn {nguon} khớp")
            hau_to = "-doan" if getattr(args, "doan", "") else ""
            file_log = Path(args.out_dir) / f"iaa-{args.package}-{b}{hau_to}.log"
            _log(f"Lái đường IAA biến thể '{b}' ({nguon})...")
            lai[b] = asyncio.run(iaa_lai.lai(client, args.serial, args.package, doan, file_log, _log))
        finally:
            tra(args)
        hong = doan_hong(lai[b])
        if hong and len(lai) == 1 and not getattr(args, "chay_du", False):
            # Bien the dau (mac dinh `bat`) la phep thu cua khuon: doan hong o day thi 3 bien the sau hong y het,
            # moi bien the ~20 phut (AIP921 16/11/2026: khuon moi hong 2 lan, moi lan chay ca 4 bien the).
            raise RcError(f"biến thể '{b}' hỏng đoạn: {', '.join(hong)} — sửa khuôn trong src/rcr/data/"
                          "iaa_duong_lai.yaml rồi chạy lại; chưa chạy các biến thể còn lại. Đoạn hỏng do app "
                          "(không phải khuôn) thì chạy lại kèm --chay-du.")
        logs.append(f"{b}={file_log}")
        _log(f"xong biến thể '{b}'")
    if args.luot:
        # Case IAA trong khung ghi 0s; ca bo lai mot mach -> chia deu cho case, khong thi report TB/case ve 0.
        from . import thoi_gian
        thoi_gian.chia_nhom_vao_file(args.luot, args.package, time.monotonic() - bat_dau)
    if getattr(args, "doan", ""):
        return {"duong_lai": nguon, "lai": lai, "logs": logs, "thoi_gian_s": round(time.monotonic() - bat_dau)}
    args.log = logs + _log_cu(args, lai)
    kq = cham(args, ds) if args.luot else {}
    return {"duong_lai": nguon, "lai": lai, "logs": logs, "thoi_gian_s": round(time.monotonic() - bat_dau), **kq}


# Thu muc file khoa may: chung voi rcr-check (cli_check.DEFAULT_OUT) va bot.
KHOA_DIR = Path(__file__).resolve().parents[2] / "out"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rcr-iaa", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("lenh", choices=("dat", "tra", "cham", "chay"))
    p.add_argument("--package", required=True)
    p.add_argument("--serial", default="")
    p.add_argument("--bien-the", default="bat", choices=tuple(iaa_nhom.BIEN_THE))
    p.add_argument("--khong-fresh", action="store_true", help="dat config khong pm clear (mac dinh pm clear)")
    p.add_argument("--luot", default="", help="file lượt .luot.json của lượt rcr-check --tc iaa")
    p.add_argument("--log", action="append", metavar="BIEN_THE=FILE", help="log logcat -v epoch của một lượt lái")
    p.add_argument("--ghi-de", action="store_true", help="ghi đè cả dòng đã PASS/FAIL")
    p.add_argument("--doan", default="", help="chay: chi lai cac doan co ten khop regex (log ghi file -doan rieng, "
                   "khong cham)")
    p.add_argument("--bien-the-ds", default="bat,thuong,high,tat", help="chay: các biến thể lái lần lượt")
    p.add_argument("--chay-du", action="store_true",
                   help="chay: biến thể đầu hỏng đoạn vẫn chạy tiếp các biến thể sau (đoạn hỏng do app, không do khuôn)")
    p.add_argument("--unit-that", action="append", metavar="TEN_AD=ID",
                   help="chay/cham: ID sheet lệch build (audit 3c) -> chấm theo unit thật, vd "
                        "inter_feature_high=ca-app-pub-…/3567256906 (lặp cờ cho từng ad)")
    p.add_argument("--out-dir", type=Path, default=OUT_MAC_DINH)
    a = p.parse_args(argv)
    try:
        if a.lenh == "cham" and not (a.luot and a.log):
            raise RcError("cham cần --luot và ít nhất một --log <biến thể>=<file>")
        if a.lenh == "chay" and not a.serial:
            raise RcError("chay cần --serial (lái máy thật)")
        # Giu khoa may suot lenh (cung khoa voi rcr-check / bot); rcr-check goi ben trong biet cha da giu qua env.
        with bot_hang_doi.giu_may_ca_job(KHOA_DIR, a.serial if a.lenh != "cham" else ""):
            ra = {"dat": dat, "tra": tra, "cham": cham, "chay": chay}[a.lenh](a)
    except BlockingIOError:
        print(f"LOI: máy {a.serial} đang có lượt khác (bot hoặc rc-check khác) - chờ lượt đó xong rồi chạy lại",
              file=sys.stderr)
        return 1
    except (RcError, subprocess.CalledProcessError) as exc:
        print(f"LOI: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(ra, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
