"""Cham checklist SDK Next-Gen bang code: cung log -> cung ket qua, Sai dung cho.

Log that: Sorapix 1.6.0 (SDK FO 3.5.3) tren Pixel 6, 24/10/2026 - FO user moi
(chi giu event quang cao + screen_view + AperoAdmob) va 10 lan mo lanh.
Cac test "khong Sai/Khop gia" tai hien dung input reviewer da chay ra loi.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rcr import sdk_nextgen_cham, sdk_nextgen_cham_build as B, sdk_nextgen_cham_ev_3a as A
from rcr import sdk_nextgen_cham_ev_3b as C, sdk_nextgen_cham_muc4 as M, sdk_nextgen_events as E, sdk_nextgen_report
from rcr.models import RcError

FIX = Path(__file__).parent / "fixtures"
FO = (FIX / "sdk-nextgen-sorapix-fo.txt").read_text("utf-8")
KHOI_DONG = (FIX / "sdk-nextgen-sorapix-khoi-dong.txt").read_text("utf-8")
PKG = "com.ai.aiimage.aivideogenerator"
PROC = f"10-24 18:00:00.000  1500  1600 I am_proc_start: [0,7000,10557,{PKG},top-activity,{{x}}]"


def _ev(name, t, unit="111", fmt="interstitial", **p):
    key = "ad_unit_id" if name in ("ad_show", "ad_load") else "adunitid"
    body = ", ".join(f"{k}={v}" for k, v in {key: f"ca-app-pub-1/{unit}", "ad_format": fmt, **p}.items())
    m, s = divmod(t, 60)
    return f"10-24 18:{int(m):02d}:{s:06.3f}  100  200 V FA-SVC  : Logging event: origin=app,name={name},params=Bundle[{{{body}}}]"


def _app(tag, msg, t="18:00:01.000"):
    return f"10-24 {t}  7000  7000 D {tag}: {msg}"


def _chuoi(t0=1.0, unit="111", fmt="interstitial", paid=1, matched=1):
    ds = [_ev("track_ad_request", t0, unit, fmt)] + [_ev("track_ad_matched_request", t0 + 0.4, unit, fmt)] * matched
    ds += [_ev("ad_load", t0 + 0.5, unit, fmt, load_status="success", won_ad_source="AdMob", non_won_ad_source=""),
           _ev("ad_show", t0 + 2, unit, fmt, show_status="success")]
    ds += [_ev("paid_ad_impression", t0 + 2.1, unit, fmt, valuemicros="1500", currency="USD", precision="1",
               network="AdMob", ad_platform="admob", ad_source="AdMob")] * paid
    return ds


def _evs(ds):
    return E.doc_events("\n".join(sorted(ds)))


def _ket(rs, ma):
    return next(r for r in rs if r["ma"] == ma)


# ---------- log that ----------

def test_log_that_sorapix_ra_ket_qua_co_dinh():
    ev = E.doc_events(FO)
    chay = lambda: A.tat_ca(ev, E.loc(ev, "ad_load", thanh_cong=False)) + C.tat_ca(ev, [], None, [], False, False)
    ket = {r["ma"]: r["ket"] for r in chay()}
    assert ket == {"EV-01": "KHOP", "EV-02": "KHOP", "EV-03": "KHOP", "EV-04": "KHOP", "EV-05": "KHOP",
                   "EV-06": "DO_TAY", "EV-07": "DO_TAY", "EV-08": "KHOP", "EV-09": "KHOP", "EV-10": "KHOP",
                   "EV-11": "KHOP", "EV-12": "KHONG_AP_DUNG", "EV-13": "KHONG_AP_DUNG", "EV-20": "KHONG_AP_DUNG",
                   "EV-21": "KHONG_AP_DUNG", "EV-22": "KHOP", "EV-23": "KHONG_AP_DUNG", "EV-24": "DO_TAY",
                   "EV-25": "DO_TAY", "EV-26": "DO_TAY", "EV-27": "DO_TAY"}
    assert chay() == chay()  # cham hai lan cung log ra y het


def test_log_that_muc1_va_muc4():
    assert B.muc17(FO)["ket"] == "KHOP" and len(B.muc17(FO)["bang_chung"]) == 4
    assert len(B.chia_lan(KHOI_DONG)) == 10                     # dong `adbd ... log -t RCR_SDK` khong phai moc
    assert B.muc13(KHOI_DONG, PKG)["ket"] == "DO_TAY"           # lib cu khong in queued/ready
    assert B.muc15(KHOI_DONG, PKG)["ket"] == "KHONG_AP_DUNG"    # mediation khong co Meta
    assert M.med01(KHOI_DONG, PKG)["ket"] == "KHOP"
    ev = E.doc_events(FO)
    assert M.ev30(ev)["ket"] == "DO_TAY"                        # may test: valuemicros = 0
    assert M.ev31(ev)["ket"] == "KHOP" and M.hv02(FO)["ket"] == "KHOP"


def test_med01_dem_adapter_theo_ten_khong_theo_latency():
    """Cung adapter in lai moi lan mo lanh voi Latency khac -> van la 1 adapter."""
    pk = "com.ai.aiphoto.aivideo.creator.generator"
    log = "11-09 23:53:10.000  1837  1900 I ActivityManager: Start proc 111:" + pk + "/u0a1 for top-activity\n"
    for lat in (95, 86, 50):
        log += (f"11-09 23:53:12.000   111   111 D AperoAdmob: Adapter name: com.google.android.libraries.ads.mobile.sdk."
                f"MobileAds, State: COMPLETE, Description: ok, Latency: {lat}\n"
                f"11-09 23:53:12.000   111   111 D AperoAdmob: Adapter name: com.google.ads.mediation.facebook."
                f"FacebookMediationAdapter, State: COMPLETE, Description: , Latency: {lat // 10}\n")
    r = M.med01(log, pk)
    assert r["ket"] == "KHOP" and r["ly_do"].startswith("2 adapter")


# ---------- muc 3: Sai dung cho, khong Khop gia ----------

def test_unit_va_dinh_dang_chuan_hoa_qua_ten_param_khac_nhau():
    ev = _evs(_chuoi()).copy()
    ev[0]["params"]["ad_format"] = "INTERSTITIAL"
    assert {E.fmt(e) for e in ev} == {"interstitial"} and {E.unit(e) for e in ev} == {"111"}


def test_show_thieu_paid_la_sai():
    ev = _evs(_chuoi(paid=0))
    assert A.ev05(ev)["ket"] == "SAI" and _ket(C.tat_ca(ev, [], None, [], False, False), "EV-22")["ket"] == "SAI"


def test_matched_ban_hai_lan_la_sai():
    assert A.ev02(_evs(_chuoi(matched=2)))["ket"] == "SAI"


def test_show_va_request_trung_trong_mot_luot_la_sai():
    ds = _chuoi() + [_ev("track_ad_request", 1.1), _ev("ad_show", 3.0, show_status="success")]
    ev = _evs(ds)
    assert A.ev05(ev)["ket"] == "SAI"  # hai show khong duoc dung chung mot paid
    assert _ket(C.tat_ca(ev, [], None, [], False, False), "EV-22")["ket"] == "SAI"


def test_reload_khong_co_request_rieng_la_sai():
    ds = _chuoi() + [_ev("ad_load", 10, load_status="success", won_ad_source="AdMob", non_won_ad_source="")]
    assert A.ev01(_evs(ds))["ket"] == "SAI"


def test_request_id_rong_la_sai_vi_id_rong_khong_phai_thieu_request():
    """AIP872 2.1.0: native Question xin voi adunitid rong -> ad_load failed ad_unit_id rong (HttpError 400)."""
    ds = _chuoi() + [_ev("track_ad_request", 20, "", "native"),
                     _ev("ad_load", 20.1, "", "native", load_status="failed", error_code="2")]
    ds = [d.replace("ca-app-pub-1/,", ",").replace("ca-app-pub-1/}", "}") for d in ds]
    r = A.ev01(_evs(ds))
    assert r["ket"] == "SAI" and "adunitid rỗng" in r["ly_do"] and "không có track_ad_request riêng" not in r["ly_do"]


def test_banner_ad_show_ghi_sai_unit_so_voi_paid_la_sai():
    ds = _chuoi(fmt="banner")
    ds[3] = ds[3].replace("ca-app-pub-1/111", "ca-app-pub-1/999")
    assert A.ev05(_evs(ds))["ket"] == "SAI"


def test_precision_chu_va_network_null_la_sai():
    ds = [d.replace("precision=1", "precision=ESTIMATED").replace("network=AdMob", "network=null") for d in _chuoi()]
    r = A.ev08(_evs(ds))
    assert r["ket"] == "SAI" and "precision=ESTIMATED" in r["bang_chung"][0]


def test_value_khong_bang_micros_chia_trieu_la_sai():
    assert A.ev09(_evs(_chuoi() + [_ev("paid_ad_impression_value", 3.1, value="0.15", currency="USD")]))["ket"] == "SAI"
    assert A.ev09(_evs(_chuoi() + [_ev("paid_ad_impression_value", 3.1, value="0.0015", currency="USD")]))["ket"] == "KHOP"


def test_load_status_hoa_va_app_open_hien_sau_fo_dai_khong_sai_oan():
    ds = [d.replace("load_status=success", "load_status=SUCCESS") for d in _chuoi(fmt="app_open")]
    ds = [d.replace("18:00:03", "18:07:03") if "ad_show" in d or "paid" in d else d for d in ds]  # hien sau 7 phut
    assert C.chuoi("EV-25", "x", _evs(ds), "app_open", "do_tay")["ket"] == "KHOP"


def test_error_domain_vang_khong_sai_oan():
    f = _evs([_ev("ad_load", 1, load_status="failed", error_code="3", error_code_name="ERROR_CODE_NO_FILL")])
    assert A.tat_ca(f, f)[3]["ket"] == "KHOP"


def test_offline_loc_dung_loai_va_dung_app():
    tester = "x 7000 7000 E FOR_TESTER_LOAD_FAILURE: INTERSTITIAL - 123 - no net"
    # dong FOR_TESTER cua inter khong lam banner Khop
    assert C.loi_offline("EV-21", "x", [], tester, ("banner",), [], False)["ket"] == "DO_TAY"
    assert C.loi_offline("EV-24", "x", [], tester, ("interstitial",), [], False)["ket"] == "KHOP"
    # "no internet" cua he thong khong phai app chan request
    he_thong = PROC + "\n10-24 18:00:02.000  1000  1100 I ConnectivityService: no internet validated"
    assert not E.chan_khi_offline(he_thong, PKG)
    assert E.chan_khi_offline(PROC + "\n" + _app("AperoAdmob", "MobileAds ready but no internet"), PKG)
    assert C.loi_offline("EV-24", "x", [], "", ("interstitial",), ["FATAL EXCEPTION"], True)["ket"] == "SAI"
    assert C.loi_offline("EV-24", "x", [], "", ("interstitial",), [], True, mang_that_tat=False)["ket"] == "DO_TAY"


# ---------- muc 1 ----------

def test_thu_tu_khoi_tao():
    lan = lambda *ds: "\n".join(["10-24 18:00:00.000  5  5 I RCR_SDK : lan", PROC] + [_app("AperoAdmob", d) for d in ds])
    q, r = "runWhenReady: MobileAds initializing, queued (2)", "MobileAds ready, run 2 pending ad requests"
    assert B.muc13(lan(q, r) + "\n" + lan(r), PKG)["ket"] == "KHOP"
    assert B.muc13(lan(r, q), PKG)["ket"] == "SAI"
    assert B.muc13(lan(q, r, "UninitializedPropertyAccessException"), PKG)["ket"] == "SAI"
    assert B.muc13(lan(q), PKG)["ket"] == "DO_TAY"          # queued ma chua ready trong 10 s: cham hay treo?
    other = lan(q, r).replace("  7000  7000 D", "  9999  9999 D")  # app Apero khac tren may
    assert B.muc13(other, PKG)["ket"] == "DO_TAY"


def test_adapter_meta_theo_description_khi_khong_co_state():
    meta = "Adapter name: com.google.ads.mediation.facebook.FacebookMediationAdapter"
    assert B.muc15(PROC + "\n" + _app("AperoAdmob", meta + ", Description: , Latency: 120"), PKG)["ket"] == "KHOP"
    assert B.muc15(PROC + "\n" + _app("AperoAdmob", meta + ", Description: Initialization failed., Latency: 9"), PKG)["ket"] == "SAI"
    assert B.muc15(PROC + "\n" + _app("AperoAdmob", meta + ", State: COMPLETE"), PKG)["ket"] == "KHOP"


def test_loi_cua_app_khac_va_anr_cu_khong_tinh():
    log = PROC + "\n10-24 18:00:01.000  9999  9999 E AndroidRuntime: java.lang.NoClassDefFoundError: com.other.Foo"
    assert B.muc11(["ads-mobile-sdk.properties"], log, PKG)["ket"] == "KHOP"
    assert E.crash("10-24 18:00:01.000  1  1 I am_anr  : [0,7000,com.other.app,1,x]", PKG) == []
    assert E.crash(f"10-24 18:00:01.000  1  1 I am_anr  : [0,7000,{PKG},1,x]", PKG)


def test_preload_native_khong_lay_native_man_sau_cho_adactivity():
    # doi request 9424989134 len truoc screen_view AdActivity 111 ms (reviewer tai hien Sai gia)
    fo = FO.replace("18:08:51.911", "18:08:51.800")
    assert B.muc17(fo)["ket"] == "KHOP"


def test_sdk_cu_trong_apk_la_sai_min_sdk_chi_cham_lib():
    assert B.muc11(["META-INF/play-services-ads.properties"], "", PKG)["ket"] == "SAI"
    assert B.muc12({"com.apero.moduleads": 24, "com.apero.tutorialsdk.sample": 24})["ket"] == "KHOP"
    assert B.muc12({"com.apero.moduleads": 21, "com.apero.tutorialsdk.sample": 24})["ket"] == "SAI"
    assert B.muc12({"com.apero.moduleads": None, "com.apero.tutorialsdk.sample": 24})["ket"] == "DO_TAY"


# ---------- muc 4 ----------

def test_kt01_mat_mang():
    sau = "\n".join(_chuoi(30))
    assert M.kt01({"offline_roi_splash_s": 3.5, "offline_man": "LanguageActivity"}, "x", sau, PKG)["ket"] == "KHOP"
    assert M.kt01({"offline_roi_splash_s": None, "offline_man": "SplashActivity"}, "x", sau, PKG)["ket"] == "SAI"
    assert M.kt01({"offline_mang_that_tat": False}, "x", sau, PKG)["ket"] == "DO_TAY"
    assert M.kt01({"offline_roi_splash_s": 3.5}, "x", "", PKG)["ket"] == "DO_TAY"


def test_kt02_mang_cham_theo_timeout():
    assert M.kt02({"cham_roi_splash_s": 31.0, "cham_timeout_s": 30, "cham_timeout_key": "splash_timeout"}, "", PKG)["ket"] == "KHOP"
    assert M.kt02({"cham_roi_splash_s": 40.0, "cham_timeout_s": 30}, "", PKG)["ket"] == "SAI"
    assert M.kt02({"cham_roi_splash_s": 58.0}, "", PKG)["ket"] == "KHOP"   # khong khai timeout -> 60 s
    assert M.kt02({"cham_roi_splash_s": None}, "", PKG)["ket"] == "SAI"
    assert M.kt02({}, None, PKG)["ket"] == "DO_TAY"


# Log that AI Song 2.2.0 (SDK FO 3.7.0), Pixel 6, 28/10/2026, proxy 3 s + 8 KB/s: roi splash 74,5 s sau khi mo,
# nhung inter splash chi 60,0 s tinh tu request inter dau (14,5 s truoc do la UMP + khoi tao MobileAds).
_AISONG = "aisong.generator.creatsong.music"
_KT02_MO = ("10-28 11:46:06.375  1902  2779 I ActivityTaskManager: START u0 {act=android.intent.action.MAIN "
            "cat=[android.intent.category.LAUNCHER] flg=0x10000000 xflg=0x4 "
            f"cmp={_AISONG}/.presentation.splash.SplashActivity}} with LAUNCH_MULTIPLE from uid 2000")
_KT02_REQ = ("10-28 11:46:20.893  6366 28364 V FA-SVC  : Logging event: origin=app,name=track_ad_request,"
             "params=Bundle[{network_status=1, adunitid=ca-app-pub-4973559944609228/8542403210, ga_event_origin(_o)=app, "
             "ga_screen_class(_sc)=SplashActivity, ga_screen_id(_si)=4163825046757852587, ad_format=INTERSTITIAL, "
             "ad_platform=Admob}]")
_KT02_ROI = ("10-28 11:47:20.879  1902  3551 I ActivityTaskManager: START u0 {xflg=0x4 "
             f"cmp={_AISONG}/com.visionlab.tutorial.vsltemplate4.language.language1.VslTemplate4Language14Activity}} "
             "with LAUNCH_MULTIPLE from uid 10572")


def test_kt02_timeout_tinh_tu_request_inter_splash_khong_tu_luc_mo_app():
    bc = {"cham_roi_splash_s": 74.5}
    r = M.kt02(bc, "\n".join([_KT02_MO, _KT02_REQ, _KT02_ROI]), _AISONG)
    assert r["ket"] == "KHOP" and "inter splash 60.0s" in r["ly_do"] and "14.5s" in r["ly_do"]
    # inter splash tu request toi roi splash qua 60 s -> van Sai
    req_som = _KT02_REQ.replace("11:46:20.893", "11:46:10.000")
    assert M.kt02(bc, "\n".join([_KT02_MO, req_som, _KT02_ROI]), _AISONG)["ket"] == "SAI"
    # thieu request inter splash trong log -> khong suy duoc cua so, giu Sai theo tong thoi gian splash
    assert M.kt02(bc, "\n".join([_KT02_MO, _KT02_ROI]), _AISONG)["ket"] == "SAI"


_LINGO = "lingospeak.english.learnlanguage.speak"


def test_kt02_rom_khong_in_start_lay_moc_tu_displayed():
    # vivo V2143 (LingoSpeak 2.1.0, 09/11/2026): khong co dong START, chi co Displayed
    log = "\n".join([
        "11-09 17:52:51.780  1837  2192 I ActivityTaskManager: Displayed "
        f"{_LINGO}/.presentation.splash.SplashActivity: +1s245ms",
        "11-09 17:53:00.493 28339 30975 V FA-SVC  : Logging event: origin=app,name=track_ad_request,params=Bundle[{"
        "network_status=1, adunitid=ca-app-pub-4973559944609228/6379207096, ga_event_origin(_o)=app, "
        "ga_screen_class(_sc)=SplashActivity, ga_screen_id(_si)=7773236556658348938, ad_format=INTERSTITIAL, "
        "ad_platform=Admob}]",
        "11-09 17:54:00.807  1837  2192 I ActivityTaskManager: Displayed "
        f"{_LINGO}/com.visionlab.tutorial.vsltemplate4.language.language1.VslTemplate4Language14Activity: +407ms",
    ])
    r = M.kt02({"cham_roi_splash_s": 70.1}, log, _LINGO)
    assert r["ket"] == "KHOP" and "inter splash 59.9s" in r["ly_do"], r


def test_ev11_lay_ad_impression_o_luot_co_mang_khac_khi_fo_chi_co_ad_test():
    # LingoSpeak 2.1.0: FO chi 1 paid inter ad test (valuemicros 0, khong _ai); luot bat mang lai co native that + _ai
    fo = _evs([_ev("paid_ad_impression", 1, valuemicros="0.0")])
    khac = E.doc_events(
        "11-09 17:52:34.252 28339 30975 V FA-SVC  : Logging event: origin=am,name=ad_impression(_ai),params=Bundle["
        "{ga_event_origin(_o)=am, ga_screen_class(_sc)=VslTemplate4OnboardingActivity}]")
    assert _ket(A.tat_ca(fo, []), "EV-11")["ket"] == "SAI"
    assert _ket(A.tat_ca(fo, [], khac), "EV-11")["ket"] == "KHOP"


def test_ump_khong_form_la_ngoai_pham_vi_ev31_lech_nguon_la_sai():
    log = PROC + "\n" + _app("AdsConsentManager", "3: Publisher misconfiguration: no form(s) configured")
    assert {r["ket"] for r in M.kt05_06(log, PKG)} == {"KHONG_AP_DUNG"}
    ds = [d.replace(", ad_source=AdMob", ", ad_source=Meta") if "paid_ad_impression" in d else d for d in _chuoi()]
    assert M.ev31(_evs(ds))["ket"] == "SAI"


def test_hv02_app_open_ngay_sau_inter_la_sai():
    ds = _chuoi() + [_ev("ad_show", 10, "222", "app_open", show_status="success")]
    assert M.hv02("\n".join(sorted(ds)))["ket"] == "SAI"


# ---------- thu muc + cham tay + report ----------

def _thu_muc(tmp_path, muc=("1", "2", "3", "4")):
    (tmp_path / "bang-chung.json").write_text(json.dumps(
        {"package": PKG, "serial": "S1", "muc": list(muc), "apk_files": ["ads-mobile-sdk.properties"], "debuggable": True,
         "demo_min_sdk": {"com.apero.moduleads": 24, "com.apero.tutorialsdk.sample": 24}, "mo_lai_ms": [500, 700],
         "ad_click": {"log-fo.txt": 0}}), "utf-8")
    (tmp_path / "log-fo.txt").write_text(FO, "utf-8")
    (tmp_path / "log-khoi-dong.txt").write_text(KHOI_DONG, "utf-8")
    return tmp_path


def test_cham_thu_muc_cham_tay_cham_lai_va_report(tmp_path):
    d = _thu_muc(tmp_path)
    data = sdk_nextgen_cham.cham_thu_muc(d)
    assert data["ket_qua"] == sdk_nextgen_cham.cham_thu_muc(d)["ket_qua"]
    assert {r["ma"][:2] for r in data["ket_qua"]} >= {"1.", "HT", "EV", "KT", "ME", "CM", "HV", "RG"}
    sdk_nextgen_cham.cham_tay(data, "EV-07", "KHOP", "bấm native test ở OB1: 1 event_user_click_ads …3003051013",
                              buoc={"inter": "ok", "native": "ok", "banner": "khong:không có banner trong luồng"})
    r = _ket(data["ket_qua"], "EV-07")
    assert r["ket"] == "KHOP" and r["ket_code"] == "DO_TAY" and "đo tay" in r["cham_boi"]
    # cham lai tu log khong xoa dong do tay
    lai = sdk_nextgen_cham.giu_cham_tay(sdk_nextgen_cham.cham_thu_muc(d), data)
    assert _ket(lai["ket_qua"], "EV-07")["ket"] == "KHOP"
    with pytest.raises(RcError):
        sdk_nextgen_cham.cham_tay(data, "EV-07", "PASS", "x")
    with pytest.raises(RcError):
        sdk_nextgen_cham.cham_tay(data, "EV-99", "KHOP", "x")
    # checklist ghi "khong co thi N/A" (vd collapsible banner) -> do tay dua vao muc ngoai pham vi
    sdk_nextgen_cham.cham_tay(data, "HV-09", "KHONG_AP_DUNG", "banner Home log collapsible=false, app không có collapsible")
    assert _ket(data["ket_qua"], "HV-09")["ket"] == "KHONG_AP_DUNG"
    assert sdk_nextgen_cham.dem(data)["KHONG_AP_DUNG"] >= 1
    html = sdk_nextgen_report.render(data)
    assert "<title>SDK Next-Gen · " in html and 'data-v="todo"' in html and "Mục 4" in html


def test_lai_fo_loi_thi_sai_thanh_do_tay(tmp_path):
    d = _thu_muc(tmp_path, ("3",))
    bc = json.loads((d / "bang-chung.json").read_text("utf-8"))
    (d / "log-fo.txt").write_text("\n".join(_chuoi(paid=0)), "utf-8")
    bc["fo_loi"] = "drive-fo-to-home không tới Home"
    (d / "bang-chung.json").write_text(json.dumps(bc), "utf-8")
    assert all(r["ket"] != "SAI" for r in sdk_nextgen_cham.cham_thu_muc(d)["ket_qua"])


def test_dem_event_quang_cao_trong_log_mo_lanh(tmp_path):
    """RC tat ads (AIP920 1.6.0, 28/10/2026): 10 lan mo lanh khong co event quang cao -> bo luot FO."""
    from rcr import sdk_nextgen_thu_log as T
    co = tmp_path / "co.txt"
    co.write_text("V FA-SVC  : Logging event: origin=app,name=track_ad_request,params=Bundle[{adunitid=1/2}]\n"
                  "V FA-SVC  : Logging event: origin=app,name=ad_load,params=Bundle[{ad_unit_id=1/2}]\n"
                  "V FA-SVC  : Logging event: origin=app,name=adjust_id,params=Bundle[{x=1}]\n", "utf-8")
    khong = tmp_path / "khong.txt"
    khong.write_text("V FA-SVC  : Logging event: origin=app,name=tracking_install_adjust,params=Bundle[{x=1}]\n", "utf-8")
    assert T.dem_ads(co) == 2 and T.dem_ads(khong) == 0
    assert T.dem_ads(tmp_path / "khong-co.txt") == -1          # khong doc duoc -> khong bo FO


def test_dem_ads_may_khong_in_fa_svc_van_thay_ads_qua_ad_event_logger(tmp_path):
    """vivo V2143 (AI Song 2.3.0, 09/11/2026): 0 dong FA-SVC nhung app van xin/hien ads -> khong duoc bo FO."""
    from rcr import sdk_nextgen_thu_log as T
    log = tmp_path / "vivo.txt"
    log.write_text(
        "11-09 15:50:25.354 25370 25489 V FA      : Logging telemetry for logEvent from database\n"
        "11-09 15:50:26.337 25370 25370 I AdEventLogger: trackAdRequest adPlatform:Admob  - adUnitId: *****210"
        "  -  adType: INTERSTITIAL\n"
        "11-09 15:50:33.128 25370 25370 I AdEventLogger: trackAdShowSuccess - adUnitId: *****210  -  adType: "
        "interstitial  -  showStatus: success\n", "utf-8")
    assert T.dem_ads(log) == 2


def test_lai_fo_truyen_duong_dan_marks_tuyet_doi(tmp_path, monkeypatch):
    """Nexus AI 3.7.0 (28/10/2026): --out-dir tuong doi + _bash cwd=SCRIPTS -> script khong ghi duoc marks, FO hong."""
    import asyncio
    import contextlib
    from pathlib import Path
    from rcr import sdk_nextgen_thu_log as T

    goi: list[tuple] = []
    monkeypatch.setattr(T, "_bash", lambda serial, script, *a, timeout: (goi.append((script, a)), (True, ""))[1])

    async def _rong(*a, **k):
        return ("", "", 0)
    for ten in ("_moi", "_moc"):
        monkeypatch.setattr(T, ten, _rong)
    monkeypatch.setattr(T.device_app, "launch", _rong)
    monkeypatch.setattr(T.asyncio, "sleep", _rong)

    class _Client:
        shell = staticmethod(_rong)

    class _Ctx(contextlib.nullcontext):
        async def __aenter__(self):
            return None

        async def __aexit__(self, *a):
            return False
    monkeypatch.setattr(T, "GhiLog", lambda *a, **k: _Ctx())
    monkeypatch.chdir(tmp_path)
    asyncio.run(T.fo(_Client(), "S", "com.a.b", Path("out/sdk-x"), lambda s: None))
    marks = [a for script, args in goi for a in args if a.endswith("marks-fo.txt")]
    assert marks and all(Path(m).is_absolute() for m in marks)


def test_bo_luot_fo_thi_dong_dua_vao_fo_thanh_do_tay():
    from rcr.sdk_nextgen_ket import DO_TAY, KHONG_AP_DUNG, KHOP, SAI
    ket = [{"ma": "EV-07", "ket": KHOP, "ly_do": "khong ban trung"},     # Khop vi log FO rong -> khong tin
           {"ma": "HT-03", "ket": SAI, "ly_do": "thieu event"},
           {"ma": "EV-24", "ket": KHOP, "ly_do": "tu luot mat mang"},
           {"ma": "1.1", "ket": KHOP, "ly_do": "tu log mo lanh"},
           {"ma": "EV-12", "ket": KHONG_AP_DUNG, "ly_do": "app khong co"}]
    ra = {r["ma"]: r for r in sdk_nextgen_cham.bo_qua_fo(ket, "bỏ lượt FO")}
    assert ra["EV-07"]["ket"] == DO_TAY and ra["HT-03"]["ket"] == DO_TAY and "bỏ lượt FO" in ra["HT-03"]["ly_do"]
    assert ra["EV-24"]["ket"] == KHOP and ra["1.1"]["ket"] == KHOP and ra["EV-12"]["ket"] == KHONG_AP_DUNG


def test_top_doc_duoc_dumpsys_android_11_dau_hai_cham():
    """OPPO CPH2375 Android 11 (AI Video 4.3.0, 29/10/2026): `mResumedActivity: ActivityRecord{...}` (dau `:`),
    regex chi nhan `=` -> khong doc duoc man, KT-01/KT-02 ra SAI gia 'van dung o splash ()'."""
    from rcr import sdk_nextgen_thu_log as T
    a11 = "    mResumedActivity: ActivityRecord{ab2b72c u0 com.abc.app/com.visionlab.x.VslTemplate4LanguageActivity t9}\n"
    a12 = "  topResumedActivity=ActivityRecord{1f u0 com.abc.app/.MainActivity t3}\n"
    assert T._TOP.search(a11).group(1) == "com.visionlab.x.VslTemplate4LanguageActivity"
    assert T._TOP.search(a12).group(1) == ".MainActivity"


def test_loi_unparcel_cua_firebase_khong_tinh_la_thieu_lop():
    """FA doc extras Activity bang boot class loader roi tu catch: lop van co trong app (AI Video 4.3.0, 29/10/2026)."""
    from rcr.sdk_nextgen_events import loi_thieu_lop
    pkg = "com.abc.app"
    log = "\n".join([
        "10-29 23:27:40.000  1000  1100 I ActivityManager: Start proc 10850:com.abc.app/u0a1 for activity",
        "10-29 23:27:43.871 10850 18032 E Parcel  : java.lang.ClassNotFoundException: com.visionlab.x.VslTemplate4LanguageModel",
        "10-29 23:27:43.871 10850 18032 E Parcel  : Caused by: java.lang.NoClassDefFoundError: Class not found using the boot class loader; no stack trace available",
        "10-29 23:27:43.871 10850 18032 E FA      : Throwable caught in onActivityCreated: android.os.BadParcelableException: ClassNotFoundException when unmarshalling: com.visionlab.x.VslTemplate4LanguageModel",
        "10-29 23:27:44.000 10850 10850 E AndroidRuntime: java.lang.NoClassDefFoundError: Failed resolution of: Lcom/google/android/gms/ads/AdView;",
    ])
    ra = loi_thieu_lop(log, pkg)
    assert len(ra) == 1 and "AdView" in ra[0]


def test_aconfig_feature_flags_do_lop_android16_khong_tinh_la_thieu_lop():
    """vivo Android 13 (AI Song 2.3.0, 09/11/2026): FeatureFlagsImplExport do AconfigPackage roi catch, muc W."""
    from rcr.sdk_nextgen_events import loi_thieu_lop
    log = "\n".join([
        "11-09 15:50:24.000  1000  1100 I ActivityManager: Start proc 25370:com.abc.app/u0a1 for activity",
        "11-09 15:50:24.874 25370 25417 W FeatureFlagsImplExport: java.lang.NoClassDefFoundError: Class not found "
        "using the boot class loader; no stack trace available",
        "11-09 15:50:25.000 25370 25370 E AndroidRuntime: java.lang.NoClassDefFoundError: Failed resolution of: "
        "Lcom/google/android/gms/ads/AdView;",
    ])
    ra = loi_thieu_lop(log, "com.abc.app")
    assert len(ra) == 1 and "AdView" in ra[0]


def test_pangle_do_api_an_android_khong_tinh_la_thieu_lop():
    """LingoSpeak 2.2.0 (19/11/2026): com.pgl.ssdk do LoadedApk qua JNI, tu catch, in System.err muc W."""
    from rcr.sdk_nextgen_events import loi_thieu_lop
    log = "\n".join([
        "11-19 15:12:44.957  1693  1756 I ActivityManager: Start proc 3037:com.abc.app/u0a3142 for activity",
        '11-19 15:12:58.929  3037  3502 W System.err: java.lang.NoSuchMethodError: no non-static method '
        '"Landroid/app/LoadedApk;.createOrUpdateClassLoaderLocked(Ljava/util/List;)V"',
        "11-19 15:12:58.929  3037  3502 W System.err: \tat com.pgl.ssdk.ces.a.meta(Native Method)",
        "11-19 15:13:00.000  3037  3037 W System.err: java.lang.NoSuchMethodError: No virtual method "
        "loadAd(Lcom/google/android/gms/ads/AdRequest;)V",
    ])
    ra = loi_thieu_lop(log, "com.abc.app")
    assert len(ra) == 1 and "loadAd" in ra[0]


def test_preload_native_no_fill_roi_man_xin_lai_khong_tinh_la_preload_cham():
    # Linguza 2.5.0 (13/11/2026): OB4 xin native Question no fill, Question xin lai, ad ve +4.4s -> khong phai preload cham
    ds = [_ev("track_ad_request", 1.0, "222", "native"),
          _ev("ad_load", 3.0, "222", "native", load_status="failed", error_code="3", error_code_name="ERROR_CODE_NO_FILL"),
          _ev("screen_view", 6.0, "0", "x", ga_screen_class="QuestionActivity"),
          _ev("track_ad_request", 7.0, "222", "native"),
          _ev("ad_load", 10.3, "222", "native", load_status="success"),
          _ev("ad_show", 10.4, "222", "native", show_status="success")]
    assert B.muc17("\n".join(ds))["ket"] != "SAI"


def test_ev20_request_cua_lan_no_fill_truoc_khong_tinh_vao_luot_hien():
    # Banner Home Linguza 2.5.0: 3 lan request -> no fill, lan 4 request -> load -> show -> paid: du chuoi
    fail = lambda t: [_ev("track_ad_request", t, "333", "banner"),
                      _ev("ad_load", t + 1, "333", "banner", load_status="failed", error_code="3", error_code_name="ERROR_CODE_NO_FILL")]
    ds = fail(1.0) + fail(4.0) + fail(7.0) + _chuoi(t0=10.0, unit="333", fmt="banner")
    assert C.chuoi("EV-20", "x", _evs(ds), "banner", "ngoai")["ket"] == "KHOP"
    ds2 = fail(1.0) + _chuoi(t0=10.0, unit="333", fmt="banner") + [_ev("track_ad_request", 10.2, "333", "banner")]
    assert C.chuoi("EV-20", "x", _evs(ds2), "banner", "ngoai")["ket"] == "SAI"   # trung request trong chinh luot hien van Sai


def test_hv09_collapsible_false_khong_phai_collapsible_banner():
    adapter = "BannerAdmobAdapter"
    assert not M.co_collapsible(PROC + "\n" + _app(adapter, "banner loaded ad=185432425 collapsible=false"), PKG)
    assert M.co_collapsible(PROC + "\n" + _app(adapter, "banner loaded ad=1 collapsible=true"), PKG)


def test_ev06_banner_native_error_cua_lib_khong_tinh_sai():
    # Linguza 2.5.0 13/11: banner Home show failed chi co native_banner_error=ERROR_VIEW (thiet ke lib) -> khong Sai;
    # chua thu nhanh inter nen phai do tay.
    lib = _ev("ad_show", 5.0, "333", "banner", show_status="failed", native_banner_error="ERROR_VIEW")
    r = A.ev06(_evs([lib]))
    assert r["ket"] == "DO_TAY" and "native_banner_error" in r["ghi_chu"]
    inter_du = _ev("ad_show", 9.0, "111", "interstitial", show_status="failed", error_code="1", error_message="x")
    assert A.ev06(_evs([lib, inter_du]))["ket"] == "KHOP"
    inter_thieu = _ev("ad_show", 9.0, "111", "interstitial", show_status="failed")
    assert A.ev06(_evs([lib, inter_thieu]))["ket"] == "SAI"


def test_rg01_ban_co_bo_tc_phai_do_tay_khong_ngoai_pham_vi():
    # Sorapix 2.3.0 SDK 3.7.2 (19/11/2026): sheet TC co tab 3.7.2 ma RG-01 ra ngoai pham vi "khong co bo TC".
    assert M.rg01("3.7.2")["ket"] == "DO_TAY"
    assert M.rg01("3.7.2-alpha03")["ket"] == "DO_TAY"
    assert M.rg01("3.7.1")["ket"] == "KHONG_AP_DUNG"
    assert M.rg01(None)["ket"] == "KHONG_AP_DUNG"
