"""Luot verify: danh gia + chay lai vung anh huong cua ban fix, case anh huong FAIL vao menu nhap bug (10/12/2026)."""

from __future__ import annotations

import json
from pathlib import Path

from rcr import bot_chay_claude as bcc
from rcr import bot_verify_jira as v
from rcr import verify_anh_huong as ah
from test_bot_job_verify import _chay

VERIFY = [{"key": "AIP920-13", "case": "3.6.1#1",
           "bug": {"tieu_de": "Inter OB1 khong hien", "expected": "Hien inter", "thuc_te": "Khong hien"}}]


def test_prompt_verify_moi_nhom_deu_co_buoc_anh_huong_kem_mo_ta_bug():
    for cases in (["3.6.1#SDK361-SPL-001"], ["HT-03"], ["sub#12"], ["IAA-01-02"]):
        _, p = bcc.lenh("pkg.a", "S1", cases, verify_bugs=VERIFY)
        assert "DANH GIA VUNG ANH HUONG" in p and "`anh_huong`" in p, cases
        assert "AIP920-13 (case 3.6.1#1)" in p and "Inter OB1 khong hien" in p
    _, p = bcc.lenh("pkg.a", "S1")                   # luot check thuong: khong co buoc nay
    assert "VUNG ANH HUONG" not in p


def test_doc_ket_qua_lay_anh_huong():
    k = {"trang_thai": "XONG", "link": "", "tom_tat": "x", "cases": [],
         "anh_huong": [{"case": "3.6.1#2", "ly_do": "cùng màn OB1", "verdict": "fail", "thuc_te": "không hiện"},
                       {"ly_do": "thiếu case"}]}
    ra = bcc.doc_ket_qua(json.dumps({"result": "ok\nKET_QUA: " + json.dumps(k)}))
    assert ra["anh_huong"] == [{"case": "3.6.1#2", "ly_do": "cùng màn OB1", "verdict": "FAIL", "thuc_te": "không hiện"}]
    assert bcc.doc_ket_qua(json.dumps({"result": "KET_QUA: {\"trang_thai\": \"XONG\"}"}))["anh_huong"] == []


def test_loc_bug_bo_case_cua_bug_dang_verify():
    bugs = [{"case": "3.6.1#1"}, {"case": "3.6.1#5"}]
    assert ah.loc_bugs(bugs, VERIFY) == [{"case": "3.6.1#5"}]


def test_tom_tat_dem_verdict_va_liet_ke_case_khong_pass():
    ds = [{"case": f"3.6.1#{i}", "ly_do": "cùng màn", "verdict": "PASS", "thuc_te": "ok"} for i in range(5)]
    ds.append({"case": "3.6.1#9", "ly_do": "preload màn sau", "verdict": "FAIL", "thuc_te": "không load 202"})
    t = ah.tom_tat(ds)
    assert "chạy lại 6 case" in t and "5 PASS" in t and "1 FAIL" in t
    assert "`3.6.1#9`" in t and "không load 202" in t and "3.6.1#0" not in t
    assert ah.tom_tat([]) == ""
    job = {"verify": [{"key": "AIP920-13", "case": "3.6.1#1"}]}
    kq = {"trang_thai": "XONG", "cases": [{"case": "3.6.1#1", "verdict": "PASS"}], "anh_huong": ds}
    assert "Ảnh hưởng bản fix" in v.tin_tom_tat_verify(job, kq)


def test_case_anh_huong_fail_thi_dat_menu_bug_tren_tin_verify(tmp_path, monkeypatch):
    bug_ah = {"case": "3.6.1#9", "tieu_de": "Không load 202", "precondition": "", "buoc": "", "expected": "Load 202",
              "thuc_te": "Không load", "muc_do": "High"}
    kq = {"trang_thai": "XONG", "link": "", "tom_tat": "x",
          "cases": [{"case": "3.6.1#1", "verdict": "PASS"}, {"case": "3.6.1#2", "verdict": "PASS"}],
          "anh_huong": [{"case": "3.6.1#9", "ly_do": "preload", "verdict": "FAIL", "thuc_te": "Không load"}],
          "bugs": [bug_ah, {**bug_ah, "case": "3.6.1#1"}]}        # bug cua case dang verify bi loc
    _, _, msg = _chay(tmp_path, monkeypatch, kq, {"AIP920-13", "AIP920-14"})
    bug = msg.embed("Bug cần review")
    assert "1 bug cần review" in bug and "Không load 202" in bug and "3.6.1#1`" not in bug
    assert "Ảnh hưởng bản fix" in msg.embed("Kết quả")
