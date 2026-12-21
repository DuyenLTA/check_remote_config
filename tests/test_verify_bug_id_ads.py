import json
import time

from rcr import bot_chay_claude, bot_jira_marker, bot_verify_jira as v, verify_bug_id_ads as vb

PKG = "com.a.b"


def _trang(tmp_path, leftover=(), triage=None, chips="38/40"):
    li = "".join(f"<li><code>{i}</code></li>" for i in leftover)
    (tmp_path / f"{PKG}-artifact.html").write_text(
        f'<span class="statchip-name">2. ID ads FO</span><span class="statchip-frac">{chips}</span>'
        f'<section id="leftover"><ul>{li}</ul></section>', encoding="utf-8")
    (tmp_path / f"{PKG}-triage.json").write_text(json.dumps({"triage": triage or {}}, ensure_ascii=False), encoding="utf-8")


BUG_NGOAI_SHEET = {"tieu_de": "App request 4 ID ads không có trong sheet thông số KT",
                   "thuc_te": "banner …/6372882943, …/9321681155; inter ca-app-pub-1/1882973596"}


def _verify(bug):
    return [{"key": "AIP805-63", "case": "ID-ADS-01", "bug": bug}]


def test_case_id_ads_chay_lai_duoc_bang_nhom_rieng():
    assert v.loai_case("ID-ADS-01") == "id_ads"
    assert v.loai_case("ID-ADS-1") is None
    chay, bo = v.phan_loai([{"key": "K-1", "case": "ID-ADS-01", "bug": {}, "loai_ban_goc": "release"}], "release")
    assert [u["key"] for u in chay] == ["K-1"] and not bo


def test_id_ngoai_sheet_van_con_tren_build_moi_la_fail(tmp_path):
    _trang(tmp_path, leftover=["ca-app-pub-1/6372882943"])
    kq = vb.gan_ket({"trang_thai": "XONG", "cases": []}, _verify(BUG_NGOAI_SHEET), PKG, 0, out=tmp_path)
    c = kq["cases"][0]
    assert c["verdict"] == "FAIL" and "6372882943" in c["thuc_te"]
    assert v.ket_luan(kq, {"case": "ID-ADS-01"}) == "FAIL"


def test_id_cua_bug_khong_con_lech_la_pass(tmp_path):
    _trang(tmp_path, leftover=["ca-app-pub-1/111"])
    kq = vb.gan_ket({"trang_thai": "XONG"}, _verify(BUG_NGOAI_SHEET), PKG, 0, out=tmp_path)
    assert kq["cases"][0]["verdict"] == "PASS"


def test_vi_tri_thieu_trong_build_con_thieu_la_fail(tmp_path):
    _trang(tmp_path, triage={"không có trong build": [
        {"section": "3. ID ads inapp", "label": "banner_home", "value": "ca-app-pub-1/555"}]})
    bug = {"tieu_de": "Thiếu 2 ID ads inapp", "thuc_te": "Vị trí: banner_home, inter_home"}
    assert vb.gan_ket({"trang_thai": "XONG"}, _verify(bug), PKG, 0, out=tmp_path)["cases"][0]["verdict"] == "FAIL"


def test_vi_tri_chi_con_chua_thay_app_dung_thi_khong_ket_luan(tmp_path):
    _trang(tmp_path, triage={"có trong build, chưa thấy app dùng": [
        {"section": "3. ID ads inapp", "label": "native_chat", "value": "ca-app-pub-1/777"}]})
    bug = {"tieu_de": "Thừa 1 ID ads inapp", "thuc_te": "Có trong APK nhưng app không load: native_chat"}
    c = vb.gan_ket({"trang_thai": "XONG"}, _verify(bug), PKG, 0, out=tmp_path)["cases"][0]
    assert c["verdict"] == "NEEDS_HUMAN" and "native_chat" in c["thuc_te"]


def test_khong_co_trang_audit_moi_thi_khong_ket_luan(tmp_path):
    _trang(tmp_path, leftover=["ca-app-pub-1/6372882943"])
    c = vb.gan_ket({"trang_thai": "XONG"}, _verify(BUG_NGOAI_SHEET), PKG, time.time() + 60, out=tmp_path)["cases"][0]
    assert c["verdict"] == "NEEDS_HUMAN" and c["thuc_te"] == vb.LY_DO_KHONG_AUDIT


def test_bug_khong_ghi_id_hay_vi_tri_thi_khong_ket_luan(tmp_path):
    _trang(tmp_path)
    c = vb.gan_ket({"trang_thai": "XONG"}, _verify({"tieu_de": "ID ads lệch"}), PKG, 0, out=tmp_path)["cases"][0]
    assert c["verdict"] == "NEEDS_HUMAN"


def test_prompt_verify_id_ads_chi_check_id_ads_khong_doi_rc():
    _, prompt = bot_chay_claude.lenh(PKG, "SER1", ["ID-ADS-01"], verify_bugs=_verify(BUG_NGOAI_SHEET))
    assert "audit-fanout" in prompt and "KHONG doi Remote" in prompt and "ID-ADS-01" in prompt
    assert "vung anh huong" not in prompt.lower()


def test_ung_vien_tu_jira_marker_giu_bug_day_du_hoac_lay_mo_ta():
    jira = [{"key": "AIP805-63", "link": "l", "summary": "S", "mo_ta": "inter …/1882973596",
             "marker": {"case": "ID-ADS-01", "loai_ban": "release", "package": PKG}}]
    cu = [{"key": "AIP805-63", "link": "l", "case": "ID-ADS-01", "bug": BUG_NGOAI_SHEET, "loai_ban_goc": "release"}]
    assert bot_jira_marker.gop(jira, cu)[0]["bug"] == BUG_NGOAI_SHEET
    assert "1882973596" in bot_jira_marker.gop(jira, [])[0]["bug"]["thuc_te"]
