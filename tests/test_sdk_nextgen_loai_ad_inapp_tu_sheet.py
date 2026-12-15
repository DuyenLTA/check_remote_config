"""Loai ad in-app tu muc "3. ID ads inapp" sheet thong so KT + cham lai dong "chi co trong app".

Khuon sheet chep tu tab that 15/12/2026: AIP805 (hang ngan), AIP931 (`show_reward_chat`), AIP508 (bang nhieu cot,
`banner_chat_character` ma Ad Type Native), AIP971 (muc in-app rong).
"""

from __future__ import annotations

import json

import openpyxl

from rcr import sdk_nextgen_cham, sdk_nextgen_cham_dong_inapp as D, sdk_nextgen_loai_ad_inapp_tu_sheet as L
from rcr.sdk_nextgen_ket import DO_TAY, KHONG_AP_DUNG, kq
from test_sdk_nextgen_cham import PKG, _chuoi, _thu_muc

AIP805 = [["Package name", "com.remote.casttotv.screenmirroring"], ["2. ID ads FO"],
          ["101_spl_a_banner", "ca-app-pub-4973559944609228/1"], ["3. ID ads inapp"],
          ["501_home_banner_high", "ca-app-pub-4973559944609228/3265882613"],
          ["501_home_banner", "ca-app-pub-4973559944609228/3291978946"],
          ["502_category_home_inter_high", "ca-app-pub-4973559944609228/1978897270"],
          ["4. ID ads resume"], ["ca-app-pub-4973559944609228/9", "503_aoa_resume"]]
AIP508 = [["Package name", "aichat.photogenarator.chatbot.video"], ["3. ID ads inapp"],
          ["No.", "Screen", "Ad Name", "Ad description", "Ad Type", "Ad ID", "Key remote (Boolean)"],
          ["6.0", "Conversation history", "banner_chat_character_high", "Hiển thị native", "Native", "ca-app-pub-1/61",
           "show_banner_chat_character_high"],
          ["banner_chat_character", "ca-app-pub-1/50", "show_banner_chat_character"],
          ["8.0", "Reward", "reward_img_vid_high", "1.0", "xem ad", "Reward", "ca-app-pub-1/30", "show_reward_img_vid_high"],
          ["9.0", "inter_upload", "2.0", "Intersitial", "ca-app-pub-1/76", "show_inter_upload"],
          ["4. ID ads resume"]]
AIP931 = [["Package name", "aitutor.grammar.languagetutor.learnlanguage"], ["3. ID ads inapp"],
          ["show_reward_chat", "ca-app-pub-4973559944609228/4546571399"], ["4. ID ads resume"]]
AIP971 = [["Package name", "aitutor.grammar.languagetutor.languagelearning.france"], ["3. ID ads inapp"],
          ["4. ID ads resume"]]


def _xlsx(tmp_path, *tabs):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for i, rows in enumerate(tabs):
        ws = wb.create_sheet(f"T{i}")
        for r in rows:
            ws.append(r)
    p = tmp_path / "kt.xlsx"
    wb.save(p)
    return p


def test_doc_muc_inapp_hai_khuon(tmp_path):
    p = _xlsx(tmp_path, AIP805, AIP508, AIP931, AIP971)
    a = L.doc_tab(p, "com.remote.casttotv.screenmirroring")
    assert a == {"banner": [("501_home_banner_high", "ca-app-pub-4973559944609228/3265882613"),
                            ("501_home_banner", "ca-app-pub-4973559944609228/3291978946")],
                 "interstitial": [("502_category_home_inter_high", "ca-app-pub-4973559944609228/1978897270")]}
    b = L.doc_tab(p, "aichat.photogenarator.chatbot.video")
    # Cot Ad Type thang ten; hang bac thap khong ghi Ad Type muon cua hang _high cung goc.
    assert [t for t, _ in b["native"]] == ["banner_chat_character_high", "banner_chat_character"]
    assert "banner" not in b and b["rewarded"] == [("reward_img_vid_high", "ca-app-pub-1/30")]
    assert b["interstitial"] == [("inter_upload", "ca-app-pub-1/76")]
    assert L.doc_tab(p, "aitutor.grammar.languagetutor.learnlanguage") == {
        "rewarded": [("reward_chat", "ca-app-pub-4973559944609228/4546571399")]}
    assert L.doc_tab(p, "aitutor.grammar.languagetutor.languagelearning.france") == {}
    assert L.doc_tab(p, "khong.co.app") is None


def test_loai_tu_ten():
    assert L.loai_tu_ten("501_home_banner_high") == "banner"
    assert L.loai_tu_ten("banner_collapsible_home") == "collapsible"
    assert L.loai_tu_ten("native_list_language") == "native_list"
    assert L.loai_tu_ten("reward_inter_unlock") == "rewarded_inter"
    assert L.loai_tu_ten("502_category_home_inter") == "interstitial"
    assert L.loai_tu_ten("result_img_vid") == ""


def test_tai_hong_tra_none(tmp_path, monkeypatch):
    assert L.tai("com.remote.casttotv.screenmirroring", tmp_path) is None      # conftest chan mang
    monkeypatch.setattr(L, "_tai_file", lambda _d: str(_xlsx(tmp_path, AIP805)))
    assert "banner" in L.tai("com.remote.casttotv.screenmirroring", tmp_path)


def _ket(rs, ma):
    return next(r for r in rs if r["ma"] == ma)


ROW_CU = [kq("EV-20", "Banner", KHONG_AP_DUNG, "Không có lượt hiện banner nào trong các lượt chạy (chỉ có trong app)"),
          kq("HT-01", "Banner", KHONG_AP_DUNG, "Luồng tutorial không có banner"),
          kq("EV-23", "Rewarded", KHONG_AP_DUNG, "Không có lượt hiện rewarded nào (chỉ có trong app)"),
          kq("HT-08", "Native list", KHONG_AP_DUNG, "Native danh sách chỉ có trong app"),
          kq("HV-09", "Collapsible", KHONG_AP_DUNG, "Không có collapsible banner trong luồng"),
          kq("KT-07", "Cập nhật đè", KHONG_AP_DUNG, "Bỏ theo yêu cầu"),
          kq("EV-22", "Inter", DO_TAY, "x")]


def test_sheet_co_banner_thi_do_tay_khong_co_thi_ly_do_cu_the():
    loai = {"banner": [("501_home_banner", "ca-app-pub-1/2")], "interstitial": [("inter_home", "ca-app-pub-1/3")]}
    ra = {r["ma"]: r for r in D.sua(ROW_CU, loai, {}, PKG)}
    assert ra["EV-20"]["ket"] == DO_TAY and ra["HT-01"]["ket"] == DO_TAY
    assert ra["EV-20"]["ly_do"] == ("Sheet thông số KT có 501_home_banner (ca-app-pub-1/2) — app có banner trong app, "
                                    "phải đo tay sau Home")
    assert ra["EV-23"]["ket"] == KHONG_AP_DUNG
    assert ra["EV-23"]["ly_do"] == "Sheet thông số KT mục ID ads inapp không có rewarded"
    assert ra["HT-08"]["ly_do"].endswith("không có native danh sách")
    assert ra["HV-09"]["ly_do"].endswith("không có collapsible banner")
    assert ra["KT-07"] == ROW_CU[5] and ra["EV-22"] == ROW_CU[6]      # dong khac giu nguyen


def test_khong_doc_duoc_sheet_giu_ket_cu_ghi_ro():
    ra = {r["ma"]: r for r in D.sua(ROW_CU, None, {}, PKG)}
    assert ra["EV-20"]["ket"] == KHONG_AP_DUNG and ra["EV-20"]["ly_do"].endswith("chưa đọc được sheet thông số KT")


def test_log_luot_co_banner_thi_cham_chuoi_bang_code():
    """Log do tay (log-*.txt) da thay banner hien -> cham chuoi 5 event nhu luong chinh, khong ghi 'khong co'."""
    logs = {"log-do-tay-home.txt": "\n".join(sorted(_chuoi(5.0, unit="777", fmt="banner")))}
    ra = {r["ma"]: r for r in D.sua(ROW_CU, {}, logs, PKG)}
    assert ra["EV-20"]["ket"] == "KHOP" and "log-do-tay-home.txt" in ra["EV-20"]["ly_do"]
    assert ra["HT-01"]["ket"] == DO_TAY and "log-do-tay-home.txt" in ra["HT-01"]["ly_do"]
    sai = {"log-x.txt": "\n".join(sorted(_chuoi(5.0, unit="777", fmt="banner", paid=0)))}
    assert _ket(D.sua(ROW_CU, {}, sai, PKG), "EV-20")["ket"] == "SAI"


def test_dong_do_tay_cu_khong_bi_doi():
    tay = {**ROW_CU[0], "cham_boi": "Claude đo tay 15/12/2026 10:00"}
    assert D.sua([tay], {"banner": [("b", "ca-app-pub-1/2")]}, {}, PKG) == [tay]


def test_cham_thu_muc_noi_sheet(tmp_path):
    d = _thu_muc(tmp_path)
    loai = {"banner": [("501_home_banner_high", "ca-app-pub-1/3265882613")]}
    data = sdk_nextgen_cham.cham_thu_muc(d, loai)
    for ma in ("EV-20", "EV-21", "HT-01", "HT-02"):
        assert _ket(data["ket_qua"], ma)["ket"] == DO_TAY, ma
    assert _ket(data["ket_qua"], "HV-03")["ly_do"] == "Sheet thông số KT mục ID ads inapp không có rewarded"
    # Khong truyen sheet -> tai (conftest chan mang) -> giu khong ap dung, ghi ro chua doc sheet
    mac_dinh = sdk_nextgen_cham.cham_thu_muc(d)
    assert _ket(mac_dinh["ket_qua"], "EV-20")["ket"] == KHONG_AP_DUNG
    assert "chưa đọc được sheet" in _ket(mac_dinh["ket_qua"], "EV-20")["ly_do"]
    assert json.dumps(data, ensure_ascii=False)          # ket qua van ghi duoc ra ket-qua.json
