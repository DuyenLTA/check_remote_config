import json
import time

from rcr import bug_id_ads_lech_sheet as b

PKG = "com.a.b"
TRANG = """<div class="statchips"><a class="statchip"><span class="statchip-name">2. ID ads FO</span><span class="statchip-frac">38/40</span></a>
<a class="statchip"><span class="statchip-name">3. ID ads inapp</span><span class="statchip-frac">0/3</span></a></div>
<section id="leftover"><h2>ID có trong build, không có trong sheet</h2><ul class="notes"><li><code>ca-app-pub-1/111</code></li><li><code>ca-app-pub-1/222</code></li></ul></section>"""


def _audit(tmp_path, triage):
    (tmp_path / f"{PKG}-artifact.html").write_text(TRANG, encoding="utf-8")
    (tmp_path / f"{PKG}-triage.json").write_text(json.dumps({"triage": triage}, ensure_ascii=False), encoding="utf-8")


def _dong(section, label):
    return {"section": section, "label": label, "value": f"ca-app-pub-1/{label}", "note": "x"}


def test_gom_theo_muc_mot_bug_moi_muc_va_mot_bug_id_thua(tmp_path):
    _audit(tmp_path, {
        "không có trong build": [_dong("3. ID ads inapp", "banner_home"), _dong("3. ID ads inapp", "inter_home"),
                                 _dong("2. ID ads FO", "show_101_spl_a_banner")],
        # in-app co ma khong dung -> thua; FO / resume co ma chua load -> khong bug (load high -> thuong)
        "có trong build, chưa thấy app dùng": [_dong("3. ID ads inapp", "native_chat"), _dong("4. ID ads resume", "501_aoa"),
                                               _dong("2. ID ads FO", "show_102_spl_n_inter_high")],
    })
    bugs = b.nhap_bug(PKG, "1.0.0 (1)", b.doc(PKG, out=tmp_path))
    tieu_de = [x["tieu_de"] for x in bugs]
    assert len(bugs) == 4
    # ban da co in-app (native_chat co trong APK): sheet ghi ma APK khong co -> thieu; co ma khong load -> thua
    inapp = [x for x in bugs if "ID ads inapp" in x["tieu_de"]]
    assert any(x["tieu_de"].startswith("Thiếu 2 ID ads inapp") and "(2/3)" in x["tieu_de"]
               and "banner_home, inter_home" in x["thuc_te"] for x in inapp)
    assert any(x["tieu_de"].startswith("Thừa 1 ID ads inapp: build có ID nhưng app không dùng")
               and x["thuc_te"] == "Có trong APK nhưng app không load: native_chat" for x in inapp)
    assert any("Thiếu 1 ID ads FO" in t and "(1/40)" in t for t in tieu_de)
    assert any(t.startswith("2 ID ads trong build không có trong sheet") for t in tieu_de)
    assert not any("resume" in t for t in tieu_de)
    assert not any("spl_n_inter_high" in x["thuc_te"] for x in bugs)
    assert [x["case"] for x in bugs] == ["ID-ADS-01", "ID-ADS-02", "ID-ADS-03", "ID-ADS-04"]


def test_ban_khong_lam_inapp_thi_thieu_toan_bo_khong_bug(tmp_path):
    _audit(tmp_path, {"không có trong build": [_dong("3. ID ads inapp", "banner_home"), _dong("3. ID ads inapp", "inter_home"), _dong("3. ID ads inapp", "native_chat")]})
    assert not any("inapp" in x["tieu_de"] for x in b.nhap_bug(PKG, "1.0.0", b.doc(PKG, out=tmp_path)))


def test_audit_cu_hon_luot_thi_khong_ra_bug(tmp_path):
    _audit(tmp_path, {"không có trong build": [_dong("3. ID ads inapp", "banner_home")]})
    assert b.nhap_bug(PKG, "1.0.0", b.doc(PKG, tu_luc=time.time() + 60, out=tmp_path)) == []


def test_khong_lech_khong_bug(tmp_path):
    (tmp_path / f"{PKG}-artifact.html").write_text('<section id="leftover"><li>Không có.</li></section>', encoding="utf-8")
    assert b.nhap_bug(PKG, "1.0.0", b.doc(PKG, out=tmp_path)) == []


def test_gop_khong_trung_va_thay_ban_cu():
    cu = [{"case": "EV-01"}, {"case": "ID-ADS-01", "tieu_de": "cũ"}]
    moi = [{"case": "ID-ADS-01", "tieu_de": "mới"}]
    assert b.gop(cu, moi, 25) == [{"case": "EV-01"}, {"case": "ID-ADS-01", "tieu_de": "mới"}]
    assert len(b.gop([{"case": str(i)} for i in range(25)], moi, 25)) == 25


def test_id_inapp_da_load_o_luot_do_thi_khong_thua(tmp_path):
    _audit(tmp_path, {"có trong build, chưa thấy app dùng": [_dong("3. ID ads inapp", "native_chat")]})
    da_thay = {"ca-app-pub-1/native_chat"}
    assert not any("inapp" in x["tieu_de"] for x in b.nhap_bug(PKG, "1.0.0", b.doc(PKG, out=tmp_path, da_thay=da_thay)))
    assert any("Thừa" in x["tieu_de"] for x in b.nhap_bug(PKG, "1.0.0", b.doc(PKG, out=tmp_path)))
