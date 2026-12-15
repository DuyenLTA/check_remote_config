"""Tach tin build cua dev: ma app, version, loai ban can cai; ma app -> package qua sheet KT."""

from __future__ import annotations

import openpyxl
import pytest

from rcr import build_ma_app as b


def _nhanh(tin):
    """Nhanh cham theo tin build (truoc 31/10/2026 trung voi loai ban cai)."""
    return "release" if b.la_next_gen(tin) else "debug"

# Hai tin that kenh build 27/10/2026 (bo mention ten nguoi).
TIN_REVERT = ("Bản build AIP882---AI-Video v4.3.0 (40) đã được hoàn thiện. Please check\n"
              "apply tutorial 3.6.1 (revert next-gen)\n"
              "https://drive.google.com/drive/folders/1AbC")
TIN_NEXT_GEN = ("Bản build ADA895-AI-Photoshoot v3.0.0 (22) đã được hoàn thiện. Please check\n"
                "apply next-gen, apply 3.7.0\n"
                "https://drive.google.com/drive/folders/9.9.9")


def test_tin_revert_next_gen_can_ban_debug():
    tin = b.tach(TIN_REVERT)
    assert tin == {"ma": "AIP882", "ten": "AI-Video", "version": "4.3.0 (40)",
                   "next_gen": False, "tutorial": "3.6.1", "sdk": True, "tinh_nang": []}
    assert _nhanh(tin) == "debug"


def test_tin_apply_next_gen_cai_ban_release():
    tin = b.tach(TIN_NEXT_GEN)
    assert (tin["ma"], tin["version"], tin["next_gen"], tin["tutorial"]) == \
        ("ADA895", "3.0.0 (22)", True, "3.7.0")   # khong lay so trong link
    assert _nhanh(tin) == "release"


@pytest.mark.parametrize("ghi_chu, loai", [
    ("", "debug"),                              # khong nhac next-gen -> debug chay duoc moi nhanh
    ("apply tutorial 3.7.0", "release"),        # tutorial 3.7.0 = Next-Gen
    ("apply tutorial 3.7.1-alpha01", "release"),  # 3.7.1 cung la Next-Gen (user chot 29/10/2026)
    ("apply tutorial 3.7.2", "debug"),
    ("apply tutorial 3.6.1", "debug"),
    ("revert next gen, tutorial 3.7.0", "debug"),
])
def test_loai_ban_theo_ghi_chu(ghi_chu, loai):
    tin = b.tach(f"Bản build AIP924---LingoSpeak v1.2.0 (12) đã được hoàn thiện.\n{ghi_chu}")
    assert _nhanh(tin) == loai


# Tin that kenh build 28/10/2026 - mau moi, khong con chu "Ban build".
TIN_MAU_MOI = ("**AIP922 v3.7.0 (30)** đã lên QA\n"
               "📦 Drive: https://drive.google.com/drive/folders/18m1\n"
               "🔥 Firebase: https://appdistribution.firebase.google.com/x/releases/2p6?utm_source=firebase-tools → 3 tester\n"
               "v3.7.0 (30) — tutorial-sdk/3.7.0@a3b62ba\n"
               "- Tutorial SDK 3.7.0 + ads-core 2.0.0\n"
               "- New: AI Hairstyle — Home card")


def test_tin_mau_moi_da_len_qa():
    tin = b.tach(TIN_MAU_MOI)
    assert tin == {"ma": "AIP922", "ten": "", "version": "3.7.0 (30)", "next_gen": None, "tutorial": "3.7.0",
                   "sdk": True, "tinh_nang": []}
    assert _nhanh(tin) == "release"


def test_mau_moi_khong_lay_version_app_lam_tutorial():
    tin = b.tach("AIP922 v2.1.0 (30) đã lên QA\nv2.1.0 (30) — tutorial-sdk/3.6.1@abc\n- Tutorial SDK 3.6.1")
    assert (tin["version"], tin["tutorial"]) == ("2.1.0 (30)", "3.6.1")
    assert _nhanh(tin) == "debug"


@pytest.mark.parametrize("tin", [
    "AIP922 v3.7.0 (30) đã lên QA",
    "[QA] New build ready: aip922 — 3.7.0(30)",
    "Build mới nè <@123> app AIP922, version v3.7.0 [30], link https://x/1.2.3 (9)",
    "📢 AIP922\nVersion: 3.7.0 (30)",
])
def test_doc_duoc_moi_kieu_viet(tin):
    t = b.tach(tin)
    assert (t["ma"], t["version"]) == ("AIP922", "3.7.0 (30)")


def test_co_ma_khong_co_version_thi_tach_ra_none_nhung_van_nhan_la_tin_app():
    assert b.tach("AIP922 lên QA rồi nhé") is None
    assert b.co_ma_app("AIP922 lên QA rồi nhé")
    assert not b.co_ma_app("<@1476079991161880668> ok nha https://drive.google.com/ABC123")
    assert b.co_ma_app("Bản build AIP922 đã xong") and b.co_ma_app("AIP922 4.3.0")
    assert not b.co_ma_app("AIP918")            # chi go ma app trong kenh: noi chuyen
    assert not b.co_ma_app("AIP918 check giúp chị cái")


@pytest.mark.parametrize("ghi_chu, loai", [
    ("- Tutorial SDK 3.7.0 + ads-core 2.0.0", "release"),
    ("apply tutorial 3.7.0-alpha03", "release"),
    ("apply next-gen", "release"),
    ("apply tutorial 3.7.1-alpha01, ads 2.0.1-alpha01 (next-gen)", "release"),
    ("apply tutorial 3.5.4", "debug"),
    ("apply 3.6.1", "debug"),
    ("Tutorial SDK 3.6.2", "debug"),
    ("tutorial-sdk/3.7.2@abc", "debug"),
    ("revert next-gen", "debug"),
])
def test_ban_sdk_chon_nhanh_theo_so_sdk(ghi_chu, loai):
    tin = b.tach(f"AIP922 v2.0.0 (5) đã lên QA\n{ghi_chu}")
    assert tin["sdk"] and _nhanh(tin) == loai


@pytest.mark.parametrize("tin", [
    # Tin that 27/10/2026: build fix bug, khong apply SDK.
    "Bản build AIP882---AI-Video v4.3.0 (40) đã được hoàn thiện. Please check\n"
    "- fix revcat block paywall khi tắt hết placement, bump 4.3.0 (40)",
    "AIP922 v3.7.0 (30) đã lên QA\n- New: AI Hairstyle\n- ads-core 2.0.0",
])
def test_build_chuc_nang_khong_phai_sdk(tin):
    # versionName 3.7.0 hay so ads-core khong phai so SDK -> bot bo qua build nay.
    assert b.tach(tin)["sdk"] is False


@pytest.mark.parametrize("ten, ma", [
    ("aip920-ai-english-official-group", "AIP920"),
    ("ADA895-photoshoot", "ADA895"),
    ("qa-auto", ""),
    ("aip92-test", ""),
    ("general", ""),
])
def test_ma_cua_kenh_project(ten, ma):
    assert b.ma_cua_kenh(ten) == ma


def test_tin_o_kenh_project_khong_ghi_ma_thi_lay_ma_kenh():
    tin = b.tach("v3.7.0 (30) đã lên QA\n- Tutorial SDK 3.7.0", ma_kenh="AIP922")
    assert (tin["ma"], tin["version"], tin["sdk"]) == ("AIP922", "3.7.0 (30)", True)
    # Tin co ghi ma thi tin ma trong tin; khong co version thi van khong phai tin build.
    assert b.tach("ADA895 v1.0.0 (3) apply 3.6.1", ma_kenh="AIP922")["ma"] == "ADA895"
    assert b.tach("hôm nay build lỗi à", ma_kenh="AIP922") is None


def test_tin_lech_mau_khong_doan():
    assert b.tach("Build AIP882 4.3.0 xong rồi nha") is None
    assert b.tach("") is None


def test_package_lay_theo_tab_ma_app(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.title = "AIP882"
    wb.active.append(["Package name", "com.aivideogenerator.aiphotoeditor"])
    wb.create_sheet("AIP940").append(["Package name"])          # tab chua dien package
    p = tmp_path / "kt.xlsx"
    wb.save(p)
    assert b.package_cua(p, "aip882") == "com.aivideogenerator.aiphotoeditor"
    assert b.package_cua(p, "AIP940") == ""
    assert b.package_cua(p, "ADA999") == ""


def test_tin_khong_co_ten_app():
    tin = b.tach("@An Duyên @Nancy\nBản build AIP920 v1.6.0 (7) đã được hoàn thiện. ")
    assert (tin["ma"], tin["ten"], tin["version"], _nhanh(tin)) == ("AIP920", "", "1.6.0 (7)", "debug")


def test_tin_co_in_dam_markdown():
    """Noi dung tho cua tin chuyen tiep (AIP920, 27/10/2026): ma app boc **."""
    tin = b.tach("<@1476079991161880668> <@1260451147215405152>\nBản build **AIP920** v1.6.0 (7) đã được "
                 "hoàn thiện. Please check\n- apply next-gen, apply 3.7.0\nhttps://drive.google.com/drive/folders/18vg")
    assert (tin["ma"], tin["version"], _nhanh(tin)) == ("AIP920", "1.6.0 (7)", "release")


def test_luon_cai_ban_release_ke_ca_build_khong_next_gen():
    """User chot 31/10/2026: bo TC doi RC qua Firebase testvsl, khong bat dev build them ban debug."""
    tin = b.tach("Bản build AIP886 v2.7.0 (20) đã được hoàn thiện. apply tutorial 3.6.1")
    assert b.loai_ban(tin) == "release" and not b.la_next_gen(tin)


# Tin that 14/11/2026 (AIP893, kenh project khong ghi ma): build ghi ca SDK lan tinh nang -> check het.
TIN_SDK_VA_TINH_NANG = (
    "v2.6.0 (16) đã lên QA\n:package: Drive: https://drive.google.com/drive/folders/1J8Mn9V\n"
    ":fire: Firebase: https://console.firebase.google.com/project/aip999/releases/7clv → 3 tester\n"
    "sdk 3.5.4 - Apply IAA - SDK Widget - SDK Rating - SDK Daily Checkin - Luồng gen ngầm - Uninstall")


def test_tin_build_ghi_tinh_nang_lay_het_theo_thu_tu_uninstall_vao_iaa():
    tin = b.tach(TIN_SDK_VA_TINH_NANG, "AIP893")
    assert tin["tutorial"] == "3.5.4" and tin["sdk"]
    assert tin["tinh_nang"] == ["iaa", "widget", "rating", "daily checkin", "gen-ngam"]
    assert b.co_viec(tin) and not b.chi_tinh_nang(tin) and b.tabs_tinh_nang(tin) == tin["tinh_nang"]


def test_tin_chi_ghi_tinh_nang_khong_sdk_van_hoi_check():
    tin = b.tach("AIP893 v2.6.1 (17) đã lên QA\n- Uninstall\n- SDK Rating", "")
    assert tin["sdk"] is False and tin["tinh_nang"] == ["iaa", "rating"]
    assert b.co_viec(tin) and b.chi_tinh_nang(tin)


@pytest.mark.parametrize("ghi_chu", ["- fix widget không hiện ảnh", "- rating 5 sao mở store", "- New: AI Hairstyle"])
def test_tinh_nang_app_khong_phai_sdk_tinh_nang(ghi_chu):
    # Widget / Rating khong co chu SDK dung truoc la tinh nang cua app -> khong chay bo SDK do.
    assert b.tach(f"AIP922 v3.7.0 (30) đã lên QA\n{ghi_chu}")["tinh_nang"] == []


def test_luot_tinh_nang_qa_chon_lay_tabs():
    job = {"loai_job": "tinh_nang", "tabs": ["widget"], "sdk": True, "tinh_nang": ["iaa"]}
    assert b.chi_tinh_nang(job) and b.tabs_tinh_nang(job) == ["widget"]


@pytest.mark.parametrize("chu,dung", [
    ("<@1> <@2>\nBản build AIP872-ai-photo-beauty-gallery v1.9.0 (14) đã được hoàn thiện. Please check\n"
     "fix reward, apply tutorial SDK 3.5.4\nhttps://drive.google.com/drive/folders/abc", True),
    ("Bản build **AIP882---AI-Video** v4.4.0 (41) đã được hoàn thiện.", True),
    ("ban build AIP872 v1.9.0 (14) da duoc hoan thien", True),                 # go khong dau
    ("AIP872 v1.9.0 (14) còn lỗi reward, dev xem giúp", False),               # chat nhac ma app + version
    ("AIP922 v3.7.0 (30) đã lên QA", False),
    ("bản build AIP872 v1.9.0 (14) bị crash ở splash", False),                # nhac ban build, khong bao hoan thien
    ("Bản build AIP872 v1.9.0 (14)\nhôm qua đã được hoàn thiện chưa?", False),  # khac dong
])
def test_mau_tin_dev_bao_build(chu, dung):
    assert b.la_tin_bao_build(chu) is dung


def test_tin_co_chu_fix_la_ban_fix():
    assert b.la_ban_fix("Bản build **AIP919** v2.1.0 (18) đã được hoàn thiện. Please check\n- fix lại AIP919-79")
    assert b.la_ban_fix("Bản build AIP922 v3.9.0 (32) - Fix crash màn Home")
    assert b.la_ban_fix("hotfix ads")
    assert not b.la_ban_fix("Bản build AIP922 v3.9.0 (32) đã được hoàn thiện. Please check - apply SDK 3.7.1")
    assert not b.la_ban_fix("")
    # "fix update (app)" la hang muc tinh nang trong plan tuan, khong phai ban sua bug (AIP927 1.3.0 15/12/2026)
    assert not b.la_ban_fix("- Tutorial SDK 3.7.1 (từ 3.5.4) + fix update + event tracking AI service")
    assert not b.la_ban_fix("- Apply SDK 3.7.1\n- Fix update app")
    assert b.la_ban_fix("- Fix update app\n- fix bug round 1")
