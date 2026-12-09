"""Lai app qua luong First Open toi man can cham.

May trang thai: doc man dang focus -> tim luat khop -> lam MOT buoc -> doc lai.
Nho da lam toi buoc nao cua tung man, nen man can nhieu thao tac (chon ngon ngu
ROI bam xac nhan) tien dan thay vi lap mai buoc dau.

Vi sao nhan man bang TEN ACTIVITY chu khong theo thu tu co dinh: user moi va
user cu di qua nhung man khac nhau; cung mot bo luat chay duoc ca hai, man nao
khong xuat hien thi luat do khong khop lan nao.

Luat de o `data/fo_flow.yaml` - them man moi la sua file, khong sua code.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from pathlib import Path

from . import device_app, fo_ngon_ngu, fo_steps, mang_cham_cua_so, popup_che_nut, ui_dump
from .fo_screens import (  # noqa: F401 - tai xuat cho cho goi cu
    MAN_THEO_MA,
    SCREEN_WORDS,
    THU_TU,
    man_cua_ma,
    man_sau_cung,
    target_for,
    thu_tu,
)
from .adb_parsers import AdbError
from .app_sandbox import guard

log = logging.getLogger(__name__)

DATA = Path(__file__).parent / "data" / "fo_flow.yaml"
# Nhip giua hai lan doc man. 2s -> 1s (do 2026-10-06: moi thao tac lai FO mat
# ~5s, trong do 2s la cho cung; dump UI da ton ~2s nen man kip doi).
POLL_SECONDS = 1.0
# Sau cu vuot SANG trang dich: doc lai som. OB3 co the tu chuyen trang sau 3s
# (`timer_auto_swipe=3`) ma mot lan dump UI tren Pixel 4 da mat 2.6-4s -
# cho them mot nhip POLL nua la de lo trang dich.
SETTLE_SECONDS = 0.8
# Vong poll lien tiep ma man khong doi va khong con buoc nao de lam -> coi nhu
# ket. Giu NGUONG THOI GIAN ~20s (splash tu load mat ~20s), khong giu so vong:
# nhip ngan lai ma giu 10 vong la bao ket oan luc splash chua xong.
STUCK_POLLS = int(20 / POLL_SECONDS)
DEFAULT_TIMEOUT = 180.0
# Nhip cho giua hai lan doc man theo TRANG THAI (activity dang focus, `dumpsys window displays` ~0,1s) thay vi
# ngu cung POLL_SECONDS: activity doi thi doc lai sau SAU_KHI_DOI (cho man moi ve xong), khong doi thi van cho du
# POLL_SECONDS nhu cu. Do 12/11/2026 vivo V2143: 1/4 thoi gian lai FO la ngu 1s.
NHIP_DOI = 0.25
SAU_KHI_DOI = 0.5
# Vuot lien tiep ma van dung o cung trang -> trang cuoi cua pager (tat OB1/OB2
# lam pager it trang hon so trang dich). Truoc day vuot ~540 lan toi het
# DEFAULT_TIMEOUT (do 2026-10-23, Sorapix SDK353-H202-008).
VUOT_KET_TOI_DA = 3
# Man chua tinh la "da ra khoi onboarding": quang cao chen giua, splash, chon ngon ngu.
CHUA_RA_KHOI = ("AdActivity", "Splash", "Language")


def rules() -> dict:
    import yaml

    return yaml.safe_load(DATA.read_text(encoding="utf-8")) or {}


# Doi quang cao chay het thoi gian roi moi bam dong (user 29/10/2026: bam som = cham vao ad = ad_click):
# moi quang cao (theo may) nho luc thay lan dau + vi tri nut dong lan doc truoc. Nut phai giu nguyen qua 2 lan
# doc lien tiep; con dem nguoc thi cho, qua TRAN_DEM_NGUOC (so trong creative bi doc nham la dem nguoc) thi thoi.
TRAN_DEM_NGUOC = 20.0                  # user 29/10/2026: 40s qua lau; inter thuong cho dong sau 5-15s
QUANG_CAO_MOI_SAU = 12.0              # khong doc AdActivity qua lau -> lan sau la quang cao khac
_AD: dict[str, tuple[float, object, float]] = {}    # serial -> (luc thay, bounds nut lan truoc, lan doc cuoi)


def nut_dong_ad(serial: str, nodes: list, bay_gio: float | None = None, tim=None):
    """Nut dong quang cao DA bam duoc an toan, hoac None (doc lai vong sau).
    `tim(nodes, cho_dem_nguoc=...)`: cach tim nut (mac dinh nut dong cua AdActivity)."""
    now = time.monotonic() if bay_gio is None else bay_gio
    bat_dau, truoc, cuoi = _AD.get(serial, (now, None, now))
    if now - cuoi > QUANG_CAO_MOI_SAU:
        bat_dau, truoc = now, None
    node = (tim or fo_steps.find_close_ad)(nodes, cho_dem_nguoc=now - bat_dau < TRAN_DEM_NGUOC)
    hien = node.bounds if node else None
    if node is None or hien != truoc:          # chua co nut / nut vua hien hoac doi cho -> doc lai cho chac
        _AD[serial] = (bat_dau, hien, now)
        return None
    _AD.pop(serial, None)
    return node


# Ad TEST ma khong doc duoc nut dong (X ve trong WebView, khong co node): cho het thoi gian toi thieu
# cua inter roi BACK. Chi ad test - ad that van chi bam dung nut dong (BACK tren inter that = ad_click).
CHO_BACK_AD_TEST = 9.0


def nen_back_ad_test(serial: str, nodes: list, bay_gio: float | None = None) -> bool:
    """Goi SAU `nut_dong_ad` tra None: True khi nen BACK de dong ad test khong co node nut dong."""
    if not fo_steps.la_ad_test(nodes):
        return False
    # Co node nut dong (chi dang "dem nguoc"): KHONG BACK, de `nut_dong_ad` bam khi qua TRAN_DEM_NGUOC. Creative video
    # WebView giu chu "1" cu canh Close sau khi da hien dau tick -> tuong con dem; BACK o giay 9 khong dong ad nay,
    # ad che man ~80s, hong ca doan lai sau (AIP892 2.2.0 inter style, vivo V2143 17/11/2026). Bam Close thi dong ngay.
    if fo_steps.find_close_ad(nodes, cho_dem_nguoc=False) is not None:
        return False
    now = time.monotonic() if bay_gio is None else bay_gio
    bat_dau = _AD.get(serial, (now, None, now))[0]
    if now - bat_dau < CHO_BACK_AD_TEST:
        return False
    _AD.pop(serial, None)
    return True


async def _qua_native_full(client, serial: str, nodes: list, screen) -> tuple[str, bool]:
    """Trang native full man trong app (chen giua cac trang OB): vuot khong qua -> cho het dem nguoc roi bam X.
    ("", True) khi khong phai trang do; buoc cua luat khong tien (advance=False) de lam lai sau khi dong."""
    if not fo_steps.la_native_full_co_nut(nodes, screen):
        return "", True       # khong phai / native full khong co nut X (trang OB3 vuot duoc): theo luat thuong
    node = nut_dong_ad(serial, nodes, tim=lambda ns, cho_dem_nguoc: fo_steps.find_close_native_full(
        ns, screen, cho_dem_nguoc))
    if node is None:
        return "cho native full man het dem nguoc", False
    # Popup "AdMob native ad validator" (may test) la cua so rieng, de len nut X o goc tren-phai: bam tam nut la trung
    # popup, trang dung yen, vong nay lap ~20 phut va co lan bam trung ad -> ad_click, case chay lai (AIP886 2.9.0,
    # Pixel 18311FDF60085N 08/12/2026). Bam diem cua nut nam ngoai moi popup; che kin -> Dismiss popup (kiem bang anh
    # chup), khong dong duoc thi vuot trai (cach da qua duoc trang nay).
    che = await popup_che_nut.khung(client, serial, node.package)
    if che:
        diem = popup_che_nut.diem_trong(node.bounds, che, popup_che_nut.DIEM_GIUA_TRUOC)
        if diem is None:
            if await popup_che_nut.dong_validator(client, serial, node.package):
                return "dong popup validator che nut X native full", False
            await device_app.swipe(client, serial, "left", screen)
            return "nut X native full bi popup che kin -> vuot sang left", False
        await device_app.tap(client, serial, *diem)
        return f"dong native full man ({node.label}, ne popup)", False
    await _tap(client, serial, node)
    return f"dong native full man ({node.label})", False


async def dong_ad_dang_che(client, serial: str, cho: float = 30.0) -> str:
    """Dong ad toan man con che sau case chi quan sat -> mo ta da bam, "" neu khong can/khong thay nut.

    Case chi co buoc quan sat khong qua `walk_to` nen inter cu nam do toi luc
    force-stop; trong luc tool doc log, GMA ghi 2 `ad_click` (do 2026-10-24,
    Lingix 6.4.0#16). Cung luat voi AdActivity cua walk_to: chi bam DUNG nut
    dong cua ad, khong BACK, khong bam mu - chua thay nut thi cho, het gio thi thoi.
    """
    het = asyncio.get_running_loop().time() + cho
    while True:
        _pkg, activity = await device_app.focus(client, serial)
        if "AdActivity" not in activity:
            return ""
        nodes = ui_dump.app_nodes(ui_dump.parse_dump(await ui_dump.dump(client, serial)))
        node = nut_dong_ad(serial, nodes)
        if node:
            await _tap(client, serial, node)
            return f"dong quang cao con che man ({node.label})"
        if nen_back_ad_test(serial, nodes):
            await client.shell(serial, "input", "keyevent", "KEYCODE_BACK")
            # AdActivity con focus ~1s sau BACK: goi lai ngay se BACK them lan nua -> thoat luon man cua app
            # (AIP885 Pixel 4 13/11/2026: 3 BACK lien tiep roi man prompt). Doi ad dong han (toi da 4s).
            for _ in range(8):
                await asyncio.sleep(0.5)
                if "AdActivity" not in (await device_app.focus(client, serial))[1]:
                    break
            return "dong quang cao test con che man bang BACK (nut X khong co node)"
        if asyncio.get_running_loop().time() >= het:
            return ""
        await asyncio.sleep(POLL_SECONDS)


async def cho_man_doi(client, serial: str, activity: str, toi_da: float) -> None:
    """Cho toi da `toi_da` giay (tung nhip NHIP_DOI), ve som khi activity dang focus khac `activity` - con cho them
    SAU_KHI_DOI de man moi ve xong (khong qua `toi_da`). Activity khong doi thi cho du `toi_da` nhu sleep cu."""
    da_cho = 0.0
    while da_cho < toi_da:
        nhip = min(NHIP_DOI, toi_da - da_cho)
        await asyncio.sleep(nhip)
        da_cho += nhip
        if da_cho >= toi_da:
            return
        _pkg, moi = await device_app.focus(client, serial)
        if moi and moi != activity:
            await asyncio.sleep(min(SAU_KHI_DOI, toi_da - da_cho))
            return


def toi_man(want: str, activity: str) -> bool:
    """Activity dang hien co phai man dich `want`: ten con (substring) hoac regex ("MainActivity|HomeActivity" - buoc
    `ve_man` cua cong thuc / iaa_khuon.chon). Truoc day chi so substring -> dich co "|" khong bao gio toi, tool lai tiep
    o Home toi het gio (AIP872 08/12/2026: chon khuon IAA het 150s, app bi BACK ra launcher)."""
    if want in activity:
        return True
    try:
        return bool(re.search(want, activity))
    except re.error:
        return False


def rule_for(activity: str, ruleset: list[dict]) -> dict | None:
    """Luat DAU TIEN co `match` nam trong ten activity."""
    return next((r for r in ruleset if r["match"] in activity), None)


def dap_an_can_chon(nodes: list):
    """Trang OB dang cau hoi (SDK 3.6.2) chua chon dap an: nut Next `...QuestionNext` bi khoa, vuot cung khong
    chuyen trang -> lai qua phai chon dap an dau tien truoc. Tra node dap an do, hoac None (khong phai trang cau
    hoi / da chon roi). Chi dung khi LAI QUA man, khong dung cho buoc Action cua case (case "vuot khi chua chon")."""
    nut = next((n for n in nodes if n.resource_id.endswith("QuestionNext") and n.visible), None)
    if nut is None or nut.enabled:
        return None
    return next((n for n in nodes if n.resource_id.endswith("QuestionAnswer") and n.visible), None)


async def _tap(client, serial: str, node) -> None:
    x, y = node.bounds.center
    await device_app.tap(client, serial, x, y)


async def do_step(client, serial: str, step: dict, nodes: list, screen) -> tuple[str, bool]:
    """Lam mot buoc. Tra (nhan viec da lam, co sang buoc ke khong).

    Buoc chon ngon ngu co the moi chi BUNG hang ra chu chua chon duoc gi - luc
    do phai lam lai chinh buoc do o vong sau, khong duoc sang buoc bam xac nhan.

    Buoc tap vao node khong ton tai thi bo qua - man do khong co nut ay, di tiep
    buoc sau con hon dung lai.
    """
    # Proxy vua mo mang ad (roi man dich): dung o man hung cho ad ve muon hien, khong bam qua truoc khi ad kip ve.
    await mang_cham_cua_so.cho_ad_ve_muon()
    if "wait" in step:
        await asyncio.sleep(step["wait"])
        return f"cho {step['wait']}s", True
    if "swipe" in step:
        nut = fo_steps.find_skip_native_full(nodes)
        if nut:
            # Native full chan vuot: vuot mai thi lap toi het gio (25 phut, AIP886 02/11/2026).
            await _tap(client, serial, nut)
            return f"bam X bo qua trang native full ({nut.label})", True
        direction = step["swipe"] or "left"
        await device_app.swipe(client, serial, direction, screen)
        return f"vuot sang {direction}", True
    if "key" in step:
        await client.shell(serial, "input", "keyevent", step["key"])
        return step["key"], True
    if "language" in step:
        # Case doi ngon ngu rieng (`fo_ngon_ngu.CHON`) thang luat mac dinh trong yaml.
        rieng = fo_ngon_ngu.CHON.get()
        lang, bien_the = rieng or (step["language"], "")
        targets = fo_steps.language_targets(nodes, lang, bien_the)
        if not targets:
            # Khong thay ngon ngu case doi: KHONG di tiep (bam Next la qua LFO bang ngon ngu khac, roi cham
            # noi dung sai khoi) - dung o day, walk_to bao ket kem man dang dung.
            return "", rieng is None
        await _tap(client, serial, targets[0])
        if len(targets) > 1:      # moi bung hang ra, chua chon duoc
            return f"bung hang {lang}", False
        return f"chon {bien_the or lang}", True
    if step.get("tap_continue"):
        node = fo_steps.find_continue(nodes, screen)
        if not node:
            return "", True
        # Popup "AdMob native ad validator" (may test) noi de len nua tren / nua trai nut Next cua OB va khong co
        # trong cay UI: bam giua nut la trung popup, app dung yen, vong lai FO lap toi het gio (vivo V2143 12/11/2026,
        # 25 phut). Bam diem trong nut nam ngoai moi popup (doc khung popup tu dumpsys) - `popup_che_nut`.
        x, y = await popup_che_nut.diem_bam(client, serial, node.package, node.bounds)
        await device_app.tap(client, serial, x, y)
        return f"nut tiep tuc ({node.label})", True
    if step.get("tap_close_ad"):
        node = nut_dong_ad(serial, nodes)
        if not node and nen_back_ad_test(serial, nodes):
            await client.shell(serial, "input", "keyevent", "KEYCODE_BACK")
            return "dong quang cao test bang BACK (nut X khong co node)", True
        if not node:
            return "", True   # chua thay nut dong: vong sau cho them roi tim lai, khong bam mu
        await _tap(client, serial, node)
        return f"dong quang cao ({node.label})", True
    if step.get("tap_close"):
        node = fo_steps.find_close(nodes)
        if not node:
            return "", True
        await _tap(client, serial, node)
        return f"dong ({node.label})", True
    target = step.get("tap") or {}
    node = fo_steps.find_node(nodes, target.get("resource_id", ""), target.get("text", ""))
    if not node:
        return "", True
    # Popup validator cung che duoc nut Next LFO2 (vivo 12/11/2026: bam trung popup, LFO2 dung toi het gio) -> ne.
    x, y = await popup_che_nut.diem_bam(client, serial, node.package, node.bounds, popup_che_nut.DIEM_GIUA_TRUOC)
    await device_app.tap(client, serial, x, y)
    return f"bam {node.label}", True


# Giua hai cu bam lien tiep khi qua LFO nhanh (giay). Do 2026-10-07: tap - tap -
# 0,4s - tap qua LFO1 -> LFO2 -> Next trong ~1,2s, 9/9 luot 202 ve SAU khi roi LFO2.
QUA_NHANH_GIUA = 0.15
QUA_NHANH_DOI_LFO2 = 0.5


# Toa do da tinh cho (serial, package): lan dau phai dump (~2,5s) moi biet hang
# ngon ngu nam dau - qua cham, ad LFO2 da kip show. Nho lai trong luot chay, cac
# lan sau bam NGAY khi vao LFO1. Hoc tu chinh app tren chinh may, khong gan tay.
_TOA_DO_LFO: dict[tuple[str, str], list[tuple[int, int]]] = {}


async def _bam_lien(client, serial: str, taps: list[tuple[int, int]]) -> None:
    *chon, nut = taps
    for i, (tx, ty) in enumerate(chon):
        if i:
            await asyncio.sleep(QUA_NHANH_GIUA)
        await device_app.tap(client, serial, tx, ty)
    await asyncio.sleep(QUA_NHANH_DOI_LFO2)
    await device_app.tap(client, serial, *nut)


async def _qua_lfo_nhanh(client, serial: str, nodes: list, rule: dict) -> str:
    """Chon ngon ngu + bam Next qua ca LFO1 lan LFO2 tu MOT lan dump.

    Case "202 da load nhung CHUA show o LFO2": 202 load xong ~2,3s sau khi vao
    LFO1 va show ngay khi vao LFO2. Lai tung buoc (dump ~2,5s + nghi 1s moi buoc)
    thi ~10s, 202 luon show o LFO2 -> case khong bao gio chay dung nhanh TC ta.

    Khong gan toa do cua app nao: hang ngon ngu va id nut Next lay tu luat
    `fo_flow.yaml`; hang bien the (English (US)...) bung ra ngay DUOI hang cha,
    cach mot buoc hang do tu chinh danh sach; nut Next o LFO2 nam cung cho LFO1.
    """
    lang = next((st["language"] for st in rule["steps"] if "language" in st), "")
    rieng = fo_ngon_ngu.CHON.get()
    if rieng:
        if rieng[1] != rieng[0]:
            return ""           # case doi bien the cu the: bam theo toa do chi lay bien the dau -> di duong thuong
        lang = rieng[0]
    nut_ids = [st["tap"]["resource_id"] for st in rule["steps"]
               if (st.get("tap") or {}).get("resource_id")]
    rows = sorted((n for n in nodes if n.resource_id == fo_steps.TITLE_ID and n.visible),
                  key=lambda n: n.bounds.top)
    row = next((n for n in rows if n.text.casefold().startswith(lang.casefold())), None)
    nut = next((n for rid in nut_ids for n in nodes if n.resource_id == rid and n.visible), None)
    buoc = [b.bounds.top - a.bounds.top for a, b in zip(rows, rows[1:]) if b.bounds.top > a.bounds.top]
    if not lang or row is None or nut is None or not buoc:
        return ""
    x, y = row.bounds.center
    taps = [(x, y)]
    if len(fo_steps.language_targets(nodes, lang)) > 1:        # hang bung -> bien the dau tien
        taps.append((x, y + min(buoc)))
    taps.append(nut.bounds.center)
    await _bam_lien(client, serial, taps)
    _TOA_DO_LFO["_moi"] = taps
    return f"qua LFO nhanh: chọn {lang} + bấm Next trong một lượt (để ad LFO2 chưa kịp show)"


async def walk_to(client, serial: str, package: str, target: str,
                  timeout: float = DEFAULT_TIMEOUT, log_fn=lambda _m: None,
                  vao_la_tra: bool = False, qua_lfo_nhanh: bool = False, chup=None,
                  dung_khi=None) -> dict:
    """Lai app cho toi khi activity chua `target`. Tra nhat ky duong di.

    `chup(activity, xml)`: goi moi lan doc man cua app (khong goi o AdActivity) - case_run giu dump + anh cua
    tung man DI QUA, dong Expected "OB2: 'FR - OB2 title'" cham duoc ca khi case lai tiep toi OB4.
    `dung_khi(nodes)`: dung (reached) ngay khi man thoa dieu kien, truoc khi bam gi o man do.

    Khong raise khi khong toi duoc: tra `reached=False` kem man dang dung va
    cac buoc da lam, de nguoi doc biet ket o dau.

    `vao_la_tra`: case can NHIN THEO THOI GIAN tren trang dich (so dem / nut X
    OB3 song vai giay) -> vuot tu trang lien truoc xong la tra ve NGAY, khong
    dump xac nhan (~2,5s mu dung luc so dem dang chay - do 2026-10-07, khung dau
    tien tre ~7s). Moc vao trang that lay tu log; khong vao duoc thi log khong co
    moc, case khong ra PASS/FAIL va duoc chay lai.
    """
    guard(serial, package)
    data = rules()
    ruleset, screen = data.get("rules") or [], await device_app.screen_size(client, serial)
    target = target or data.get("home_match", "MainActivity")
    trail: list[dict] = []
    progress: dict[str, int] = {}
    idle = 0
    waited = 0.0

    # "!X": di cho toi khi RA KHOI man X (dich cua buoc "Hoan thanh OB4").
    ra_khoi = target[1:] if target.startswith("!") else ""
    want_activity, _, want_page = target.partition("#")
    page = int(want_page) if want_page.isdigit() else 0
    # (trang vua vuot di, co vuot that) va dump truoc cu vuot - de nhan trang
    # dich khong co cham chi trang (OB3).
    vua_vuot, xml_truoc = (0, False), ""
    vuot_ket = 0

    while waited < timeout and idle < STUCK_POLLS:
        pkg, activity = await device_app.focus(client, serial)
        if ra_khoi and pkg == package and ra_khoi not in activity and not any(
                m in activity for m in CHUA_RA_KHOI):
            # "Hoan thanh OB4": man sau onboarding la gi (Question / paywall / Home) tuy config - toi day la xong.
            return {"reached": True, "activity": activity, "trail": trail}
        if toi_man(want_activity, activity) and not ra_khoi:
            if not page:
                return {"reached": True, "activity": activity, "trail": trail}
            # Cac trang OB dung chung activity -> vuot cho toi dung trang.
            xml = await ui_dump.dump(client, serial)
            nodes = ui_dump.app_nodes(ui_dump.parse_dump(xml))
            if chup:
                await chup(activity, xml)
            now = fo_steps.onboarding_page(nodes)
            if now == page:
                return {"reached": True, "activity": f"{activity} (trang {now})", "trail": trail}
            if not now and vua_vuot == (page - 1, True) and xml != xml_truoc:
                # OB3 la trang native full man, KHONG co cham chi trang (do tren
                # Pixel 4 + Pixel 7). Vua vuot tu trang lien truoc va man da doi
                # that -> dang o trang dich. Khong nhan thi roi xuong luat lai
                # chung, vuot tiep toi tan Home (do 2026-10-02, ca nhom OB3).
                return {"reached": True, "activity": f"{activity} (trang {page}, suy ra)",
                        "trail": trail}
            vuot_ket = vuot_ket + 1 if now and vua_vuot == (now, True) else 0
            if vuot_ket >= VUOT_KET_TOI_DA:
                return {"reached": False, "activity": f"{activity} (trang {now})", "trail": trail,
                        "reason": f"vuot {vuot_ket} lan van o trang {now}: day la trang cuoi, "
                                  f"khong co trang {page} (OB truoc do bi tat lam pager it trang hon?)"}
            vua_vuot = (0, False)
            if now and now > page:
                # Da QUA trang dich (app tu chuyen trang nhanh hon tool doc man).
                # Luat lai chung chi biet di toi -> roi xuong do la vuot toi tan
                # Home (do 2026-10-02, SDK350-OB3X-013). Dung lai, noi ro.
                return {"reached": False, "activity": f"{activity} (trang {now})", "trail": trail,
                        "reason": f"da qua trang {page}: app tu chuyen sang trang {now} "
                                  "truoc khi tool kip doc man (auto-swipe nhanh hon mot lan dump UI)"}
            dap_an = dap_an_can_chon(nodes) if now and now < page else None
            if dap_an is not None:
                # Trang cau hoi khoa vuot toi khi chon: chon dap an dau roi vong sau moi vuot (truoc day
                # vuot mai o trang 1 -> ca bo 3.6.2 AIP862 ket ~15 phut/case).
                await _tap(client, serial, dap_an)
                trail.append({"activity": activity.split(".")[-1], "did": f"chọn đáp án {dap_an.label}"})
                log_fn(f"      onboarding: chon dap an {dap_an.label} (trang cau hoi khoa vuot)")
                await asyncio.sleep(POLL_SECONDS)
                waited += POLL_SECONDS
                continue
            if now and now < page:
                vua_vuot, xml_truoc = (now, True), xml
                await do_step(client, serial, {"swipe": "left"}, nodes, screen)
                trail.append({"activity": activity.split(".")[-1], "did": f"vuot: trang {now} -> {now + 1}"})
                log_fn(f"      onboarding: vuot sang trang {now + 1}")
                if vao_la_tra and now + 1 == page:
                    return {"reached": True, "activity": f"{activity} (trang {page}, vừa vuốt tới)",
                            "trail": trail}
                nghi = SETTLE_SECONDS if now + 1 == page else POLL_SECONDS
                await asyncio.sleep(nghi)
                waited += nghi
                continue

        rule = rule_for(activity, ruleset)
        if rule is None:
            # Man la cua app khac ma khong co luat -> app bi day xuong duoi.
            if pkg and pkg != package:
                await device_app.launch(client, serial, package)
                trail.append({"activity": activity, "did": "mo lai app dich"})
            idle += 1
            await cho_man_doi(client, serial, activity, POLL_SECONDS)
            waited += POLL_SECONDS
            continue

        if qua_lfo_nhanh and any("language" in st for st in rule["steps"]):
            qua_lfo_nhanh = False                 # chi mot lan, lan sau lai binh thuong
            khoa = (serial, package)
            try:
                if khoa in _TOA_DO_LFO:
                    await _bam_lien(client, serial, _TOA_DO_LFO[khoa])
                    did = "qua LFO nhanh: bấm theo tọa độ đã học ở lượt trước (không dump)"
                else:
                    nodes = ui_dump.app_nodes(ui_dump.parse_dump(await ui_dump.dump(client, serial)))
                    did = await _qua_lfo_nhanh(client, serial, nodes, rule)
                    if did:
                        _TOA_DO_LFO[khoa] = _TOA_DO_LFO.pop("_moi")
            except AdbError:
                did = ""
            if did:
                trail.append({"activity": activity.split(".")[-1], "did": did})
                log_fn(f"      {activity.split('.')[-1]}: {did}")
                await asyncio.sleep(POLL_SECONDS)
                waited += POLL_SECONDS
                continue

        steps = rule["steps"]
        index = progress.get(rule["match"], 0)
        if index >= len(steps):
            if "repeat_from" not in rule:
                idle += 1
                await cho_man_doi(client, serial, activity, POLL_SECONDS)
                waited += POLL_SECONDS
                continue
            index = rule["repeat_from"]

        if "wait" in steps[index]:
            # Buoc CHO khong can cay node: khong dump (~2,6s) truoc khi cho. Man nay van duoc dump (chup, dung_khi,
            # native full, nut dong ad) o buoc ke ngay sau - buoc do moi can node.
            did, advance = await do_step(client, serial, steps[index], [], screen)
            progress[rule["match"]] = index + 1
            idle = 0
            trail.append({"activity": activity.split(".")[-1], "did": did})
            log_fn(f"      {activity.split('.')[-1]}: {did}")
            await cho_man_doi(client, serial, activity, POLL_SECONDS)
            waited += POLL_SECONDS
            continue

        try:
            xml = await ui_dump.dump(client, serial)
            nodes = ui_dump.app_nodes(ui_dump.parse_dump(xml))
            if chup and "AdActivity" not in activity:
                # Truoc khi bam: man nay dang hien dung noi dung - cham chu / mau tren man di qua.
                await chup(activity, xml)
            if dung_khi and dung_khi(nodes):
                # "Bam 'FR - Go'" ma app con o splash: lai toi khi nut / o lua chon hien thi dung lai, khong bam tiep.
                return {"reached": True, "activity": activity, "trail": trail}
            did, advance = await _qua_native_full(client, serial, nodes, screen)
            dap_an = None if did else dap_an_can_chon(nodes)
            if dap_an is not None and ("swipe" in steps[index] or steps[index].get("tap_continue")):
                # Nhu tren: trang cau hoi chua chon thi vuot / Next deu khong qua duoc.
                await _tap(client, serial, dap_an)
                did, advance = f"chon dap an {dap_an.label} (trang cau hoi khoa vuot)", False
            if not did:
                did, advance = await do_step(client, serial, steps[index], nodes, screen)
        except AdbError as exc:
            # Dump hong (uiautomator thinh thoang tra "null root node") - thu lai
            # chinh buoc do, dung nhay qua.
            did, advance = f"loi: {exc}", False
        progress[rule["match"]] = index + 1 if advance else index
        idle = 0 if did else idle + 1
        if did:
            trail.append({"activity": activity.split(".")[-1], "did": did})
            log_fn(f"      {activity.split('.')[-1]}: {did}")
        # `waited` dem theo vong (moi vong POLL_SECONDS) nhu cu: moc het gio / ket khong doi nghia.
        await cho_man_doi(client, serial, activity, POLL_SECONDS)
        waited += POLL_SECONDS

    _, activity = await device_app.focus(client, serial)
    return {"reached": False, "activity": activity, "trail": trail,
            "reason": f"khong toi duoc {target} sau {waited:g}s, dang dung o {activity}"}
