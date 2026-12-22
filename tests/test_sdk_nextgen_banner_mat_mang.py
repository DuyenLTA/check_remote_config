"""Do banner Home khi mat mang (HT-01): phai di toi Home CO mang, cho banner load, roi moi tat mang.

Tai hien AIP919 2.4.0 (22/12/2026): tool tat mang tu splash nen khong bao gio do duoc banner Home -> Sai gia.
App that: tat mang +5s adBannerState(Fail), +15s o AD bien mat; ~4s sau mat mang bat bottom sheet
"No Connection" che day man hinh. Chi mat o moc cuoi (>= 40s) con o AD moi la Sai.
Gia lap adb + dong ho: khong can may.
"""

import asyncio

import pytest

from rcr import net_ctl, sdk_nextgen_banner_mat_mang as bm

MAN = 'bounds="[0,0][1080,2408]"'
AD = '<node class="android.webkit.WebView" bounds="[0,2242][1080,2408]" />'
SHEET = '<node class="android.widget.TextView" text="No Connection" bounds="[339,1297][741,1364]" />'


def _xml(co_ad: bool, sheet: bool = False) -> str:
    return (f'<hierarchy><node class="android.widget.FrameLayout" {MAN} />'
            + (AD if co_ad else "") + (SHEET if sheet else "") + "</hierarchy>")


class May:
    """Dong ho + adb gia: ad bien mat sau `ad_het_sau` giay ke tu luc tat mang; sheet hien tu +4s toi khi bam BACK."""

    def __init__(self, ad_het_sau=15.0, ad_co_truoc=True, hong=None):
        self.hong, self.so_dump_hong = hong or (lambda dt: False), 0   # hong(dt) -> dump tra rong
        self.t, self.mang, self.t_tat, self.back, self.log = 0.0, True, None, False, []
        self.ad_het_sau, self.ad_co_truoc = ad_het_sau, ad_co_truoc

    def gio(self):
        return self.t

    async def ngu(self, s):
        self.t += s

    def _dt(self):
        return None if self.t_tat is None else self.t - self.t_tat

    def xml(self):
        dt = self._dt()
        if dt is None:
            return _xml(self.ad_co_truoc)
        if self.hong(dt):
            self.so_dump_hong += 1
            return ""
        return _xml(dt < self.ad_het_sau, sheet=dt >= 4 and not self.back)

    async def shell(self, serial, *args, **kw):
        self.log.append(args)
        self.t += 0.3                                   # moi lenh adb ton thoi gian
        if args[:2] == ("uiautomator", "dump"):
            return "dumped", "", 0
        if args[0] == "cat":
            return self.xml(), "", 0
        if args[:3] == ("input", "keyevent", "BACK"):
            self.back = True
        return "", "", 0

    async def _run(self, *a, **kw):
        return "", "", 0


def _chay(may, mp, ve_home=None, tmp=None, **kw):
    async def home():
        return True

    async def tat(client, serial):
        may.t_tat, may.mang = may.t, False
        return {"mang": "tat", "thong": False}

    async def bat(client, serial, cho=0):
        may.mang = True
        return {"mang": "bat", "thong": True}

    mp.setattr(net_ctl, "tat", tat)
    mp.setattr(net_ctl, "bat", bat)
    return asyncio.run(bm.chay(may, "S", "pkg", tmp, lambda *_: None, ve_home or home,
                               cho=may.ngu, gio=may.gio, **kw))


def test_ad_bien_mat_o_moc_cuoi_thi_khong_sai(tmp_path, monkeypatch):
    may = May(ad_het_sau=15)
    ra = _chay(may, monkeypatch, tmp=tmp_path)
    assert ra["banner_off_ket"] == "PASS"
    assert ra["banner_off_moc"]["5"]["co_ad"] is True       # +5s van con: chi la bang chung
    assert ra["banner_off_moc"]["10"]["co_ad"] is True
    assert ra["banner_off_moc"]["40"]["co_ad"] is False
    assert may.mang is True                                  # tra mang


def test_ad_con_o_moc_cuoi_moi_la_sai(tmp_path, monkeypatch):
    ra = _chay(May(ad_het_sau=999), monkeypatch, tmp=tmp_path)
    assert ra["banner_off_ket"] == "FAIL"


def test_chi_tat_mang_sau_khi_banner_home_load(tmp_path, monkeypatch):
    may = May()
    thu_tu = []

    async def home():
        thu_tu.append(("home", may.mang))
        return True

    _chay(may, monkeypatch, ve_home=home, tmp=tmp_path)
    assert thu_tu == [("home", True)] and may.t_tat is not None and may.t_tat > 0   # tat SAU khi ve Home


def test_khong_co_banner_truoc_khi_tat_mang_thi_khong_ket_luan(tmp_path, monkeypatch):
    ra = _chay(May(ad_co_truoc=False), monkeypatch, tmp=tmp_path)
    assert ra["banner_off_ket"] is None and "banner_off_loi" in ra
    assert ra.get("banner_off_moc") is None                  # khong tat mang khi khong co gi de do


def test_gap_bottom_sheet_thi_bam_back_roi_moi_dump(tmp_path, monkeypatch):
    may = May(ad_het_sau=999)
    ra = _chay(may, monkeypatch, tmp=tmp_path)
    assert may.back is True and ra["banner_off_moc"]["5"]["dong_sheet"] is True
    assert ra["banner_off_moc"]["40"]["co_ad"] is True       # sau khi dong sheet van dump dung


def test_loi_giua_luot_van_tra_mang(tmp_path, monkeypatch):
    may = May()
    shell_that = may.shell

    async def hong_sau_khi_tat(serial, *args, **kw):
        if may.t_tat is not None:
            raise RuntimeError("adb roi")
        return await shell_that(serial, *args, **kw)

    may.shell = hong_sau_khi_tat  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        _chay(may, monkeypatch, tmp=tmp_path)
    assert may.t_tat is not None and may.mang is True        # da tat thi phai bat lai


def test_phan_tich_dump_nhan_ra_o_ad_va_sheet():
    assert bm.co_o_ad(_xml(True)) and not bm.co_o_ad(_xml(False))
    assert bm.co_bottom_sheet(_xml(False, sheet=True)) and not bm.co_bottom_sheet(_xml(True))


def test_nhan_ra_o_ad_theo_resource_id_va_class_truoc_webview():
    def n(attrs):
        return f'<hierarchy><node class="android.widget.FrameLayout" {MAN} /><node {attrs} /></hierarchy>'

    # app khong dung WebView (hoac WebView nho/lech kich thuoc) van nhan ra qua id / class
    assert bm.co_o_ad(n('class="com.google.android.gms.ads.AdView" resource-id="" bounds="[100,2100][500,2200]"'))
    # khung banner rong (cao 0) hoac nut "btn_banner" be tin khong tinh la o AD
    assert not bm.co_o_ad(n('class="android.widget.FrameLayout" resource-id="com.x:id/banner_container" bounds="[0,2408][1080,2408]"'))
    assert not bm.co_o_ad(n('class="android.widget.Button" resource-id="com.x:id/btn_banner_close" bounds="[900,100][960,140]"'))
    # phuong an phu: WebView rong va thap
    assert bm.co_o_ad(n('class="android.webkit.WebView" resource-id="" bounds="[0,2242][1080,2408]"'))
    assert not bm.co_o_ad(n('class="android.webkit.WebView" resource-id="" bounds="[0,0][1080,2000]"'))   # WebView toan man


def _bc(**kw):
    return {"banner_off_ket": None, **kw}


def _row(ket="DO_TAY", ly="Cần nhìn màn hình — đo tay"):
    from rcr.sdk_nextgen_ket import kq
    return kq("HT-01", "Banner", ket, ly)


def test_cham_ht01_sai_khi_ad_con_o_moc_40s_kem_anh(tmp_path):
    bc = _bc(banner_off_ket="FAIL", banner_off_moc={"5": {"co_ad": True}, "40": {"co_ad": True, "gio_do_s": 41.2}})
    r = bm.cham_ht01(_row(), bc)
    assert r["ket"] == "SAI" and "40s" in r["ly_do"]
    assert any("shot-banner-off-40s.png" in b for b in r["bang_chung"]) and any("dump-banner-off-40s.xml" in b for b in r["bang_chung"])


def test_cham_ht01_khop_khi_het_o_ad(tmp_path):
    r = bm.cham_ht01(_row("KHONG_AP_DUNG", "Luồng tutorial không có banner"),
                     _bc(banner_off_ket="PASS", banner_off_moc={"40": {"co_ad": False, "gio_do_s": 40.8}}))
    assert r["ket"] == "KHOP" and any("shot-banner-off-40s.png" in b for b in r["bang_chung"])


def test_cham_ht01_khong_do_duoc_thi_giu_do_tay_kem_ly_do():
    r = bm.cham_ht01(_row(), _bc(banner_off_loi="Home không có ô banner sau 30s khi còn mạng"))
    assert r["ket"] == "DO_TAY" and "Home không có ô banner" in r["ly_do"]
    # khong co thong tin banner_off nao (luot cu) -> khong dong vao
    assert bm.cham_ht01(_row(), {}) == _row()
    # khong co banner o luong va khong do duoc -> van khong ap dung
    kad = _row("KHONG_AP_DUNG", "Luồng tutorial không có banner")
    assert bm.cham_ht01(kad, _bc(banner_off_loi="x")) == kad


def test_cham_thu_muc_ht01_chi_dung_banner_off_khong_dung_log_offline_kt01(tmp_path):
    import json
    from rcr import sdk_nextgen_cham
    from test_sdk_nextgen_cham import _thu_muc
    d = _thu_muc(tmp_path)
    bc = json.loads((d / "bang-chung.json").read_text("utf-8"))
    bc.update(banner_off_ket="FAIL", banner_off_moc={"40": {"co_ad": True, "gio_do_s": 41.0}})
    (d / "bang-chung.json").write_text(json.dumps(bc), "utf-8")
    r = next(x for x in sdk_nextgen_cham.cham_thu_muc(d, {})["ket_qua"] if x["ma"] == "HT-01")
    assert r["ket"] == "SAI" and "banner_off" in r["ly_do"]
    # lai FO hong khong lam SAI cua luot banner rieng thanh Do tay
    bc["fo_loi"] = "drive-fo-to-home không tới Home"
    (d / "bang-chung.json").write_text(json.dumps(bc), "utf-8")
    assert next(x for x in sdk_nextgen_cham.cham_thu_muc(d, {})["ket_qua"] if x["ma"] == "HT-01")["ket"] == "SAI"


def _cay(*nodes):
    return f'<hierarchy><node class="android.widget.FrameLayout" {MAN}>{"".join(nodes)}</node></hierarchy>'


def test_id_banner_chi_tinh_khi_cay_con_co_webview_hoac_nhan_quang_cao():
    # "header_view" khong phai adview (ranh gioi), du cao 200px
    assert not bm.co_o_ad(_cay('<node class="android.view.View" resource-id="com.x:id/header_view" bounds="[0,100][1080,300]"/>'))
    # banner quang ba / Premium trong app, khong co WebView/nhan Ad ben trong
    assert not bm.co_o_ad(_cay('<node class="android.widget.ImageView" resource-id="com.x:id/iv_banner" bounds="[0,1800][1080,2000]"/>'))
    assert not bm.co_o_ad(_cay('<node class="android.view.View" resource-id="com.x:id/banner_premium" bounds="[0,1800][1080,2000]">'
                               '<node class="android.widget.TextView" text="Go Premium" bounds="[0,1800][500,1900]"/></node>'))
    # khung banner_container chua WebView (hoac nhan Ad) -> la o AD
    assert bm.co_o_ad(_cay('<node class="android.widget.FrameLayout" resource-id="com.x:id/banner_container" bounds="[0,2200][1080,2408]">'
                           '<node class="android.webkit.WebView" bounds="[0,2200][1080,2300]"/></node>'))
    assert bm.co_o_ad(_cay('<node class="android.widget.FrameLayout" resource-id="com.x:id/adView" bounds="[0,2200][1080,2408]">'
                           '<node class="android.widget.TextView" text="Test Ad" bounds="[0,2200][100,2230]"/></node>'.replace("adView", "ad_view")))
    # khung rong khong co gi ben trong
    assert not bm.co_o_ad(_cay('<node class="android.widget.FrameLayout" resource-id="com.x:id/banner_container" bounds="[0,2200][1080,2408]"/>'))


def test_dump_that_aip919_online_co_o_ad_off90_khong():
    from pathlib import Path
    g = Path(r"C:\Users\hoang\Desktop\check_remote_config\out\aip919-91-kiem-lai-20261222")
    if not (g / "dump-online.xml").exists():
        pytest.skip("khong co dump that")
    assert bm.co_o_ad((g / "dump-online.xml").read_text("utf-8")) is True
    assert bm.co_o_ad((g / "dump-off90.xml").read_text("utf-8")) is False


def test_dump_hong_o_moc_cuoi_thi_khong_ket_luan_va_thu_lai_3_lan(tmp_path, monkeypatch):
    may = May(ad_het_sau=15, hong=lambda dt: dt >= 39)        # tu +39s dump nao cung rong
    ra = _chay(may, monkeypatch, tmp=tmp_path)
    assert ra["banner_off_ket"] is None and "40s" in ra["banner_off_loi"] and "hỏng" in ra["banner_off_loi"]
    assert ra["banner_off_moc"]["40"]["co_ad"] is None and may.so_dump_hong == 4      # 1 lan + 3 lan thu lai
    assert may.mang is True
    # cham_ht01 giu Do tay kem ly do
    r = bm.cham_ht01(_row(), ra)
    assert r["ket"] == "DO_TAY" and "dump mốc 40s hỏng" in r["ly_do"]


def test_dump_hong_roi_ok_o_lan_thu_lai_van_do_duoc(tmp_path, monkeypatch):
    may = May(ad_het_sau=15)
    goc = may.xml
    dem = {"n": 0}

    def xml():
        if may.t_tat is not None and may.t - may.t_tat >= 39 and dem["n"] < 2:
            dem["n"] += 1
            return "<hierarchy><node"                          # XML cut ngang
        return goc()

    may.xml = xml  # type: ignore[method-assign]
    ra = _chay(may, monkeypatch, tmp=tmp_path)
    assert ra["banner_off_ket"] == "PASS" and ra["banner_off_moc"]["40"]["co_ad"] is False


def test_dump_hong_o_moc_som_chi_ghi_lai_khong_chan(tmp_path, monkeypatch):
    may = May(ad_het_sau=15, hong=lambda dt: 4 <= dt < 12)     # moc +5s hong het ca 4 lan
    ra = _chay(may, monkeypatch, tmp=tmp_path)
    assert ra["banner_off_moc"]["5"]["co_ad"] is None
    assert ra["banner_off_ket"] == "PASS" and ra["banner_off_moc"]["40"]["co_ad"] is False
