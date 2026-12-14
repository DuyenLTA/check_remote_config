"""Chay lan luot nhieu case roi ghi report. Tach khoi cli_check de cli chi con
doc tham so va in JSON.

Doc lai baseline giua cac case khi can: `pm clear` sinh lai file config, ban cu
tro toi noi dung khong con nua - `run_case` tra ve baseline dang dung.
"""

from __future__ import annotations

import re
import time
from datetime import date
from pathlib import Path

from . import (
    audit_tom_tat,
    assert_tag,
    net_ctl,
    ad_positions,
    ad_units,
    case_evidence,
    fo_screens,
    assert_ads,
    case_run,
    chay_chuoi,
    log_moc,
    device_app,
    chay_lai,
    precond_android,
    precond_build,
    precond_guards,
    rc_json_lech,
    fo_flow,
    fo_ngon_ngu,
    luong_toan_bo,
    chia_luot_hang,
    chia_luot_leader,
    luot_file,
    mang_cham,
    rc_guards,
    rc_patch,
    report_data,
    report_html,
    tc_select,
)
from . import bo_case_thieu_cong_thuc as thieu_ct
from . import rating_cong_thuc
from . import ma_app_theo_package
from . import thoi_gian
from . import case_khong_tu_chay_van_len_report
from . import mang_cham_cua_so as cua_so_mod
from .adb_parsers import AdbError, AdbTransportError
from .models import RcError


# Case ra ket qua lo lung (khong PASS/FAIL) -> chay toi da bay nhieu lan (tinh ca lan dau).
# Tab SDK FO: ad load / fill / no-fill thay doi giua cac lan -> 3 lan (14 ngay: 5 case 3.6.1 chi ra ket qua o lan 3).
# Tab tinh nang (rating, widget, daily checkin, gen ngam...): chay lai MOT lan la du (user chot 16/11/2026).
# Tab SDK FO: toi da 2 lan (chay lai 1 lan). Truoc 09/12/2026 la 3: luot AIP886 2.9.0 (08/12) 9 case chay lai ton ~90
# phut, lan 3 hau het ra y het lan 2 (NEEDS_HUMAN / BLOCKED kho khong fill) - phan con mo do tay cuoi luot (5b) nhanh hon.
LAN_CHAY_LAI = 2
LAN_CHAY_LAI_TINH_NANG = 2
MA_SDK_RE = re.compile(r"^SDK\d", re.I)


def la_tab_sdk(key: str) -> bool:
    """Tab SDK FO: ten tab la so phien ban, hoac ma TC "SDK361-..." khong kem tab."""
    tab, co, _ma = key.partition("#")
    return bool(TAB_SDK_RE.search(tab)) if co else bool(MA_SDK_RE.match(key))


def so_lan_chay(key: str) -> int:
    """So lan chay toi da cua case trong mot vong: tab SDK FO giu LAN_CHAY_LAI, tab tinh nang chi chay lai mot lan."""
    return LAN_CHAY_LAI if la_tab_sdk(key) else min(LAN_CHAY_LAI, LAN_CHAY_LAI_TINH_NANG)


def so_lan_da_chay(cu: dict | None) -> int:
    """Tong so lan case da chay qua moi vong (lan dau + cac vong --gop) cua record cu."""
    if not cu:
        return 0
    return cu.get("so_lan_tong") or len(cu.get("lich_su_verdict") or []) or 1


def da_chay_du(key: str, cu: dict | None, code_nay: str) -> bool:
    """Case tab tinh nang da chay du so lan (user chot 16/11/2026: chay lai MOT lan) -> vong --gop khong chay lai nua.

    Do 17/11/2026 AIP893: tab rating chay 1 luot + 4 vong --gop (~2h20), NEEDS_HUMAN 11 -> 6 -> 4 -> 4 - hai vong cuoi
    khong doi duoc gi vi agent cu chay lai toi khi het NEEDS_HUMAN. Ngoai le: code tool da doi tu lan chay truoc (vua sua
    tool cho dung case nay) -> cho chay lai, dem lai tu dau. Tu 09/12/2026 ap ca tab SDK FO (AIP886 2.9.0: vong --gop
    chay lai 21 case ~45 phut, case con mo van y het) - cung code thi chay du 2 lan la thoi, phan con lai do tay."""
    if not cu:
        return False
    if not cu.get("code") or cu.get("code") != code_nay:
        return False
    return so_lan_da_chay(cu) >= so_lan_chay(key)


def _noop(_msg: str) -> None:
    pass


async def _try_restore(client, baseline, log_fn) -> None:
    """Case hong giua chung co the da ghi mot phan config - tra lai cho sach."""
    try:
        await rc_patch.restore(client, baseline)
    except Exception as exc:  # noqa: BLE001 - loi restore khong duoc che loi that
        log_fn(f"    (khong tra duoc config ve nguyen trang: {exc})")


def ghi_report(baseline, tc_info, records, app_label, report: str, log_fn=_noop) -> None:
    # Tieu de phai co ma app (AIP944): ten app khong du de biet la du an nao.
    nhan = ma_app_theo_package.gan_ma(app_label or baseline.package.split(".")[-1], baseline.package)
    data = report_data.page_data(baseline, tc_info, records, nhan)
    # Khoi "Check ID ads": audit cung ngay voi luot chay nay (khong co -> bao chua check).
    data["audit"] = audit_tom_tat.tim(baseline.package, ngay=date.today())
    page = report_html.build(data)
    path = Path(report)
    luot_file.ghi_nguyen_tu(path, page)
    log_fn(f"Report: {path} ({len(page) // 1024}KB)")


DUNG_GIUA_RE = re.compile(r"tool dừng ở bước")


def dung_giua_chung(result: dict) -> bool:
    """Case chua ra PASS/FAIL vi tool dung giua cac buoc: trang thai app khong phai cai case sau 'Tiep noi' can."""
    import json
    return result.get("verdict") not in ("PASS", "FAIL") and bool(
        DUNG_GIUA_RE.search(json.dumps(result.get("runs") or [], ensure_ascii=False)))


def ly_do_dau_chuoi_hong(chosen: dict, dau_hong: set[str]) -> str:
    """Case 'Tiep noi X' ma X da dung giua chung -> khong lai (lai cung chi ra NEEDS_HUMAN, ton 2-4 phut/case;
    AIP892 checkin 16/11/2026 R01-04 -> R01-05 -> R01-07). '' neu van chay."""
    m = fo_ngon_ngu.TIEP_NOI_RE.search(chosen.get("precondition") or "")
    if m and any(k.endswith(m.group(1)) for k in dau_hong):
        return (f"tiếp nối {m.group(1)} — case đó tool dừng giữa chừng nên trạng thái app không đúng; không lái, "
                "chạy lại cả chuỗi sau khi sửa / đo tay")
    return ""


def duong_chuoi(key: str, runnable: dict, toi_da: int = 15) -> list[str]:
    """Cac case tu dau chuoi toi `key` theo "Tiep noi": [R01-01, R01-02, ..., key]. Khong noi ai thi [key]."""
    ra = [key]
    for _ in range(toi_da):
        m = fo_ngon_ngu.TIEP_NOI_RE.search((runnable.get(ra[0]) or {}).get("precondition") or "")
        truoc = next((k for k in runnable if m and k.endswith(m.group(1)) and k not in ra), "")
        if not truoc:
            break
        ra.insert(0, truoc)
    return ra


def _key_an_toan(runnable: dict, wanted: str) -> str:
    """Ten case nguoi dung go -> key day du; go sai thi giu nguyen (vong lap se bao loi case do sau)."""
    try:
        return tc_select.pick(runnable, wanted)
    except Exception:           # noqa: BLE001 - chi de nhin truoc hang doi, khong duoc lam hong case dang chay
        return wanted


def ke_lai_chuoi(key: str, runnable: dict, con_lai: list[str], da_lai: set[str], bo_qua) -> list[str]:
    """Case `key` trong chuoi bi tool dung giua chung: tra cac case can LAI LAI TU DAU chuoi (dau chuoi chay rieng,
    pm clear) toi `key`, MOT lan cho moi chuoi; [] neu khong lai (khong co case sau noi tiep, da lai roi, chuoi co
    case lay ket qua luot truoc). AIP872 2.0.0 08/12/2026: checkin R01-05 ket o buoc 2 -> 9 case noi sau bi bo."""
    duong = duong_chuoi(key, runnable)
    sau = [k for k in con_lai if (m := fo_ngon_ngu.TIEP_NOI_RE.search((runnable.get(k) or {}).get("precondition")
                                                                       or "")) and key.endswith(m.group(1))]
    if len(duong) < 2 or not sau or duong[0] in da_lai or any(k in bo_qua for k in duong):
        return []
    return duong


def tu_bat_chuoi(runnable: dict, case_arg: str) -> bool:
    """Co case duoc chon ma precondition ghi 'Tiep noi <case khac>' -> can chay theo chuoi."""
    chon = {k.strip() for k in (case_arg or "").split(",") if k.strip()}
    return any(fo_ngon_ngu.TIEP_NOI_RE.search(c.get("precondition", "") or "")
               for k, c in runnable.items() if not chon or "all" in chon or k in chon or k.split("#")[-1] in chon)


async def run_cases(client, baseline, args, runnable, rows, tc_info, log_fn=_noop,
                    goc=(), bo_qua=frozenset(), luot=None) -> list[dict]:
    """Co RCR_CHIA_LUOT=1 va du case thi chia viec cho may helper (chia_luot_leader); khong thi chay nhu cu."""
    nguon = await chia_luot_leader.mo(args, runnable, tc_info, baseline, bo_qua, log_fn, client=client)
    try:
        return await _run_cases(client, baseline, args, runnable, rows, tc_info, log_fn, goc, bo_qua, luot, nguon)
    finally:
        if nguon is not None:
            await nguon.dong()


async def _run_cases(client, baseline, args, runnable, rows, tc_info, log_fn, goc, bo_qua, luot, nguon) -> list[dict]:
    """Chay lan luot cac case nguoi dung chi dinh (`--case a,b,c`).

    `goc`: record cua luot truoc (--gop / --tiep) - case chay lai de len theo key.
    `bo_qua`: key da co ket qua, khong chay lai (--tiep).
    `luot`: {"path", "meta"} - ghi file luot + report SAU MOI CASE, luot bi tat
    giua chung van con ket qua cac case da xong.
    """
    by_key = {r["key"]: r for r in rows}
    # Chay ca tab: case tool khong tu chay duoc van len report (NEEDS_HUMAN, cho cham tay), khong bien mat.
    them = case_khong_tu_chay_van_len_report.bo_sung(rows, args.case or "", {r.get("key") for r in goc})
    if them:
        log_fn(f"{len(them)} case của tab tool không tự chạy được → lên report chờ đo tay: "
               + ", ".join(r["key"].split("#")[-1] for r in them))
        goc = [*goc, *them]
    records = []
    may = await device_app.hang_may(client, baseline.serial)
    android = await precond_android.doc(client, baseline.serial)
    co_ket_qua = luot_file.da_xong(list(goc))
    goc_theo_key = {r.get("key"): r for r in goc}
    code_nay = luot_file.phien_ban_code()

    def luu(xong: bool = False) -> list[dict]:
        thoi_gian.dong_dau(records)    # moc gio that -> the "ca luot" tren report
        # Case hong vi loi chay khong duoc de len ket qua that cua luot truoc.
        moi = [r for r in records if not (r.get("loi_chay") and r["key"] in co_ket_qua)]
        # Report cho biet case chay may nao; record helper gop vao, xep lai theo --case. May helper cung ghi "may"
        # vao record cua minh (leader doc file cua no).
        if nguon is not None or getattr(args, "tro_giup", None):
            moi = [{**r, "may": baseline.serial} for r in moi]
        # Record helper hong vi loi chay cung khong duoc de len ket qua that cua luot truoc (--gop / --tiep).
        cua_helper = [r for r in (nguon.record_tro_giup() if nguon else [])
                      if not (r.get("loi_chay") and r["key"] in co_ket_qua)]
        tat_ca = luot_file.gop(list(goc), cua_helper, moi)
        if nguon is not None:
            tat_ca = chia_luot_leader.sap_theo_case(tat_ca, args.case, runnable)
        try:
            if luot:
                luot_file.ghi(luot["path"], luot["meta"], tat_ca, xong)
            if args.report and (records or xong):
                ghi_report(baseline, tc_info, tat_ca, args.app_label, args.report,
                           log_fn if xong else _noop)
        except OSError as exc:
            # Ghi giua luot hong (file bi khoa...) khong duoc giet ca luot: lan sau ghi lai.
            if xong or getattr(args, "tro_giup", None):
                # May helper: khong ghi duoc ma van danh dau don vi xong thi leader gop file cu thieu case nay.
                raise
            log_fn(f"    (chưa ghi được file lượt / report: {exc} — ghi lại ở case sau)")
        return tat_ca

    chuoi = bool(getattr(args, "chuoi", False))
    if not chuoi and not getattr(args, "khong_chuoi", False) and tu_bat_chuoi(runnable, args.case):
        # Quen --chuoi thi case "Tiep noi ... (khong clear data)" bi pm clear, ket qua ca chuoi sai (AIP892 checkin /
        # rating 16/11/2026, mat ~35 phut) -> bo TC co case Tiep noi thi tu bat.
        chuoi = True
        log_fn("Bộ case có case 'Tiếp nối' -> tự bật chế độ chuỗi (--chuoi)")
    gen_thieu: set[str] = set()   # loai gen (anh/video) case truoc bao chua co cong thuc -> bo case sau can no
    bo_thieu: set[str] = set()    # key case da bo vi thieu cong thuc (case 'Tiep noi' chung cung bo)
    dau_hong: set[str] = set()    # case tool dung giua chung (chua PASS/FAIL) -> case 'Tiep noi' no khong lai nua
    truoc_chuoi = None        # case vua chay (che do --chuoi): case sau "Tiep noi" no thi chay tiep tren app
    da_lai_chuoi: set[str] = set()   # dau chuoi da lai lai tu dau mot lan (case giua chuoi ket)
    hang = [] if nguon else [k.strip() for k in args.case.split(",") if k.strip()]
    while True:
        if not hang:
            hang = await nguon.lay_don_vi() if nguon else []     # luot chia: xin don vi ke tiep tu hang chung
            if not hang:
                break
            truoc_chuoi = None          # don vi moi khong noi tiep case cua don vi truoc
        if hang and getattr(args, "tro_giup", None) and not chia_luot_hang.con_song(Path(args.tro_giup)):
            log_fn("Leader đã kết thúc lượt -> helper dừng, không chạy tiếp các case còn lại của đơn vị")
            break
        wanted = hang.pop(0)
        key = wanted
        noi = False
        bat_dau = time.monotonic()   # thoi gian chay tung case -> report (user theo doi toc do luot)
        if wanted in bo_qua:
            # Kiem TRUOC pick: chay tiep ma bo TC / tab doi thi pick hong, record loi
            # se de mat ket qua da xong.
            log_fn(f"--- case {key}: đã có kết quả ở lượt trước, bỏ qua ---")
            continue
        try:
            # Ten case sai cung phai xu nhu case hong: bao loi o day la mat sach
            # ket qua cua nhung case da chay xong truoc do.
            key = tc_select.pick(runnable, wanted)
            if key in bo_qua:
                log_fn(f"--- case {key}: đã có kết quả ở lượt trước, bỏ qua ---")
                continue
            chosen = runnable[key]
            assert_tag.BAN_TAB.set(assert_tag.ban_chep(key))   # case chep tu tab cu: dong version theo tab
            cu = goc_theo_key.get(key)
            if da_chay_du(key, cu, code_nay):
                log_fn(f"--- case {key}: đã chạy {so_lan_da_chay(cu)} lần ({' → '.join(cu.get('lich_su_verdict') or [])})"
                       f" bằng code {code_nay}, không chạy lại nữa — giữ kết quả lượt trước, phần còn mở đo tay ---")
                continue
            log_fn(f"--- case {key} ---")
            row = by_key.get(key, {})
            if getattr(args, "khung", False):
                # Chi dung khung luot cho bo tu lai theo nhom (rcr-iaa / rcr-gen-ngam): KHONG dat config, khong
                # clear data, khong lai FO. `--no-actions` van lam ca ba cho TUNG case (IAA AIP892 16/11: 20+ phut).
                records.append(precond_android.record_khung(key, row, chosen)
                               | {"thoi_gian_s": 0, "noi_chuoi": False})
                luu()
                continue
            # Precondition doi phien ban Android may nay khong co (Android < 8.0 tren may Android 12): chay chi ra
            # ket qua cua nhanh khac -> BLOCKED ngay, khong chay / khong chay lai (user chot, AIP893 widget R03).
            tien_dk = fo_ngon_ngu.tien_dk_chuoi(key, runnable)
            chan = (precond_android.thieu_android(tien_dk, *android)
                    + precond_build.thieu_build(tien_dk, bool(getattr(args, "co_build_dev", False))))
            if chan:
                log_fn("    precondition không tạo được: " + "; ".join(chan) + " -> BLOCKED, không chạy")
                records.append(precond_android.record_blocked(key, row, chosen, chan)
                               | {"thoi_gian_s": round(time.monotonic() - bat_dau), "noi_chuoi": False})
                truoc_chuoi = None
                luu()
                continue
            bo = thieu_ct.ly_do_bo(chosen, gen_thieu, bo_thieu) if gen_thieu else ""
            if not bo:
                bo = ly_do_dau_chuoi_hong(chosen, dau_hong)
                if bo:
                    dau_hong.add(key)          # case sau 'Tiep noi' case nay cung bo (ca chuoi)
            if bo:
                log_fn("    " + bo)
                bo_thieu.add(key)
                records.append(thieu_ct.record_bo_qua(key, row, chosen, bo)
                               | {"thoi_gian_s": round(time.monotonic() - bat_dau), "noi_chuoi": False})
                truoc_chuoi = None
                luu()
                continue
            goto = "" if args.no_walk else _goto_cua(row.get("label", ""), row.get("feature", ""),
                                                      chosen["precondition"])
            # Tab tinh nang (rating / widget / daily checkin / IAA / gen ngam...): moi case lai qua FO vao TOI HOME
            # roi moi lam theo Action - chi tab SDK FO moi test o tutorial (user chot 12/11/2026; AIP892 rating
            # R01-R02 tool dung o man mo dau, 14 case phai do tay). Case noi chuoi giu nguyen man case truoc.
            home_mac_dinh = not goto and not args.no_walk and la_tab_tinh_nang(key)
            if home_mac_dinh:
                goto = fo_flow.rules().get("home_match", "MainActivity")
            # Ma vi tri ads noi san key cua case nam o man nao. Buoc Action cua
            # TC van bao "Hoan thanh luong FO den Home", nhung doc log o dung
            # man do la du - di tiep chi ton thoi gian.
            #
            # Lay vi tri tu CA HAI nguon: key ma case dat, va ma trong dong
            # Expected. Chi doc dong Expected thi case tat mot loat unit
            # (case 17: 10 unit) khong ra vi tri nao va phai di het luong.
            tokens = set(assert_ads.vi_tri_cua_case(
                {k for luot in chosen["runs"] for k in luot}))
            trong_cau = assert_ads.case_position(chosen["expects"])
            if trong_cau:
                tokens.add(trong_cau)
            man_can = (None if args.full_walk or luong_toan_bo.can_di_het(chosen["expects"], row.get("label", ""))
                       else fo_flow.man_sau_cung(tokens))
            # Precondition doi ad KHONG FILL: ep bang cach doi `id_*` sang mot
            # slot khong ton tai. Khong ep thi case chay duoi dung trang thai
            # tu nhien cua may, va ba case ta ba dieu kien khac nhau deu ra
            # cung mot ket qua (do 2026-09-28, case 22/23/24).
            ep = precond_guards.ep_duoc(chosen["precondition"])
            # Precondition doi ad VE MUON ("roi OB3 truoc khi 303 ve", "202 chua kip show o LFO2",
            # throttle): giu mang app theo man (Android 13+), kiem bang log sau khi chay.
            cham, man_cham = mang_cham.can_lam_cham(chosen["precondition"])
            them = precond_guards.khoa_ep_fail(tokens, baseline.configs) if ep else {}
            # "Ad ve muon": chan mang app THEO MAN (mang_cham_cua_so) tu truoc luc preload toi khi roi man dich.
            kh_cua_so = (cua_so_mod.ke_hoach(man_cham, cua_so_mod.id_cua_man(case_evidence.ung_vien_id(
                ad_units.cho_package(baseline.package), dict(baseline.configs)), man_cham))
                if cham and not ep and man_cham else None)
            if them:
                log_fn(f"  ép ad fail ({', '.join(ep)}): "
                       + ", ".join(f"{k}=…/{v.rsplit('/', 1)[-1]}" for k, v in them.items()))
            # Cong tac tong ads luon BAT lam nen (user chot 2026-10-03): sau
            # `pm clear` app fetch config moi co `enable_all_ads*=false` -> khong
            # ads nao chay, moi dong ve ads thanh "khong do duoc". Truoc do reset
            # mem giu cache cu (ads bat) nen khong ai thay. Key case tu ghi thi
            # case thang.
            nen = {k: "true" for k in rc_guards.NEN_ADS if k in baseline.configs}
            # Tab rating: config app can de toi duoc man cua case (rating_gen.yaml `ep_cau_hinh`), key case thang.
            # Khong mua sub (user chot 01/12/2026): xem 1 ads moi lan gen + du luot free - chi key app co tren server.
            ep_rating = ({k: v for k, v in rating_cong_thuc.KHONG_MUA_SUB.items() if k in baseline.configs}
                         | rating_cong_thuc.ep_cau_hinh(baseline.package)) if key.startswith("rating#") else {}
            if ep_rating:
                log_fn("  ép điều kiện tab rating: " + ", ".join(f"{k}={v}" for k, v in ep_rating.items()))
            runs = [nen | ep_rating | dict(luot) | them for luot in chosen["runs"]]
            # Report chi duoc co PASS/FAIL (user chot 2026-10-06): ket qua lo
            # lung (doc file trung luc SDK ghi, ad chua fill...) -> tu chay lai.
            lan_toi_da = so_lan_chay(key)
            toi_da = lan_toi_da + 1       # +1: cho lan xac nhan / phan xu FAIL
            tc_lech = rc_json_lech.lech({k: v for luot in chosen["runs"] for k, v in luot.items()},
                                        baseline.configs)
            for dong in tc_lech:
                log_fn("  CHU Y TC: " + dong)
            lich_su: list[str] = []
            # Ly do cac dong chua PASS/FAIL cua TUNG lan chay: so lieu de biet loai dong nao chay lai co ich
            # (ra PASS/FAIL o lan sau) va loai nao chay lai vo ich - rut ngan luot ma khong mat do chinh xac.
            lich_su_dong: list[list] = []
            click_truoc = 0
            dau_truoc = None
            # Dieu kien may nay khong tao duoc: chay lai van chay duoi trang thai tu nhien.
            thieu_co_dinh = _thieu_co_dinh(chosen["precondition"], may, fo_ngon_ngu.tien_dk_chuoi(key, runnable))
            result = None
            ro_gan_nhat = None
            # ID cua vi tri nam cung trong app (RC khong khai `id_*`) -> khong doi slot duoc:
            # chan domain quang cao bang Private DNS cho ca case, xong tra DNS cu ve.
            dns_cu = None
            tuong_lua_cu = None
            loi_cham = ""
            cua_so = None
            if kh_cua_so:
                try:
                    tuong_lua_cu = await mang_cham.bat(client, baseline.serial, baseline.package)
                    cua_so = cua_so_mod.CuaSo(client, baseline.serial, baseline.package, kh_cua_so)
                    cua_so.bat()
                    log_fn("  ad về muộn: " + cua_so_mod.mo_ta(kh_cua_so))
                except (RuntimeError, OSError, AdbError) as exc:
                    if isinstance(exc, AdbTransportError):
                        raise
                    loi_cham = f"không tạo được điều kiện ad về muộn: {exc}"
                    log_fn("  " + loi_cham)
            if ep and not them:
                dns_cu = await net_ctl.chan_ad(client, baseline.serial)
                log_fn(f"  ép ad không về: Private DNS {net_ctl.DNS_CHAN_AD} (RC không khai id_* của vị trí)")
            if chuoi:
                ly_do = (chay_chuoi.ly_do_khong_noi(truoc_chuoi, chosen, runs, ep)
                         or ("case giữ mạng ad theo màn phải chạy riêng" if tuong_lua_cu else ""))
                if ly_do:
                    log_fn(f"  chuỗi: chạy riêng ({ly_do})")
                else:
                    log_fn("  chuỗi: chạy tiếp trên app của case trước (không đặt lại config / không mở lại app)")
                    kq = None
                    try:
                        kq, baseline = await case_run.run_case(
                            client, baseline, runs, chosen["precondition"],
                            () if args.no_actions else chosen["actions"], chosen["expects"],
                            "" if home_mac_dinh else goto,
                            keep=False, out_dir=args.out_dir, dex=not args.no_dex_check,
                            log_fn=log_fn, man_can=man_can, user_state=chosen.get("user_state", ""),
                            ngon_ngu=fo_ngon_ngu.tim_theo_chuoi(key, runnable),
                            noi_tiep=await log_moc.bay_gio(client, baseline.serial), giu=True,
                        )
                    except (RcError, AdbError) as exc:
                        if isinstance(exc, AdbTransportError):
                            raise
                        log_fn(f"    chuỗi: lỗi ({exc})")
                    if kq is not None and chay_chuoi.nhan_duoc(kq):
                        result, noi, toi_da = kq, True, 0
                        lich_su.append(kq.get("verdict", ""))
                        lich_su_dong.append(chay_lai.dong_mo(kq))
                    else:
                        log_fn("    chuỗi: không nhận kết quả nối tiếp ("
                               + ((kq or {}).get("chuoi_khong_chac") or f"verdict {(kq or {}).get('verdict')}")
                               + ") -> chạy riêng case từ đầu")
            try:
                for lan in range(1, toi_da + 1):
                    try:
                        result, baseline = await case_run.run_case(
                            client, baseline, runs, chosen["precondition"],
                            () if args.no_actions else chosen["actions"], chosen["expects"], goto,
                            keep=args.keep, out_dir=args.out_dir, dex=not args.no_dex_check,
                            log_fn=log_fn, man_can=man_can, user_state=chosen.get("user_state", ""),
                            runtime=chosen.get("runtime", False),
                            ngon_ngu=fo_ngon_ngu.tim_theo_chuoi(key, runnable), giu=chuoi and not args.keep,
                        )
                    except (RcError, AdbError) as exc:
                        if isinstance(exc, AdbTransportError):
                            raise
                        if lan >= lan_toi_da:
                            if ro_gan_nhat is None:
                                raise
                            # Lan chay lai de xac nhan bi loi doc file (vd ngay sau
                            # pm clear) -> giu ket qua da do duoc, khong bao BLOCKED
                            # mat ca hai lan FAIL (do 2026-10-07, H202-006).
                            log_fn(f"    LOI (lan {lan}): {exc} -> giu ket qua lan truoc")
                            await _try_restore(client, baseline, log_fn)
                            result = ro_gan_nhat
                            break
                        log_fn(f"    LOI (lan {lan}): {exc} -> chay lai case")
                        await _try_restore(client, baseline, log_fn)
                        continue
                    v = result.get("verdict")
                    lich_su.append(v)
                    lich_su_dong.append(chay_lai.dong_mo(result))
                    if result.get("ad_click"):
                        # Moi may QA la may test AdMob (chot 29/10/2026): click khong phai
                        # traffic khong hop le, nhung app roi luong nen ket qua lan nay bo.
                        # Chay lai case dung mot lan; lan sau van click thi giu BLOCKED.
                        click_truoc += result["ad_click"]
                        if click_truoc == result["ad_click"] and lan < toi_da:
                            log_fn(f"    lan {lan}: {result['ad_click']} ad_click -> ghi lai, chay lai case")
                            continue
                        break

                    if v in ("PASS", "FAIL", "KEY_NOT_USED"):
                        ro_gan_nhat = result
                    if v not in ("PASS", "FAIL", "KEY_NOT_USED"):
                        ly_do = chay_lai.ly_do_khong_chay_lai(result, dau_truoc)
                        dau_truoc = chay_lai.dau_van(result)
                        if not ly_do and thieu_co_dinh:
                            ly_do = "precondition không tạo được: " + "; ".join(thieu_co_dinh)
                        if ly_do:
                            log_fn(f"    lan {lan}: verdict {v}, khong chay lai: {ly_do}")
                            break
                        if lan >= lan_toi_da:
                            break
                        log_fn(f"    lan {lan}: verdict {v} -> chay lai case")
                        continue
                    # FAIL chay MOT lan la du (user chot 24/10/2026, de luat "FAIL phai lap lai"
                    # 07/10): chay lai xac nhan lan nao cung ra y het, chi nhan doi thoi gian luot.
                    # Bang chung FAIL (config doc lai dung, log + anh) Claude soat o buoc 5d.
                    break
            finally:
                if dns_cu is not None:
                    await net_ctl.bo_chan_ad(client, baseline.serial, dns_cu)
                if cua_so is not None:
                    await cua_so.tat()
                    for dong in cua_so.lich:
                        log_fn(f"    giữ mạng theo màn: {dong}")
                if tuong_lua_cu is not None:
                    await mang_cham.tat(client, baseline.serial, tuong_lua_cu)
            if (result is not None and ro_gan_nhat is not None
                    and result.get("verdict") not in ("PASS", "FAIL", "KEY_NOT_USED")):
                # Het so lan ma lan cuoi khong ra ket luan (BLOCKED / chua cham duoc):
                # giu ket qua do duoc gan nhat, khong de mat no (do 2026-10-07, H202-006
                # FAIL roi lan cuoi NOT_VERIFIABLE -> report tung ghi NOT_VERIFIABLE).
                result = ro_gan_nhat
            if result is not None:
                result["lich_su_verdict"] = lich_su
                # Dem qua cac vong --gop: cung code thi cong don, code da doi (vua sua tool) thi dem lai tu dau.
                cu = goc_theo_key.get(key)
                truoc = so_lan_da_chay(cu) if cu and cu.get("code") == code_nay else 0
                result["so_lan_tong"] = truoc + len(lich_su)
                result["code"] = code_nay
                if len(lich_su) > 1:
                    result["lich_su_dong"] = lich_su_dong
                if click_truoc and not result.get("ad_click"):
                    # Lan chay lai sach click: giu dau vet de report van ghi ad_click.
                    result["ad_click_lan_truoc"] = click_truoc
                if "FAIL" in lich_su and "PASS" in lich_su:
                    result["khong_on_dinh"] = True
                    log_fn(f"    KHONG ON DINH qua cac lan: {', '.join(lich_su)}")
        except AdbTransportError:
            raise  # mat ket noi may: chay tiep la vo nghia
        except (RcError, AdbError, TimeoutError) as exc:
            # TimeoutError: het han cho khoa RC / hang chung (khoa_rc, khoa don vi) - cung la loi cua RIENG case nay.
            # MOT case hong khong duoc phep giet ca luot: 53 case chay 50 phut,
            # chet o case thu 14 la mat sach cong cua 13 case truoc.
            log_fn(f"    LOI: {exc}")
            await _try_restore(client, baseline, log_fn)
            truoc_chuoi = None
            records.append({**report_data.error_record(key, by_key.get(key, {}), str(exc)),
                            "loi_chay": True, "thoi_gian_s": round(time.monotonic() - bat_dau)})
            luu()
            continue
        # Precondition doi mot dieu kien may nay khong tao duoc (throttle bang
        # thong, mediation test mode): case KHONG duoc ra PASS im lang - no
        # chua he chay dung nhanh ma TC mo ta.
        thieu = _thieu_co_dinh(chosen["precondition"], may, fo_ngon_ngu.tien_dk_chuoi(key, runnable))
        if ep:
            # Dieu kien dat hay khong la do TRANG THAI THAT: kiem bang log, du
            # da ep hay khong. Ep roi ma ad van fill thi ep hong.
            don_vi = list(((result.get("runs") or [{}])[0].get("ads") or {})
                          .get("units", {}).values())
            vi = ", ".join(sorted(tokens)) or "vị trí của case"
            thuoc = [u for u in don_vi
                     if any(ad_positions._khop_vi_tri(u, t) for t in tokens)]
            if not thuoc:
                thieu = thieu + [f"{', '.join(ep)} — log không có request nào của {vi}, "
                                 "chưa biết ad có fill hay không"]
            elif not precond_guards.da_khong_fill(don_vi, tokens,
                                                  ad_positions._khop_vi_tri):
                thieu = thieu + [f"{', '.join(ep)} — lượt chạy này ad vẫn fill"]
            elif them:
                result["ep_ad_fail"] = f"ép fail bằng cách đổi `id_*` của {vi} sang slot trống"
            else:
                result["ep_ad_fail"] = (f"RC không khai `id_*` cho {vi} → chặn domain quảng cáo bằng Private DNS "
                                        f"{net_ctl.DNS_CHAN_AD} cả lượt (mọi vị trí đều không về ad); log xác nhận "
                                        "ad không fill")
        if cham and not ep:
            # Tao dieu kien chua du: chi nhan ket qua khi log cho thay ad that su ve muon.
            chua_dat, ghi_chu = mang_cham.kiem_dieu_kien(
                result.get("runs") or [], man_cham, tuong_lua_cu is not None, loi_cham,
                (cua_so_mod.mo_ta(kh_cua_so) + (" [" + "; ".join(cua_so.lich) + "]" if cua_so and cua_so.lich else ""))
                if kh_cua_so else "")
            thieu = thieu + chua_dat
            if ghi_chu:
                result["mang_cham"] = ghi_chu
        # FAIL cung vay: case chay sai nhanh thi FAIL chua chung minh gi ve app - FAIL gia
        # (Sorapix SDK353-OB3A-002 23/10/2026: doi 303 no-fill, ad 303 high1 van fill ->
        # dong "vung ad trong" FAIL).
        # Ca NEEDS_HUMAN cung vay: case chua chay dung nhanh thi "can nguoi xem" la
        # giao nham viec - nguoi xem cung khong tao duoc dieu kien do (Piclux NAT-004).
        if thieu and result.get("verdict") not in ("KEY_NOT_USED", "BLOCKED"):
            result["verdict"] = "BLOCKED"
            result["precondition_thieu"] = thieu
            log_fn("    precondition chua tao duoc: " + "; ".join(thieu) + " -> BLOCKED")
        if tc_lech:
            result["tc_lech"] = tc_lech
        log_fn(f"    verdict: {result['verdict']}")
        gen_thieu |= thieu_ct.loai_thieu(result)
        lai_chuoi = ke_lai_chuoi(key, runnable, [_key_an_toan(runnable, k) for k in hang],
                                 da_lai_chuoi, bo_qua) if chuoi and dung_giua_chung(result) else []
        if lai_chuoi:
            # Ket o giua chuoi co the do may (popup, man load cham): lai lai tu dau chuoi MOT lan roi moi bo cac case
            # noi sau. Ket qua lan lai de len lan nay (luot_file.gop: record sau thang).
            da_lai_chuoi.add(lai_chuoi[0])
            hang[:0] = lai_chuoi
            log_fn(f"    case {key} dừng giữa chừng -> lái lại cả chuỗi từ {lai_chuoi[0]} một lần "
                   f"({len(lai_chuoi)} case) trước khi bỏ các case nối sau")
        elif dung_giua_chung(result):
            dau_hong.add(key)
        records.append(report_data.case_record(key, by_key.get(key, {}), result)
                       | {"thoi_gian_s": round(time.monotonic() - bat_dau), "noi_chuoi": noi})
        luu()
        if chuoi:
            con_giu = not (result.get("config_bi_de") or result.get("verdict") in ("KEY_NOT_USED",))
            # Noi tiep thi config tren may van la config day du cua case truoc (case nay co the chi ghi mot phan).
            truoc_chuoi = (None if lai_chuoi else
                           chay_chuoi.moc_chuoi(key, truoc_chuoi["runs"] if noi and truoc_chuoi else runs, con_giu))
        if result.get("ad_click"):
            # May test AdMob: ad_click khong dung luot. Case giu BLOCKED kem so click
            # tren report, cac case sau van chay.
            log_fn(f"    case {key} van co {result['ad_click']} ad_click sau khi chay lai "
                   "-> BLOCKED, ghi vao report, chay tiep")

    if chuoi:
        await _try_restore(client, baseline, log_fn)     # che do chuoi giu config giua cac case -> tra mot lan cuoi
    return luu(xong=True)


# Ten tab SDK FO la so phien ban ("3.6.1", "SDK 3.5.4"); tab khac (rating, widget, daily checkin, Test Cases cua
# bo IAA / gen ngam...) la tab tinh nang -> test tu Home.
TAB_SDK_RE = re.compile(r"\d+\.\d+")


def la_tab_tinh_nang(key: str) -> bool:
    """Key case `<tab>#<ma>`: tab co ten khong phai so phien ban SDK. Key khong co tab -> False (khong doan)."""
    tab, co, _ = key.partition("#")
    return bool(co and tab.strip()) and not TAB_SDK_RE.search(tab)


def _goto_cua(nhan: str, nhom: str, precondition: str) -> str:
    """Man case can lai toi. NHAN cua chinh case thang ("#SDK361-R02-03 Question"): ten nhom dung chung ca cum
    ("R02 — splash gif lap ...") co chu "splash" lam target_for tra rong cho MOI case trong nhom -> case Question
    dung o splash (AIP886 31/10/2026). Nhan khong noi man nao moi xet nhom + precondition."""
    if fo_flow.target_for(nhan) or "spl" in nhan.casefold():
        return fo_flow.target_for(nhan)
    return fo_flow.target_for(f"{nhan} {nhom} {precondition}")


def _thieu_co_dinh(precondition: str, may: tuple[str, str] = ("", ""), chuoi: str = "") -> list[str]:
    """Dieu kien precondition may nay KHONG tao duoc (throttle, mediation test mode, sai hang may...).
    `chuoi`: precondition ca chuoi "Tiep noi ..." - doi may hang X o case goc thi case noi tiep cung doi."""
    thieu = precond_guards.khong_ep_duoc(precondition) + precond_guards.thieu_may(chuoi or precondition, *may)
    if fo_screens.can_qua_lfo_nhanh(precondition):
        # Precondition cho phep "di qua LFO2 nhanh HOAC throttle": fo_flow da qua
        # LFO nhanh va case_run da kiem bang log (ad LFO2 chua show) -> khong doi
        # throttle nua.
        thieu = [t for t in thieu if "throttle" not in t]
    return thieu
