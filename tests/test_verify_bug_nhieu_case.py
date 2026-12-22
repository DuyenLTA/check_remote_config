"""Bug gom nhieu case FAIL cung loi (truong `cases`): verify chay lai DU moi case, PASS chi khi moi case PASS,
marker Jira ghi ca danh sach de bot verify build sau van biet."""

from __future__ import annotations

import asyncio

from rcr import bot_chay_claude, bot_dung_luot, bot_job_verify as bj, bot_jira_marker as mk, bot_log_jira
from rcr import bot_verify_jira as v, verify_anh_huong

CASES = ["3.7.2#SDK361-RG09-01", "3.7.2#SDK361-SG06-01", "3.7.2#SDK361-SG07-01"]
U = {"key": "AIP919-1", "case": "3.7.2#SDK361-RG01-04", "cases": CASES, "bug": {"expected": "có tay"}}


def _kq(*verdicts):
    ds = [U["case"], *CASES]
    return {"trang_thai": "XONG", "cases": [{"case": c, "verdict": vd, "thuc_te": f"tt {c}"}
                                            for c, vd in zip(ds, verdicts)]}


def test_cases_cua_chi_giu_case_cung_loai_va_khong_trung():
    u = {"case": "3.7.2#A-1", "cases": ["3.7.2#A-1", "3.7.2#B-2", "EV-09", " ", "sub#3"]}
    assert v.cases_cua(u) == ["3.7.2#A-1", "3.7.2#B-2"]
    assert v.cases_cua({"case": "EV-09"}) == ["EV-09"]


def test_pass_chi_khi_moi_case_pass():
    assert v.ket_luan(_kq("PASS", "PASS", "PASS", "PASS"), U) == "PASS"
    assert v.ket_luan(_kq("PASS", "PASS", "FAIL", "PASS"), U) == "FAIL"
    assert v.ket_luan(_kq("PASS", "PASS", "PASS"), U) is None             # thieu verdict case cuoi -> giu Reviewing
    assert v.ket_luan(_kq("PASS", "NEEDS_HUMAN", "PASS", "PASS"), U) is None
    assert v.ket_luan({**_kq("PASS", "PASS", "PASS", "PASS"), "trang_thai": "DUNG"}, U) is None


def test_thuc_te_va_comment_liet_ke_du_case_loi():
    kq = _kq("PASS", "FAIL", "PASS", "FAIL")
    tt = v._thuc_te(kq, U)
    assert "SDK361-RG09-01" in tt and "SDK361-SG07-01" in tt and "SDK361-SG06-01" not in tt
    cm = v.noi_dung_comment(U, "FAIL", {"version": "1", "loai_ban": "debug"}, kq, "may")
    for c in [U["case"], *CASES]:
        assert c in cm


def test_ly_do_giu_chi_case_chua_ket_luan():
    kq = _kq("PASS", "PASS", "NEEDS_HUMAN", "PASS")
    assert "SDK361-SG06-01" in bj._ly_do_giu(kq, U) and "NEEDS_HUMAN" in bj._ly_do_giu(kq, U)


def test_marker_ghi_va_doc_lai_cases_con_marker_cu_van_doc_duoc():
    dong = mk.dong_marker(U["case"], "debug", "com.x.y", CASES)
    assert dong == "AUTOQA case=3.7.2#SDK361-RG01-04 ban=debug pkg=com.x.y cases=" + ",".join(CASES)
    assert mk.doc_marker(f"mo ta\n{dong}\n") == {"case": U["case"], "loai_ban": "debug", "package": "com.x.y",
                                                 "cases": CASES}
    cu = mk.doc_marker("AUTOQA case=3.7.2#A-1 ban=release pkg=com.x.y")
    assert cu == {"case": "3.7.2#A-1", "loai_ban": "release", "package": "com.x.y"}
    # khac loai / co khoang trang -> bo, khong lam hong marker
    assert mk.dong_marker("3.7.2#A-1", "debug", "com.x.y", ["EV-09", "3.7.2#B 2", "3.7.2#B-2"]).endswith(" cases=3.7.2#B-2")


def test_gop_ung_vien_jira_mang_cases_va_ung_vien_state_mang_cases_cua_bug():
    it = [{"key": "K-1", "link": "l", "summary": "s", "marker": mk.doc_marker(mk.dong_marker(U["case"], "debug", "com.x.y", CASES))}]
    assert mk.gop(it, [])[0]["cases"] == CASES
    tin = {1: {"ma": "AIP919", "loai_ban": "debug", "bugs": [{"case": U["case"], "cases": CASES}],
               "jira": {"issues": [{"key": "K-2", "case": U["case"], "ghi_chu": "tạo mới"}]}}}
    assert v.ung_vien(tin, "AIP919")[0]["cases"] == CASES


def test_log_jira_marker_va_prompt_co_cases():
    ra = bot_log_jira.them_marker([{"case": U["case"], "cases": CASES}], "debug", "com.x.y")
    assert ra[0]["marker"].endswith(",".join(CASES))
    assert "liet ke DU moi case" in bot_log_jira.PROMPT


def test_verify_anh_huong_xem_moi_case_gop_la_case_cua_bug():
    assert verify_anh_huong.la_case_cua_bug("SDK361-SG06-01", [U])
    assert verify_anh_huong.case_bug([U]) == [U["case"], *CASES]
    assert "SDK361-SG07-01" in verify_anh_huong.mo_ta_bugs([U])
    assert verify_anh_huong.loc_bugs([{"case": CASES[0]}, {"case": "3.7.2#KHAC-1"}], [U]) == [{"case": "3.7.2#KHAC-1"}]


def test_chay_nhom_verify_chay_lai_du_moi_case_cua_bug(tmp_path, monkeypatch):
    thay = {}

    def chay(package, serial, repo, het_gio, out, cases, verify_bugs=None, **kw):
        thay["cases"], thay["bugs"] = cases, verify_bugs
        return {"trang_thai": "XONG", "cases": [], "bugs": [], "anh_huong": []}

    class _Vm:
        async def edit(self, **kw):
            pass

    monkeypatch.setattr(bot_chay_claude, "chay", chay)
    monkeypatch.setattr(bot_dung_luot, "danh_dau_pha_rc", lambda *a, **k: None)
    asyncio.run(bj._chay_nhom({"package": "com.x.y"}, _Vm(), "", "S", tmp_path, tmp_path, "tc", [U]))
    assert thay["cases"] == sorted([U["case"], *CASES])


def test_lenh_verify_prompt_chua_du_case_va_env_bo_nhom_ah_theo_moi_case():
    cmd, prompt = bot_chay_claude.lenh("com.x.y", "S", sorted([U["case"], *CASES]), verify_bugs=[U])
    for c in [U["case"], *CASES]:
        assert c in prompt
    assert bot_chay_claude.moi_truong([U])[verify_anh_huong.ENV_CASE_BUG] == ",".join([U["case"], *CASES])
