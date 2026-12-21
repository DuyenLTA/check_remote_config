"""`rcr-gen-ngam`: tu lai + tu cham tab TC "gen ngam" (tao anh / video chay ngam) theo NHOM config.

  rcr-gen-ngam chay --package P --serial S [--luot out/run-...luot.json] [--nhom r01,chung,r06,r07]
                # khong --luot: tu dung khung tu sheet TC (vai giay, khong mo app) - gen_ngam_khung
  rcr-gen-ngam cham --package P --luot out/run-...luot.json      # cham lai tu so do da luu (khong can may)

Moi nhom: dat config Test Data cua nhom (rcr-check --keep --fresh) -> clear data, mo lan dau, mua sub test neu
chua Premium -> lai kich ban, ghi so do (`out/gen-ngam-<P>-so.json`) -> tra config. Cuoi cung cham tung dong Expected.
Chu tren man theo app: src/rcr/data/gen_ngam_cong_thuc.yaml. Cach do tung case: docs/rc-check/gen-ngam-tu-lai.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

from . import bot_hang_doi
from . import luot_file
from .gen_ngam_cham import So, ghi_luot
from .models import RcError

OUT_MAC_DINH = Path(__file__).resolve().parents[2] / "out"
ANDROID_TOI_THIEU = 33          # Android 13: POST_NOTIFICATIONS la quyen runtime
# nhom -> (case dai dien lay config Test Data, key ep them)
NHOM = {
    "r01": ("GEN-R01-01", {"generating_wait_image_seconds": "45"}),
    "chung": ("GEN-R02-01", {}),         # gom ca S01 (cung Test Data, chay dau nhom)
    "r06": ("GEN-R06-01", {}),
    "r07": ("GEN-R07-01", {}),
    "s01": ("GEN-S01-01", {}),
    "dem_r01": ("GEN-R02-01", {}),       # chi dem luot anh R01-06 (Test Data R01 = Test Data chung)
}
MAC_DINH = "r01,chung,r06"             # r07 = kich ban Premium: chi chay khi mua duoc sub (`--nhom r07`)
# Gen ngam KHONG mua sub nua (user chot 01/12/2026: nhieu app khong mua duoc goi test -> BLOCKED mai): moi nhom dat
# so ad phai xem truoc moi lan tao = 1 de chi xem 1 reward ad roi tao (nhanh). Key ep cua nhom van thang.
ADS_PER_1 = {"ads_per_image_generate": "1", "ads_per_video_generate": "1"}
# Case thuoc nhom: chay lai nhom thi bo so do cu cua cac case nay (`ghi_luot` lay so do khop DAU TIEN).
CASE_NHOM = {"r01": r"^GEN-R01-0[1-5]$", "chung": r"^GEN-(?:S01|R0[2-5]|R08)-|^GEN-R01-06$", "r06": r"^GEN-R06-",
             "r07": r"^GEN-R07-", "s01": r"^GEN-S01-", "dem_r01": r"^GEN-R01-06$"}


def _rcr_check() -> str:
    return str(Path(sys.executable).with_name("rcr-check"))


def config_nhom(records: list[dict], nhom: str, rc_them: dict | None = None) -> dict[str, str]:
    """Config cua nhom = Test Data cua case dai dien + `rc_them` cua app (key app can de lai duoc, vd AIP933 Hypix
    mac dinh tat Paywall: `paywall_placement=home` moi co nut PRO de mua goi test) + key ep rieng cua nhom."""
    key, them = NHOM[nhom]
    r = next((x for x in records if x.get("key") == key), None)
    if r is None:
        raise RcError(f"file lượt không có case {key} (nhóm {nhom})")
    return {**(r.get("overrides") or {}), **ADS_PER_1, **{k: str(v) for k, v in (rc_them or {}).items()}, **them}


def dat(package: str, serial: str, gt: dict[str, str], log) -> None:
    lenh = [_rcr_check(), "--package", package, "--serial", serial, "--keep", "--fresh", "--no-walk"]
    for k, v in gt.items():
        lenh += ["--set", f"{k}={v}"]
    log(f"  đặt config ({len(gt)} key): " + ", ".join(f"{k}={v}" for k, v in gt.items() if k not in
                                                     ("enable_all_ads", "enable_all_ads_tutorial")))
    subprocess.run(lenh, check=True, stdout=subprocess.DEVNULL, stderr=sys.stderr)


def tra(package: str, serial: str) -> None:
    subprocess.run([_rcr_check(), "--package", package, "--serial", serial, "--restore"], check=False,
                   stdout=subprocess.DEVNULL, stderr=sys.stderr)


def _file_so(out_dir: Path, package: str) -> Path:
    return Path(out_dir) / f"gen-ngam-{package}-so.json"


def luu_so(f: Path, so: So) -> None:
    luot_file.ghi_nguyen_tu(f, json.dumps({"dong": so.dong, "dieu_kien": so.dieu_kien, "nho": so.nho, "anh": so.anh}, ensure_ascii=False, indent=1))


def doc_so(f: Path) -> So:
    so = So()
    if f.is_file():
        d = json.loads(f.read_text(encoding="utf-8"))
        so.dong = {k: [tuple(x) for x in v] for k, v in d.get("dong", {}).items()}
        so.dieu_kien = d.get("dieu_kien", {})
        so.nho = d.get("nho", {})
        so.anh = d.get("anh", {})
    return so


def chay(a) -> dict:
    from . import gen_ngam_may, gen_ngam_nhom_dau as dau, gen_ngam_nhom_sau as sau
    from .adb_client import AdbClient
    bat_dau = time.monotonic()

    def _log(m: str) -> None:
        t = int(time.monotonic() - bat_dau)
        print(f"[+{t // 60:02d}:{t % 60:02d}] {m}", file=sys.stderr, flush=True)

    ct = gen_ngam_may.cong_thuc(a.package)
    if not ct:
        raise RcError(f"{a.package}: chưa khai chữ trên màn trong src/rcr/data/gen_ngam_cong_thuc.yaml")
    if ct.get("_khuon_chung"):
        _log("App chưa có mục riêng trong gen_ngam_cong_thuc.yaml -> dùng khuôn chung; chữ nào không khớp (lái hụt) "
             "thì thêm chữ của app vào regex khuôn chung (A|B)")
    from . import gen_ngam_khung
    if not a.luot:
        a.luot = str(gen_ngam_khung.dung(a.package, a.serial, a.out_dir, a.app_label))
        _log(f"Khung lượt dựng từ sheet TC (không mở app): {a.luot}")
    else:
        gen_ngam_khung.lam_moi(a.luot, a.package, a.out_dir, _log)     # luon tai lai sheet truoc khi chay
    records = luot_file.doc(a.luot, a.package)["records"]
    f_so = _file_so(a.out_dir, a.package)
    so = doc_so(f_so) if a.tiep else So()
    so.log = _log
    so.luu = lambda: luu_so(f_so, so)
    client = AdbClient(None)
    sdk, _, _ = asyncio.run(client.shell(a.serial, "getprop", "ro.build.version.sdk"))
    khong_hop_quyen = int((sdk or "0").strip() or 0) < ANDROID_TOI_THIEU
    if khong_hop_quyen:
        # Hop thoai xin quyen thong bao (R01-01, S01) chi co tren Android 13+. May cu van chay (user chot 30/11/2026:
        # "may nao chay cung duoc"): bo qua dong can hop thoai - de cham tay BLOCKED - con lai do binh thuong.
        _log(f"máy {a.serial} là API {sdk.strip()} (< {ANDROID_TOI_THIEU}): không có hộp thoại xin quyền thông báo -> "
             "bỏ dòng R01-01 'xin quyền' + case S01 (chấm tay BLOCKED), các case khác chạy bình thường")
    gen_ngam_may.MAU_TOAST[:] = [ct["toast_xong"]]
    # App Compose (moi man chung mot activity): nhan man cho / ket qua / History theo chu, khong theo activity.
    gen_ngam_may.MAN_THEO_CHU.clear()
    gen_ngam_may.MAN_THEO_CHU.update(ct.get("man_theo_chu") or {})
    gen_ngam_may.NUT_AO[:] = list(ct.get("nut_ao") or [])
    gen_ngam_may.THANH_TAB[:] = ["|".join(ct[k] for k in ("tab_home", "tab_anh", "tab_video"))] \
        if ct.get("man_theo_chu") else []
    asyncio.run(client.shell(a.serial, "logcat", "-G", "16M"))
    ctx = dau.Ctx(client, a.serial, a.package, ct, so, Path(a.out_dir) / "gen-ngam-video", _log)
    ctx.nho["khong_hop_quyen"] = khong_hop_quyen
    ctx.nho["co_case"] = {r.get("key") for r in records}        # case con trong sheet (nhom chung bo S01 / R08 neu da go)
    chay_nhom = {"r01": dau.nhom_r01, "chung": dau.nhom_chung, "r06": sau.nhom_r06, "r07": sau.nhom_r07,
                 "s01": sau.nhom_s01, "dem_r01": dau.nhom_dem_r01}     # s01 / dem_r01: chi khi chay lai rieng
    hut = {}
    ctx.nho["giu_video"] = a.giu_video
    try:
        _chay_cac_nhom(a, records, so, f_so, ctx, chay_nhom, hut, dau.LaiHut, _log)
    finally:
        tra(a.package, a.serial)       # luot hong giua chung van tra config testvsl (dung chung giua cac may)
        asyncio.run(gen_ngam_may.xoa_da_luu(client, a.serial, _log))
    from . import thoi_gian
    # Case gen ngam trong khung ghi 0s; ca bo lai theo nhom -> chia deu cho case truoc khi cham + dung report.
    thoi_gian.chia_nhom_vao_file(a.luot, a.package, time.monotonic() - bat_dau)
    kq = ghi_luot(a.luot, a.package, so, ct.get("bo_dong") or [], _log)
    return {"lai_hut": hut, "so_do": str(f_so), "thoi_gian_s": round(time.monotonic() - bat_dau), **kq}


def tach_nhom_theo_sheet(nhom_ds: list[str], co_case: set[str]) -> tuple[list[str], list[str]]:
    """-> (nhom chay, nhom bo). Nhom ma case dai dien khong con trong sheet (sheet chi giu case dien rong, case
    round 1 da pass bi go) thi bo, khong chay: khong co Test Data de dat config cho nhom do."""
    chay = [n for n in nhom_ds if NHOM[n][0] in co_case]
    return chay, [n for n in nhom_ds if n not in chay]


def _chay_cac_nhom(a, records, so, f_so, ctx, chay_nhom, hut, LaiHut, _log) -> None:
    import re
    from .adb_parsers import AdbError
    muon = [x.strip() for x in a.nhom.split(",") if x.strip()]
    chay, bo = tach_nhom_theo_sheet(muon, {r.get("key") for r in records})
    for nhom in bo:
        _log(f"Nhóm {nhom}: sheet TC không có case {NHOM[nhom][0]} → bỏ nhóm (case round 1 đã pass, không còn trên sheet)")
    for nhom in chay:
        _log(f"Nhóm {nhom}")
        so.dong = {k: [x for x in v if a.giu_video and k == "GEN-R06-03" and x[0] == "còn 4/5"]
                   if re.search(CASE_NHOM[nhom], k) else v for k, v in so.dong.items()}
        ctx.nho["config"] = config_nhom(records, nhom, ctx.ct.get("rc_them"))
        dat(a.package, a.serial, ctx.nho["config"], _log)
        try:
            asyncio.run(chay_nhom[nhom](ctx))
        except LaiHut as exc:
            hut[nhom] = str(exc)
            _log(f"  LÁI HỤT nhóm {nhom}: {exc}")
        except (AdbError, OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            hut[nhom] = f"lỗi tool {type(exc).__name__}: {exc}"
            _log(f"  LỖI TOOL nhóm {nhom}: {type(exc).__name__}: {exc}")
        finally:
            luu_so(f_so, so)
        _log(f"  xong nhóm {nhom}: {sum(len(v) for v in so.dong.values())} số đo")


def cham(a) -> dict:
    from . import gen_ngam_khung, gen_ngam_may
    ct = gen_ngam_may.cong_thuc(a.package) or {}
    gen_ngam_khung.lam_moi(a.luot, a.package, a.out_dir, lambda m: print(m, file=sys.stderr))
    return ghi_luot(a.luot, a.package, doc_so(_file_so(a.out_dir, a.package)), ct.get("bo_dong") or [],
                    lambda m: print(m, file=sys.stderr))


# Thu muc file khoa may: chung voi rcr-check (cli_check.DEFAULT_OUT) va bot.
KHOA_DIR = Path(__file__).resolve().parents[2] / "out"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rcr-gen-ngam", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("lenh", choices=("chay", "cham"))
    p.add_argument("--package", required=True)
    p.add_argument("--serial", default="")
    p.add_argument("--luot", default="", help="file lượt; bỏ trống thì tự dựng khung từ sheet TC (chay)")
    p.add_argument("--app-label", default="")
    p.add_argument("--nhom", default=MAC_DINH, help="các nhóm chạy lần lượt (s01 đã gộp vào chung)")
    p.add_argument("--tiep", action="store_true", help="giữ số đo đã lưu của lượt trước (chạy lại vài nhóm)")
    p.add_argument("--giu-video", action="store_true",
                   help="r06: dùng lại số video/ngày đã đếm ở lượt trước (đếm hết lượt video ~8 phút)")
    p.add_argument("--out-dir", type=Path, default=OUT_MAC_DINH)
    a = p.parse_args(argv)
    try:
        if a.lenh == "chay" and not a.serial:
            raise RcError("chay cần --serial (lái máy thật)")
        if a.lenh == "cham" and not a.luot:
            raise RcError("cham cần --luot")
        with bot_hang_doi.giu_may_ca_job(KHOA_DIR, a.serial if a.lenh == "chay" else ""):
            ra = chay(a) if a.lenh == "chay" else cham(a)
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
