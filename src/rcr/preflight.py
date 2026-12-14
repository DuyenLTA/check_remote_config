"""Kiem dieu kien TRUOC khi chay mot luot (`rcr-check --preflight`).

Moi dieu kien duoi day truoc day chi lo ra GIUA luot: cai nham ban release thi
toi buoc doc baseline moi biet (23/10/2026 cai nham 3 lan), RAM may tinh can
thi Claude Code tat lenh nen o case thu 14 (mat het ket qua), sheet ID khong
co tab cua app thi luot van chay nhung dong ads quy nham vi tri. Gom het lai
mot lenh vai giay, chay truoc khi cam may di lam viec khac.

Ket qua moi muc: `ok` | `loi` (chay la hong, phai xu truoc) | `canh_bao`
(chay duoc nhung de hong giua chung).
"""

from __future__ import annotations

import asyncio
import ctypes
import datetime as dt
import json
import sys
from pathlib import Path

from . import (ad_units_sheet, app_sandbox, device_app, fa_log, net_ctl, plan_tuan, rc_snapshot, sdk_probe,
               tc_catalog, tc_source, tc_tinh_nang_rieng)
from .cau_hinh_bot import env
from .adb_parsers import AdbError
from .models import RcError

OK, LOI, CANH_BAO = "ok", "loi", "canh_bao"
# Duoi muc nay Claude Code tat lenh nen khi RAM can (do 23/10/2026: con 1,7 GB
# thi luot 19 case bi tat; dong Chrome con 5,5 GB thi chay het).
RAM_TOI_THIEU_GB = 4.0
# Publisher cua cac ad unit test Google cong bo (banner …6300978111, native …2247696110).
GOOGLE_TEST_PUB = "ca-app-pub-3940256099942544/"
# Cho toi da bao lau sau khi mo app de thay request ads dau tien (splash ~2s, do 24/10/2026).
ADS_CHO_S = 15.0
# Private DNS do tool (chan ad no-fill) hoac rc-check.md muc 5b (giu splash) dat ra.
# Luot do chet giua chung thi may con chan / treo ads cho moi luot sau.
DNS_CUA_TOOL = (net_ctl.DNS_CHAN_AD, "invalid-dns.example.invalid")


def _muc(ten: str, trang_thai: str, chi_tiet: str, viec: str = "") -> dict:
    return {"ten": ten, "trang_thai": trang_thai, "chi_tiet": chi_tiet, "viec_can_lam": viec}


def ram_trong_gb() -> float | None:
    """RAM con trong cua MAY TINH (khong phai dien thoai). Khong do duoc -> None."""
    try:
        if sys.platform == "win32":
            class _Mem(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = _Mem()
            m.dwLength = ctypes.sizeof(_Mem)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return None
            return m.ullAvailPhys / 1024 ** 3
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024 ** 2
    except (OSError, ValueError, AttributeError):
        pass
    return None


def man_hinh(window: str, power: str) -> tuple[str, str]:
    """(trang_thai, chi_tiet) tu `dumpsys window` + `dumpsys power`.

    May khoa thi PMS khong resolve activity -> tool bao "khong mo duoc app",
    nhin y het app hong (rc-check.md muc 3).
    """
    # Samsung Android 11 in `getWakefulnessLocked()=Awake` thay cho `mWakefulness=Awake`
    if "mWakefulness=Awake" not in power and "getWakefulnessLocked()=Awake" not in power:
        return LOI, "màn hình đang tắt"
    if "isKeyguardShowing=true" in window or "mDreamingLockscreen=true" in window:
        return LOI, "máy đang khoá màn hình"
    return OK, "màn hình đang mở, không khoá"


def muc_http_proxy(gia_tri: str) -> dict:
    """Proxy 127.0.0.1 con tro tren may (cong cu cu / lan do tay de lai), proxy da tat: may mat mang
    (moi request HTTP di vao cong khong con ai nghe) cho moi luot sau."""
    v = (gia_tri or "").strip()
    if v in ("", "null", ":0"):
        return _muc("HTTP proxy", OK, "không đặt")
    if v.startswith("127.0.0.1:"):
        return _muc("HTTP proxy", LOI, f"còn {v} (proxy của lượt trước)",
                    "adb shell settings put global http_proxy :0; adb reverse --remove-all")
    return _muc("HTTP proxy", CANH_BAO, f"máy đặt proxy {v}", "Proxy lạ có thể làm ads / Firebase chậm")


def muc_tuong_lua(ra: str) -> dict:
    """Tuong lua giu mang ad (mang_cham) con chan app -> luot do chet giua chung: app mat mang moi luot sau.
    Android < 13 khong co lenh (in loi) -> coi nhu khong chan."""
    if ":deny" in (ra or ""):
        return _muc("Tường lửa app", LOI, "app đang bị chặn mạng (tường lửa giữ ad về muộn của lượt trước)",
                    "adb shell cmd connectivity set-package-networking-enabled true <package>")
    return _muc("Tường lửa app", OK, "không chặn")


def muc_private_dns(mode: str, specifier: str) -> dict:
    """Private DNS con o gia tri tool dat -> ads khong ve / treo toi timeout,
    moi dong ads cua luot nay sai ma nhin y het app khong fill."""
    mode, specifier = mode.strip(), specifier.strip()
    if mode != "hostname":
        return _muc("Private DNS", OK, f"không đặt hostname ({mode or 'null'})")
    if specifier in DNS_CUA_TOOL:
        return _muc("Private DNS", LOI, f"còn {specifier} của lượt trước (chặn / treo ads)",
                    "adb shell settings delete global private_dns_mode; "
                    "adb shell settings delete global private_dns_specifier; rồi chờ ping thông")
    return _muc("Private DNS", CANH_BAO, f"máy đặt {specifier}",
                "DNS chặn quảng cáo thì ads không về; tắt Private DNS nếu không chắc")


def muc_snapshot(out_dir, package: str, serial: str) -> dict:
    """Con snapshot `--keep` = may dang giu config DA PATCH: baseline luot nay la ban
    ban, va `--keep` lan nua ghi de snapshot -> mat duong ve gia tri goc."""
    path = rc_snapshot.path_for(out_dir, package, serial)
    if not path.exists():
        return _muc("Config đã trả về", OK, "không còn snapshot --keep")
    try:
        luc = json.loads(path.read_text(encoding="utf-8")).get("saved_at", "?")
    except (OSError, ValueError):
        luc = "?"
    return _muc("Config đã trả về", LOI, f"còn snapshot --keep lúc {luc} ({path.name}): máy đang giữ config đã patch",
                f"rcr-check --package {package} --serial {serial} --restore")


async def _app(client, serial: str, package: str, doc_firebase: bool = True) -> list[dict]:
    out, _, _ = await client.shell(serial, "pm", "path", package)
    if "package:" not in out:
        return [_muc("App đã cài", LOI, f"máy chưa cài {package}", "Cài bản build debuggable của app")]
    info, _, _ = await client.shell(serial, "dumpsys", "package", package)
    ver = next((ln.split("versionName=")[1].strip() for ln in info.splitlines()
                if "versionName=" in ln), "?")
    ra = [_muc("App đã cài", OK, f"{package} {ver}")]
    try:
        mode = await app_sandbox.detect_mode(client, serial, package)
        cach = {app_sandbox.RUN_AS: "bản debuggable (run-as)", app_sandbox.ROOT: "adb root",
                app_sandbox.SU: "máy root (su)"}[mode]
        ra.append(_muc("Vào được dữ liệu app", OK, cach))
    except AdbError:          # khong debuggable / root -> ban release, doi RC qua Firebase
        if doc_firebase:
            ra.append(await _rc_qua_firebase(client, serial, package))
        else:                 # helper: baseline Firebase lay tu meta cua leader, doc lai se go key cua leader
            ra.append(_muc("Vào được dữ liệu app", OK, "bản release → đổi RC qua Firebase theo baseline của leader"))
    return ra


async def _rc_qua_firebase(client, serial: str, package: str) -> dict | None:
    """Ban release: doi RC tren server qua dieu kien `testvsl` (user chot 30/10/2026, khong can ban debug).
    Chua `firebase login` / dang nhap het han -> bao dang nhap, KHONG xin ban debuggable."""
    from . import rc_firebase, rc_firebase_app

    viec_dn = "Chạy `firebase login` (hết hạn: `firebase login --reauth`) trên máy đang chạy lượt rồi chạy lại"
    if not rc_firebase.da_dang_nhap():
        return _muc("Vào được dữ liệu app", LOI, f"bản release: {rc_firebase.CHUA_DANG_NHAP}", viec_dn)
    try:
        bl = await rc_firebase_app.doc_baseline(client, serial, package)
        bt = await asyncio.to_thread(rc_firebase_app.kiem_dieu_kien_test, bl.firebase)
    except (RcError, AdbError) as exc:
        dn = any(x in str(exc) for x in rc_firebase.LOI_DANG_NHAP)
        return _muc("Vào được dữ liệu app", LOI, f"bản release, đổi RC qua Firebase chưa được: {exc}",
                    viec_dn if dn else
                    f"Tạo điều kiện `{rc_firebase.DIEU_KIEN}` (app + version đang test) và kéo lên thứ 1")
    return _muc("Vào được dữ liệu app", OK, f"bản release → đổi RC qua Firebase `{bl.firebase['project']}`, "
                f"điều kiện {rc_firebase.DIEU_KIEN} ({bt})")


def _sheet_id_ads(package: str, out_dir) -> dict:
    """Tab cua app trong sheet "Check thong so KT" - ca nhanh bo TC lan Next-Gen (user chot 30/10/2026: next-gen
    cung phai check ID ads / thong so nhu SDK thuong truoc khi chay)."""
    bang, ghi_chu = ad_units_sheet.tai(package, out_dir)
    if bang:
        return _muc("Sheet ID ads", OK, ghi_chu)
    return _muc("Sheet ID ads", LOI, ghi_chu, "Bổ sung tab của app vào sheet Check thông số KT (dòng Package name)")


def muc_sdk_lech(sdk_khai: str, sdk_log: str) -> dict | None:
    """Ban SDK khai (--sdk: bot lay tu tin build) khac ban app in ra log -> canh bao, chay theo ban khai.
    AIP882 4.3.0 (29/10/2026): tin build + plan tuan ghi tutorial 3.6.1 (revert next-gen) nhung app in 3.7.0 ->
    tool tu chon nhanh Next-Gen, check vo nghia."""
    if not sdk_khai or not sdk_log or tc_catalog.parse_version(sdk_khai) == tc_catalog.parse_version(sdk_log):
        return None
    return _muc("SDK tin build vs log app", CANH_BAO, f"tin build ghi {sdk_khai}, app in `Using version {sdk_log}`"
                f" → chạy theo {sdk_khai}", "Báo dev xác nhận build đã tích hợp đúng bản SDK")


def muc_plan(package: str, sdk_khai: str, sdk_log: str, out_dir, ngay: dt.date | None = None,
             ver_app: str = "", loai_app: str = "", bo_qua: bool = False) -> dict:
    """Build khac yeu cau SDK trong plan tuan -> LOI, dung luot (user chot 30/10/2026: "khac plan thi dung lai
    bao toi vao qa-auto"). Khong doc duoc plan / plan khong ghi SDK cho app -> chi CHU Y, khong chan.
    `bo_qua` (--bo-qua-plan, QA bam "Chạy bỏ qua plan"): lech chi con CHU Y - dev chi nang / ha version, ben
    trong giong nhau (user chot 09/11/2026); dong lech van in ra de ghi len dau cau bao."""
    link = env(plan_tuan.ENV)
    if not link:
        return _muc("Plan tuần", CANH_BAO, f"chưa cấu hình {plan_tuan.ENV}", "Đặt link sheet plan tuần")
    try:
        ma = plan_tuan.ma_cua_package(tc_source.tai_ve(env("RC_AD_UNITS_SHEET") or ad_units_sheet.LINK, out_dir),
                                      package)
        if not ma:
            return _muc("Plan tuần", CANH_BAO, f"không biết mã app của {package} (sheet Check thông số KT)")
        yc = plan_tuan.yeu_cau(plan_tuan.tai(link, out_dir), ma, ngay or dt.date.today())
    except (RcError, OSError, ValueError) as exc:
        return _muc("Plan tuần", CANH_BAO, f"không đọc được plan tuần: {exc}")
    if yc is None:
        return _muc("Plan tuần", CANH_BAO, "plan chưa có tab tuần này")
    if not (yc["sdk"] or yc["next_gen"] or yc.get("version") or yc.get("loai")):
        return _muc("Plan tuần", CANH_BAO, f"tab {yc['tab']}: {ma} không ghi bản SDK / version")
    # So SDK + version + loai ban (user 03/11/2026: "dev build nham ver hoac apply nham sdk"). Scope (cac tinh
    # nang trong o Detail) tool khong tu kiem duoc tung cai -> in ra de QA doi chieu.
    lech = plan_tuan.lech(yc, sdk_khai, sdk_log) + plan_tuan.lech_ban(yc, ver_app, loai_app)
    yeu = "; ".join(filter(None, [
        "SDK " + " / ".join(yc["sdk"]) if yc["sdk"] else ("Next-Gen" if yc["next_gen"] else ""),
        ("v" + " / v".join(yc["version"])) if yc.get("version") else "",
        yc.get("loai", ""),
    ]))
    pham_vi = " | ".join(" ".join(x.split()) for x in yc.get("pham_vi") or [])
    ct = f"tab {yc['tab']}, {ma}: {yeu}" + (f" · scope: {pham_vi}" if pham_vi else "")
    if lech and bo_qua:
        return _muc("Plan tuần", CANH_BAO, f"build KHÁC plan ({ct}) — " + "; ".join(lech)
                    + " — QA cho chạy bỏ qua plan (--bo-qua-plan)", "Ghi dòng lệch lên đầu câu báo")
    if lech:
        return _muc("Plan tuần", LOI, f"build KHÁC plan ({ct}) — " + "; ".join(lech),
                    "Dừng, báo QA ở qa-auto: build không đúng yêu cầu plan (sai version / SDK / loại bản), "
                    "cần dev / QA xác nhận")
    return _muc("Plan tuần", OK, f"khớp plan ({ct})")


def _sheets(package: str, tc: str, out_dir) -> list[dict]:
    ra = []
    if tc_tinh_nang_rieng.la_nguon(tc):           # IAA / gen ngam: dung duoc bo case la sheet goc dung khuon
        try:
            _, _, link = tc_tinh_nang_rieng.dung(tc, package, out_dir)
            ra.append(_muc("Sheet testcase", OK, f"dựng bộ {tc} từ {link}"))
        except RcError as exc:
            ra.append(_muc("Sheet testcase", LOI, str(exc), "Bổ sung sheet gốc rồi chạy lại"))
        ra.append(_sheet_id_ads(package, out_dir))
        return ra
    try:
        path = tc_source.tai_ve(tc, out_dir)
        if not Path(path).exists():
            raise RcError(f"không thấy file {path}")
        ra.append(_muc("Sheet testcase", OK, "tải được bản mới nhất" if tc_source.la_link(tc) else path))
    except RcError as exc:
        ra.append(_muc("Sheet testcase", LOI, str(exc), "Chia sẻ sheet TC hoặc gửi file .xlsx"))
    ra.append(_sheet_id_ads(package, out_dir))
    return ra


def unit_ads(events: list[dict]) -> list[str]:
    """Ad unit ID trong cac event request/load/show cua app (key `adunitid` hoac `ad_unit_id`)."""
    ra = []
    for e in events:
        if e["name"].startswith(("track_ad_request", "ad_load", "ad_show")):
            unit = e["params"].get("adunitid") or e["params"].get("ad_unit_id") or ""
            if unit.startswith("ca-app-pub-"):
                ra.append(unit)
    return ra


def muc_ads_test(units: list[str]) -> dict:
    """Build dung unit test cua Google -> moi vi tri chung mot ID, khong quy duoc
    ad ve vi tri nao: dong ads ra NEEDS_HUMAN hang loat hoac PASS gia (do 24/10/2026,
    Piclux 2.4.0: native/banner la ID test, chay 50 phut moi biet)."""
    if not units:
        return _muc("Ads dùng ID thật", CANH_BAO,
                    f"mở app {ADS_CHO_S:.0f}s chưa thấy request ads nào trong log",
                    "Kiểm mạng / enable_all_ads; ads chưa chạy thì dòng ads sẽ không chấm được")
    test = sorted({u for u in units if u.startswith(GOOGLE_TEST_PUB)})
    if test:
        # Chi canh bao, khong chan luot (user chot 09/11/2026): van chay case, dong ads cua vi tri
        # dung ID test phai doi chieu tay vi moi vi tri chung mot unit.
        return _muc("Ads dùng ID thật", CANH_BAO,
                    f"{len(test)} unit là ID test của Google ({', '.join(u.rsplit('/', 1)[-1] for u in test)})"
                    f" trên {len(set(units))} unit đã request",
                    "Vẫn chạy tiếp; ghi vào câu báo để dev xác nhận. Dòng ads của vị trí dùng ID test "
                    "không quy được ad về vị trí — đối chiếu bằng log + ảnh, đừng nhận PASS chỉ vì có request")
    return _muc("Ads dùng ID thật", OK, f"{len(set(units))} unit đã request đều là ID thật")


async def _mo_app_mot_lan(client, serial: str, package: str) -> tuple[dict, str]:
    """Mo app mot lan: doc log FA-SVC xem ads request bang ID nao, va dong
    `VslTemplate4FirstOpenSDK: Using version` cua CHINH pid app (truoc khi
    force-stop: mat pid la khong loc duoc log theo app). -> (muc ads, ban SDK)."""
    await fa_log.bat(client, serial)
    await client.shell(serial, "logcat", "-c")
    try:
        await device_app.restart(client, serial, package)
        units: list[str] = []
        sdk = ""
        for _ in range(int(ADS_CHO_S / 1.5)):
            await asyncio.sleep(1.5)
            units = unit_ads(await fa_log.doc(client, serial))
            if not sdk:
                pid = await sdk_probe.pid_of(client, serial, package)
                sdk = sdk_probe.last_version(await sdk_probe.read_log(client, serial, pid)) if pid else ""
            if sdk and units and any(u.startswith(GOOGLE_TEST_PUB) for u in units):
                break
        return muc_ads_test(units), sdk
    finally:
        await device_app.force_stop(client, serial, package)


def muc_sdk(sdk: str, ep_nextgen: bool = False) -> dict:
    """Ban SDK FO quyet dinh nhanh chay: Next-Gen -> checklist, con lai -> bo TC.
    `ep_nextgen`: tin build cua dev ghi next-gen (bot da cai ban release theo do) -> checklist bat ke so SDK.
    Ban cham ca hai (3.7.2) thang ca `ep_nextgen`: bo TC dung tab chot, roi checklist."""
    tab = tc_catalog.tab_ca_hai(sdk)
    if tab:
        return _muc("Bản SDK FO", OK, f"{sdk} → chạy bộ TC tab {tab} (--tab {tab}), RỒI chấm checklist Next-Gen "
                                      "sdk-check/ (luật 3.7.2: chấm cả hai)")
    if ep_nextgen:
        return _muc("Bản SDK FO", OK, f"{sdk or '?'} → Next-Gen theo tin build (--next-gen): chấm checklist "
                                      "sdk-check/ (không chạy bộ TC)")
    if not sdk:
        return _muc("Bản SDK FO", CANH_BAO, "không thấy dòng `VslTemplate4FirstOpenSDK: Using version` trong log",
                    "Hỏi bản SDK rồi truyền --sdk X.Y.Z")
    if sdk_probe.la_nextgen(sdk):
        return _muc("Bản SDK FO", OK, f"{sdk} → Next-Gen: chấm checklist sdk-check/ (không chạy bộ TC)")
    return _muc("Bản SDK FO", OK, f"{sdk} → chạy bộ TC")


def noi_long_nextgen(muc: list[dict]) -> list[dict]:
    """Nhanh checklist Next-Gen khong patch RC va khong quy ad ve vi tri theo sheet:
    ban release / ID test chi han che vai case (ghi o report), khong chan ca luot."""
    nhe = {"Vào được dữ liệu app", "Ads dùng ID thật"}
    return [{**m, "trang_thai": CANH_BAO, "viec_can_lam": "Checklist vẫn chạy; case cần đổi RC / ad thật ghi rõ trên report"}
            if m["ten"] in nhe and m["trang_thai"] == LOI else m for m in muc]


def _ram() -> dict:
    gb = ram_trong_gb()
    if gb is None:
        return _muc("RAM máy tính", CANH_BAO, "không đo được")
    if gb < RAM_TOI_THIEU_GB:
        return _muc("RAM máy tính", CANH_BAO, f"còn trống {gb:.1f} GB (< {RAM_TOI_THIEU_GB:.0f} GB)",
                    "Đóng bớt Chrome / Android Studio, kẻo lượt dài bị tắt giữa chừng")
    return _muc("RAM máy tính", OK, f"còn trống {gb:.1f} GB")


# So muc dau cua `kiem_may` la muc ve may (truoc cac muc ve app): `chay` tach hai phan theo moc nay.
SO_MUC_MAY = 6


async def kiem_may(client, serial: str, package: str, out_dir, doc_firebase: bool = True) -> list[dict]:
    """Muc kiem may + app da cai (man hinh, DNS, proxy, tuong lua, snapshot, app). Dung chung cho preflight va may
    helper cua luot chia: helper khong qua preflight day du nhung van phai tu choi may khoa man / proxy ket.
    `doc_firebase=False` (helper): khong doc Remote Config tren server - doc baseline go sach dieu kien `testvsl`."""
    window, _, _ = await client.shell(serial, "dumpsys", "window")
    power, _, _ = await client.shell(serial, "dumpsys", "power")
    tt, ct = man_hinh(window, power)
    dns = [(await client.shell(serial, "settings", "get", "global", k))[0]
           for k in ("private_dns_mode", "private_dns_specifier")]
    muc = [_muc("Máy", OK, serial),
           _muc("Màn hình", tt, ct, "Mở khoá máy, tắt khoá màn hình tự động" if tt == LOI else ""),
           muc_private_dns(*dns),
           muc_http_proxy((await client.shell(serial, "settings", "get", "global", "http_proxy"))[0]),
           muc_tuong_lua((await client.shell(serial, "cmd", "connectivity", "get-package-networking-enabled",
                                             package))[0]),
           muc_snapshot(out_dir, package, serial)]
    return muc + await _app(client, serial, package, doc_firebase)


async def chay(client, serial: str, package: str, tc: str, out_dir, sdk: str = "",
               ep_nextgen: bool = False, bo_qua_plan: bool = False) -> dict:
    """Kiem het, KHONG dung o muc dau tien hong: nguoi dung can thay moi viec phai lam.

    `sdk` (tham so --sdk) de trong thi doc tu log lan mo app. Ban Next-Gen ->
    `nhanh = "nextgen"`: bo qua sheet TC (van kiem sheet ID ads), khong bat buoc debuggable.
    `ep_nextgen` (--next-gen): bot doc tin build ghi next-gen -> nhanh nextgen ca khi so SDK khong
    phai 3.7.0 (AIP918 2.4.0: tutorial 3.7.1-alpha01 + GMA Next-Gen, 29/10/2026). Khong ep thi giu
    quy tac so SDK (chi 3.7.0) user chot 27/10/2026.
    """
    muc = await kiem_may(client, serial, package, out_dir)
    tt = muc[1]["trang_thai"]
    app = muc[SO_MUC_MAY:]
    sdk_khai, sdk_log = sdk, ""
    if tt == OK and app[0]["trang_thai"] == OK:
        try:
            ads, sdk_log = await _mo_app_mot_lan(client, serial, package)
            muc.append(ads)
            lech = muc_sdk_lech(sdk, sdk_log)
            if lech:
                muc.append(lech)
            sdk = sdk or sdk_log
        except (AdbError, RcError) as exc:
            muc.append(_muc("Ads dùng ID thật", CANH_BAO, f"không mở được app để kiểm: {exc}"))
    muc.append(muc_sdk(sdk, ep_nextgen))
    # 3.7.2: nhanh bo TC (kiem sheet TC), checklist Next-Gen lam tiep sau - xem muc_sdk / in_bang.
    nhanh = "tc" if tc_catalog.tab_ca_hai(sdk) else (
        "nextgen" if ep_nextgen or sdk_probe.la_nextgen(sdk) else "tc")
    if nhanh == "nextgen":
        muc = noi_long_nextgen(muc) + [_sheet_id_ads(package, out_dir)]
    else:
        muc += _sheets(package, tc, out_dir)
    ver_app = app[0]["chi_tiet"].split()[-1] if app and app[0]["trang_thai"] == OK else ""
    vao = next((m["chi_tiet"] for m in app if m["ten"] == "Vào được dữ liệu app"), "")
    loai_app = "release" if "bản release" in vao else ("debug" if vao else "")
    muc.append(muc_plan(package, sdk_khai, sdk_log, out_dir, ver_app=ver_app, loai_app=loai_app,
                        bo_qua=bo_qua_plan))
    muc.append(_ram())
    return {"ok": all(m["trang_thai"] != LOI for m in muc), "muc": muc, "sdk": sdk, "nhanh": nhanh}


def in_bang(kq: dict, log_fn) -> None:
    dau = {OK: "OK  ", LOI: "LOI ", CANH_BAO: "CHU Y"}
    for m in kq["muc"]:
        log_fn(f"  [{dau[m['trang_thai']]}] {m['ten']}: {m['chi_tiet']}")
        if m["viec_can_lam"]:
            log_fn(f"         -> {m['viec_can_lam']}")
    if kq.get("nhanh") == "nextgen":
        log_fn(f"Nhanh: checklist Next-Gen (SDK {kq['sdk']}) - lam theo sdk-check/WORKFLOW.md")
    elif tc_catalog.tab_ca_hai(kq.get("sdk") or ""):
        tab = tc_catalog.tab_ca_hai(kq["sdk"])
        log_fn(f"Nhanh: CA HAI (SDK {kq['sdk']}) - bo TC --tab {tab}, xong roi checklist Next-Gen theo "
               "sdk-check/WORKFLOW.md")
    log_fn("San sang chay." if kq["ok"] else "CHUA chay duoc - xu cac dong LOI truoc.")
