"""Dong quang cao toan man trong luc lai FO: ad test khong co node nut dong thi BACK sau khi cho du."""

from __future__ import annotations

import asyncio
from pathlib import Path

from rcr import fo_flow, ui_dump

from test_fo_steps import AD_TEST_KHONG_NUT


def nodes(xml):
    return ui_dump.app_nodes(ui_dump.parse_dump(xml))


def test_ad_test_khong_nut_dong_chi_back_sau_khi_cho_du():
    fo_flow._AD.clear()
    ns = nodes(AD_TEST_KHONG_NUT)
    assert fo_flow.nut_dong_ad("S", ns, bay_gio=100.0) is None
    assert not fo_flow.nen_back_ad_test("S", ns, bay_gio=100.0)
    assert fo_flow.nut_dong_ad("S", ns, bay_gio=105.0) is None
    assert not fo_flow.nen_back_ad_test("S", ns, bay_gio=105.0)
    assert fo_flow.nut_dong_ad("S", ns, bay_gio=110.0) is None
    assert fo_flow.nen_back_ad_test("S", ns, bay_gio=110.0)
    assert "S" not in fo_flow._AD


def test_ad_that_khong_nut_dong_khong_bao_gio_back():
    fo_flow._AD.clear()
    ns = nodes(AD_TEST_KHONG_NUT.replace("Quảng cáo thử nghiệm", "Sponsored"))
    for t in (100.0, 110.0, 130.0):
        assert fo_flow.nut_dong_ad("S", ns, bay_gio=t) is None
        assert not fo_flow.nen_back_ad_test("S", ns, bay_gio=t)


# Trang native full man chen giua cac trang onboarding (AIP936 1.9.0, Pixel 4, 02/11/2026): vuot khong qua,
# lai "di het luong" vuot trai ~40 lan. Phai cho het dem nguoc roi bam btnSkip, khong bam vao than ad / OPEN.
P = "com.aihomedesign.aihomedecor.designidea.aiinterior:id/"
NATIVE_FULL_OB = f"""<?xml version='1.0' encoding='UTF-8'?>
<hierarchy rotation="0">
  <node index="0" class="android.widget.FrameLayout" package="com.ai.app" resource-id="{P}viewPagerOnboarding"
        text="" content-desc="" bounds="[0,0][1080,2148]" clickable="false" enabled="true">
    <node index="0" class="android.widget.FrameLayout" package="com.ai.app" resource-id="{P}nativeAdView"
          text="" content-desc="" bounds="[0,0][1080,2148]" clickable="false" enabled="true">
      <node index="0" class="android.widget.FrameLayout" package="com.ai.app" resource-id="{P}ad_media"
            text="" content-desc="" bounds="[0,90][1080,2064]" clickable="false" enabled="true" />
      <node index="1" class="android.widget.Button" package="com.ai.app" resource-id="{P}ad_call_to_action"
            text="OPEN" content-desc="" bounds="[48,2076][1032,2148]" clickable="true" enabled="true" />
      <node index="2" class="android.widget.ImageView" package="com.ai.app" resource-id="{P}btnSkip"
            text="" content-desc="" bounds="[930,180][1051,301]" clickable="true" enabled="true" />
    </node>
  </node>
</hierarchy>"""


def test_native_full_trong_onboarding_bam_dung_nut_x():
    from rcr import fo_steps

    ns = nodes(NATIVE_FULL_OB)
    assert fo_steps.la_native_full_co_nut(ns, (1080, 2280))
    nut = fo_steps.find_close_native_full(ns, (1080, 2280))
    assert nut is not None and nut.resource_id == "btnSkip"


def test_native_full_dang_dem_nguoc_thi_cho():
    from rcr import fo_steps

    ns = nodes(NATIVE_FULL_OB.replace('resource-id="' + P + 'ad_media"\n            text=""',
                                      'resource-id="' + P + 'ad_media"\n            text="Skip in 4"'))
    assert fo_steps.la_native_full_co_nut(ns, (1080, 2280))
    assert fo_steps.find_close_native_full(ns, (1080, 2280)) is None


def test_trang_ob_thuong_khong_phai_native_full():
    from rcr import fo_steps

    ns = nodes(NATIVE_FULL_OB.replace("nativeAdView", "ctlContent"))
    assert not fo_steps.la_native_full_co_nut(ns, (1080, 2280))


def test_qua_native_full_bam_x_sau_khi_nut_dung_yen():
    import asyncio

    bam = []

    async def tap(client, serial, node):
        bam.append(node.resource_id)
    fo_flow._AD.clear()
    goc = fo_flow._tap
    fo_flow._tap = tap
    try:
        ns = nodes(NATIVE_FULL_OB)
        lan1 = asyncio.run(fo_flow._qua_native_full(None, "S", ns, (1080, 2280)))
        lan2 = asyncio.run(fo_flow._qua_native_full(None, "S", ns, (1080, 2280)))
    finally:
        fo_flow._tap = goc
    assert lan1 == ("cho native full man het dem nguoc", False)     # nut vua hien: doc lai cho chac
    assert lan2[0].startswith("dong native full man") and bam == ["btnSkip"]
    assert asyncio.run(fo_flow._qua_native_full(None, "S", nodes(NATIVE_FULL_OB.replace("nativeAdView", "x")),
                                                (1080, 2280))) == ("", True)
# Trang native full OB3 (ob3_show_button_skip=true) chan vuot: buoc vuot phai bam X `btnSkip` (AIP886 2.7.0).
OB3_SKIP = (Path(__file__).parent / "fixtures" / "uidump_ob3_native_full_nut_skip.xml").read_text(encoding="utf-8")
DOT_ACTIVE = ('<node index="9" text="" resource-id="x:id/dot" class="android.view.View" package="x" content-desc="" '
              'clickable="false" enabled="true" bounds="[147,1297][200,1318]" />'
              '<node index="10" text="" resource-id="x:id/dot" class="android.view.View" package="x" content-desc="" '
              'clickable="false" enabled="true" bounds="[220,1297][241,1318]" />')


def _buoc_vuot(monkeypatch, xml):
    taps, swipes = [], []

    async def tap(client, serial, x, y):
        taps.append((x, y))

    async def swipe(client, serial, direction, screen=None, ms=0):
        swipes.append(direction)

    monkeypatch.setattr(fo_flow.device_app, "tap", tap)
    monkeypatch.setattr(fo_flow.device_app, "swipe", swipe)
    did, advance = asyncio.run(fo_flow.do_step(None, "S", {"swipe": "left"}, nodes(xml), (1080, 2400)))
    return did, advance, taps, swipes


def test_native_full_co_nut_skip_thi_bam_x_khong_vuot(monkeypatch):
    did, advance, taps, swipes = _buoc_vuot(monkeypatch, OB3_SKIP)
    assert taps == [(1003, 228)] and swipes == [] and advance
    assert "native full" in did


def test_native_full_dang_dem_nguoc_thi_van_vuot(monkeypatch):
    dem = OB3_SKIP.replace('id/btnSkip"', 'id/btnTimeoutSkip"').replace(
        'content-desc="Next" checkable="false" checked="false" clickable="true"',
        'content-desc="Next" checkable="false" checked="false" clickable="false"')
    _did, _adv, taps, swipes = _buoc_vuot(monkeypatch, dem)
    assert taps == [] and swipes == ["left"]


def test_trang_ob_co_cham_chi_trang_khong_bam_btnskip(monkeypatch):
    # Trang OB thuong co nut Skip trung id: bam vao la nhay coc het onboarding -> van vuot.
    xml = OB3_SKIP.replace("</hierarchy>", f"{DOT_ACTIVE}</hierarchy>")
    assert fo_flow.fo_steps.onboarding_page(nodes(xml)) == 1
    _did, _adv, taps, swipes = _buoc_vuot(monkeypatch, xml)
    assert taps == [] and swipes == ["left"]


# Trang cau hoi SDK 3.6.2 (AIP862): Next khoa khi chua chon -> lai qua phai chon dap an dau, khong vuot mai.
OB_CAU_HOI = (Path(__file__).parent / "fixtures" / "uidump_ob_cau_hoi_chua_chon.xml").read_text(encoding="utf-8")


def test_trang_cau_hoi_chua_chon_thi_chon_dap_an_dau():
    node = fo_flow.dap_an_can_chon(nodes(OB_CAU_HOI))
    assert node is not None and node.text == "FR - Fun"


def test_trang_cau_hoi_da_chon_thi_khong_chon_lai():
    da_chon = OB_CAU_HOI.replace('clickable="true" enabled="false"', 'clickable="true" enabled="true"')
    assert fo_flow.dap_an_can_chon(nodes(da_chon)) is None
    assert fo_flow.dap_an_can_chon(nodes(OB3_SKIP)) is None


def test_paywall_revenuecat_chi_back_khong_bam_continue():
    # Paywall RevenueCat: nut X khong co node, chu "Continue" la nut MUA -> luat chi cho roi BACK.
    luat = fo_flow.rule_for("com.x.revcat.RevenueCatPaywallActivity", fo_flow.rules()["rules"])
    assert luat and luat["match"] == "RevenueCatPaywallActivity"
    assert {"key": "KEYCODE_BACK"} in luat["steps"]
    assert not any("tap" in b or "tap_close" in b or "tap_continue" in b for b in luat["steps"])


# Popup "AdMob native ad validator" (khong co trong cay UI) che nua tren / nua trai nut Next OB: bam giua nut la trung
# popup, lai FO lap 25 phut (vivo V2143, 12/11/2026). Bam goc duoi-phai, van nam trong nut.
OB_NUT_NEXT = ('<?xml version="1.0" encoding="UTF-8"?><hierarchy rotation="0">'
               '<node index="0" text="FR - Get Started" resource-id="x:id/btnNextOnboarding" '
               'class="android.widget.TextView" package="x" content-desc="" clickable="true" enabled="true" '
               'bounds="[554,1260][951,1363]" /></hierarchy>')


def test_bam_nut_tiep_tuc_o_goc_duoi_phai_ne_popup_validator(monkeypatch):
    taps = []

    async def tap(client, serial, x, y):
        taps.append((x, y))

    monkeypatch.setattr(fo_flow.device_app, "tap", tap)
    did, advance = asyncio.run(fo_flow.do_step(None, "S", {"tap_continue": True}, nodes(OB_NUT_NEXT), (1080, 2408)))
    assert advance and "tiep tuc" in did
    (x, y), = taps
    # Popup lan do che toi y=1294 (het ngang nut) va toi x=847 (lan Next hep [792,1260][951,1363]).
    assert 554 < x < 951 and 1294 < y < 1363
    assert 792 + (951 - 792) * 3 // 4 > 847


def test_ad_test_co_node_close_khong_back_ma_bam_close_sau_tran_dem_nguoc():
    # Dump that AIP892 2.2.0 inter style (vivo V2143 17/11/2026): Close da hien dau tick nhung cay UI van con chu "1"
    # canh nut. BACK khong dong ad nay -> phai cho qua TRAN_DEM_NGUOC roi bam dung chu Close.
    fo_flow._AD.clear()
    xml = (Path(__file__).parent / "fixtures" / "uidump_ad_test_video_close_con_so_dem_nguoc_cu.xml").read_text(
        encoding="utf-8")
    ns = nodes(xml)
    for t in (100.0, 110.0, 115.0):
        assert fo_flow.nut_dong_ad("S", ns, bay_gio=t) is None
        assert not fo_flow.nen_back_ad_test("S", ns, bay_gio=t)
    assert fo_flow.nut_dong_ad("S", ns, bay_gio=121.0) is None      # qua tran: thay nut, doc lai lan nua cho chac
    nut = fo_flow.nut_dong_ad("S", ns, bay_gio=122.0)
    assert nut is not None and nut.text == "Close"


def _qua_native_full_co_popup(monkeypatch, khung, dong=0):
    """Chay `_qua_native_full` 2 vong (vong 1 doc lai nut) voi popup validator `khung`; tra (ket qua, viec da lam)."""
    from rcr import device_app, popup_che_nut

    lam = []

    async def k(client, serial, package):
        return khung

    async def dong_validator(client, serial, package):
        lam.append("dismiss")
        return dong

    async def tap(client, serial, x, y):
        lam.append(("tap", x, y))

    async def swipe(client, serial, direction, screen=None, ms=0):
        lam.append(("swipe", direction))

    async def tap_node(client, serial, node):
        lam.append(("tap_tam", node.resource_id))
    monkeypatch.setattr(popup_che_nut, "khung", k)
    monkeypatch.setattr(popup_che_nut, "dong_validator", dong_validator)
    monkeypatch.setattr(device_app, "tap", tap)
    monkeypatch.setattr(device_app, "swipe", swipe)
    monkeypatch.setattr(fo_flow, "_tap", tap_node)
    fo_flow._AD.clear()
    ns = nodes(NATIVE_FULL_OB)
    asyncio.run(fo_flow._qua_native_full(None, "S", ns, (1080, 2280)))
    return asyncio.run(fo_flow._qua_native_full(None, "S", ns, (1080, 2280))), lam


def test_native_full_popup_che_kin_nut_x_thi_dismiss_khong_bam_tam(monkeypatch):
    ket, lam = _qua_native_full_co_popup(monkeypatch, [(0, 0, 1080, 465)], dong=1)
    assert ket == ("dong popup validator che nut X native full", False) and lam == ["dismiss"]


def test_native_full_popup_che_kin_dismiss_khong_duoc_thi_vuot_trai(monkeypatch):
    ket, lam = _qua_native_full_co_popup(monkeypatch, [(0, 0, 1080, 465)], dong=0)
    assert ket[0].endswith("vuot sang left") and lam == ["dismiss", ("swipe", "left")]


def test_native_full_popup_che_mot_phan_thi_bam_diem_ngoai_popup(monkeypatch):
    nut = fo_flow.fo_steps.find_close_native_full(nodes(NATIVE_FULL_OB), (1080, 2280), cho_dem_nguoc=False).bounds
    giua_y = (nut.top + nut.bottom) // 2
    ket, lam = _qua_native_full_co_popup(monkeypatch, [(0, 0, 1080, giua_y)])     # che nua tren nut
    assert ket[0].startswith("dong native full man") and len(lam) == 1 and lam[0][0] == "tap"
    assert lam[0][2] >= giua_y


def test_toi_man_nhan_dich_dang_regex_nhu_buoc_ve_man():
    act = "com.x.presentation.activity.main.A872AIPAIPhotoVideoMakerMainActivity"
    assert fo_flow.toi_man("MainActivity|HomeActivity", act)
    assert fo_flow.toi_man("MainActivity", act)
    assert not fo_flow.toi_man("MainActivity|HomeActivity", "com.x.VslTemplate4QuestionActivity")
    assert not fo_flow.toi_man("Main[Activity", "com.x.UninstallActivity")      # regex hong: khong raise
