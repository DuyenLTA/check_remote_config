"""So tin hieu luot: dong luot / menu_bug / verify, ghi an toan, va cac moc trong bot (khong trung dong khi gui lai)."""

from __future__ import annotations

import asyncio
import json
import os
import time
from types import SimpleNamespace

import pytest

from rcr import bot_hop_thu_bug, bot_job_check, bot_job_verify, bot_nut_bam, tin_hieu_luot

PKG = "com.a.b"


def _luot(out, ten, records, package=PKG):
    f = out / f"{ten}.{package}.luot.json"
    f.write_text(json.dumps({"package": package, "records": records}), encoding="utf-8")
    return f


def _doc(out):
    f = out / tin_hieu_luot.FILE
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []


def _job(**k):
    return {"ma": "AIP1", "version": "1.0", "package": PKG, "sdk": "3.7.2", "msg_id": 7, "bat_dau": time.time() - 100,
            "ten_may": "Pixel 4", **k}


def test_dong_luot_lay_ban_ghi_sau_va_cac_so_do(tmp_path):
    _luot(tmp_path, "a", [{"key": "C1", "verdict": "FAIL", "thoi_gian_s": 10},
                          {"key": "C2", "verdict": "PASS", "thoi_gian_s": 20}])
    _luot(tmp_path, "b", [{"key": "C1", "tab": "T", "verdict": "PASS", "thoi_gian_s": 30,
                           "lines": [{"v": "NEEDS_HUMAN", "r": "x" * 500}, {"v": "PASS"}],
                           "cham_tay": [{"dong": 1, "v_truoc": "NEEDS_HUMAN", "v": "PASS", "ai": "Claude"}]},
                          {"key": "C3", "verdict": "ERROR", "loi_chay": True, "actual": "uiautomator dump that bai",
                           "ad_click": True, "khong_on_dinh": True},
                          {"key": "C4", "verdict": "BLOCKED", "precondition_thieu": ["can OPPO"]}])
    os.utime(tmp_path / f"b.{PKG}.luot.json", (time.time() + 5, time.time() + 5))
    d = tin_hieu_luot.dong_luot(_job(), {"trang_thai": "XONG", "phut": 12, "bugs": [1]}, tmp_path)
    assert d["loai"] == "luot" and d["so_case"] == 4 and d["so_bug"] == 1 and d["sdk"] == "3.7.2"
    assert d["dem"] == {"PASS": 2, "ERROR": 1, "BLOCKED": 1}      # C1 lay ban sau (PASS), C2 PASS
    assert d["can_nguoi"] == [{"case": "C1", "tab": "T", "dong": 1, "v": "NEEDS_HUMAN", "ly_do": "x" * 200}]
    assert d["cham_tay"] == [{"case": "C1", "dong": 1, "v_truoc": "NEEDS_HUMAN", "v": "PASS", "ai": "Claude"}]
    assert d["loi_chay"] == [{"case": "C3", "loi": "uiautomator dump that bai"}]
    assert d["blocked"] == [{"case": "C4", "ly_do": "can OPPO"}]
    assert d["ad_click"] == ["C3"] and d["khong_on_dinh"] == ["C3"]
    assert d["giay_cham_nhat"] == [["C1", 30], ["C2", 20]] and d["giay_tb"] == 25


def test_dong_luot_cat_danh_sach_toi_da_60(tmp_path):
    _luot(tmp_path, "a", [{"key": "C1", "verdict": "PASS", "lines": [{"v": "NEEDS_HUMAN"}] * 90}])
    d = tin_hieu_luot.dong_luot(_job(), {}, tmp_path)
    assert len(d["can_nguoi"]) == 60


def test_dong_luot_khong_co_file_luot_chi_meta(tmp_path):
    d = tin_hieu_luot.dong_luot(_job(), {"trang_thai": "LOI"}, tmp_path)
    assert d["so_case"] == 0 and d["trang_thai"] == "LOI" and d["can_nguoi"] == []
    assert tin_hieu_luot.dong_luot(_job(bat_dau=None), {}, tmp_path)["so_case"] == 0


def test_dong_menu_khong_bug_va_log_theo_index_ca_ngoai_25():
    bugs = [{"case": f"C{i}", "tab": "T", "expected": "e"} for i in range(30)]
    c = {"bugs": bugs, "ma": "AIP1", "msg_id": 7, "luc_menu": time.time() - 3600}
    assert tin_hieu_luot.dong_menu(c, [3], "khong_bug")["chon"] == []
    d = tin_hieu_luot.dong_menu(c, [0, 27, 99], "log")
    assert d["chon"] == ["C0", "C27"] and len(d["de_xuat"]) == 30 and d["sau_giay"] >= 3600


def test_dong_verify():
    d = tin_hieu_luot.dong_verify(_job(), [["done", {"key": "AIP-1", "case": "C1"}, "ok"],
                                           ("todo", {"key": "AIP-2", "case": "C2"}, "")])
    assert [x["ket"] for x in d["dong"]] == ["done", "todo"] and d["dong"][1]["case"] == "C2"


def test_ghi_an_toan_khong_raise_khi_thu_muc_chi_doc(tmp_path, monkeypatch):
    def hong(*a, **k):
        raise PermissionError("chi doc")
    monkeypatch.setattr("builtins.open", hong)
    assert tin_hieu_luot.ghi_an_toan(tmp_path, lambda: {"loai": "x"}) is False
    assert tin_hieu_luot.ghi_an_toan(tmp_path, lambda: 1 / 0) is False


def test_gan_bug_dat_luc_menu():
    c = bot_hop_thu_bug.gan_bug({"msg_id": 1}, [{"case": "C1"}], "")
    assert abs(c["luc_menu"] - time.time()) < 5


def _bot_gia():
    return SimpleNamespace(q=SimpleNamespace(cap_nhat=lambda job, **k: job.update(k), tin_cua=lambda i: None))


def test_ghi_xong_luot_chi_mot_dong_khi_goi_lai(tmp_path):
    _luot(tmp_path, "a", [{"key": "C1", "verdict": "PASS"}])
    job, bot = _job(kq={"trang_thai": "XONG"}), _bot_gia()
    for _ in range(2):
        asyncio.run(tin_hieu_luot.ghi_xong_luot(bot, job, tmp_path))
    assert len(_doc(tmp_path)) == 1 and job["da_tin_hieu"] is True


def test_ghi_xong_luot_verify_ghi_them_dong_verify(tmp_path):
    job = _job(kq={"trang_thai": "XONG"}, dong=[["done", {"key": "AIP-1", "case": "C1"}, ""]])
    asyncio.run(tin_hieu_luot.ghi_xong_luot(_bot_gia(), job, tmp_path, verify=True))
    assert [d["loai"] for d in _doc(tmp_path)] == ["luot", "verify"]


def test_bao_ket_qua_check_gui_lai_van_mot_dong_luot(tmp_path, monkeypatch):
    """Mat mang giua chung -> bao_ket_qua chay lai tren cung job: khong them dong, loi ghi khong chan ping."""
    async def khong(*a, **k):
        return None
    monkeypatch.setattr(bot_job_check.bot_forum, "dat_nhan", khong)
    monkeypatch.setattr(bot_job_check.tin_goc, "ping_xong", khong)
    monkeypatch.setattr(bot_job_check.audit_tom_tat, "tim", lambda *a, **k: None)
    monkeypatch.setattr(bot_job_check.audit_tom_tat, "dong_tin", lambda *a: "")
    monkeypatch.setattr(bot_job_check.bot_cong_viec, "file_report", lambda kq, out: None)
    monkeypatch.setattr(bot_job_check.bot_cong_viec, "tin_ket_qua", lambda *a: "kq")
    monkeypatch.setattr(bot_job_check.tin_goc, "embed", lambda *a: None)
    monkeypatch.setattr(bot_job_check, "nut", lambda *a, **k: None)
    monkeypatch.setattr(bot_job_check.bot_cong_viec, "dau_tin", lambda j: "dau")
    monkeypatch.setattr(bot_job_check.usage_log, "ghi_luot_bot", lambda *a: True)
    _luot(tmp_path, "a", [{"key": "C1", "verdict": "PASS"}])
    job = _job(kq={"trang_thai": "XONG", "bugs": []}, loai_job="check")

    async def edit(**k):
        return None
    for _ in range(2):
        asyncio.run(bot_job_check.bao_ket_qua(_bot_gia(), job, SimpleNamespace(edit=edit), tmp_path))
    assert [d["loai"] for d in _doc(tmp_path)] == ["luot"] and job["da_ping"] is True


def test_hang_doi_khong_mang_co_da_tin_hieu_sang_luot_moi():
    from rcr import bot_hang_doi
    assert "da_tin_hieu" in bot_hang_doi.TRUONG_LUOT


def _it_menu(uid=1):
    async def edit_message(**k):
        return None
    async def defer():
        return None
    return SimpleNamespace(user=SimpleNamespace(id=uid, mention="@u"), data={},
                           response=SimpleNamespace(edit_message=edit_message, defer=defer))


def test_khong_co_bug_that_ghi_mot_dong_menu_bug_va_bam_lai_khong_ghi_them(tmp_path, monkeypatch):
    monkeypatch.setattr(bot_nut_bam, "_embeds_bug", lambda *a, **k: [])
    monkeypatch.setattr(bot_nut_bam.bot_hop_thu_bug, "view_menu_bug", lambda *a: None)
    bot = SimpleNamespace(q=SimpleNamespace(nho_tin=lambda c: None), dang_log=set())
    c = {"msg_id": 7, "ma": "AIP1", "bugs": [{"case": "C1", "expected": "e"}], "jira": None}
    for _ in range(2):
        asyncio.run(bot_nut_bam.review_bug(bot, _it_menu(), "khongbug", c, tmp_path, tmp_path))
    d, = _doc(tmp_path)
    assert d["loai"] == "menu_bug" and d["ket"] == "khong_bug" and d["chon"] == []


@pytest.mark.parametrize("verify", [False, True])
def test_hook_loi_ghi_khong_chan_luot(tmp_path, monkeypatch, verify):
    monkeypatch.setattr(tin_hieu_luot, "ghi", lambda *a: (_ for _ in ()).throw(OSError("dia day")))
    job = _job(kq={"trang_thai": "XONG"}, dong=[])
    asyncio.run(tin_hieu_luot.ghi_xong_luot(_bot_gia(), job, tmp_path, verify=verify))
    assert bot_job_verify.tin_hieu_luot is tin_hieu_luot       # moc verify co dung module
