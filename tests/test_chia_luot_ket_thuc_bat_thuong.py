"""Luot chia ket thuc bat thuong: leader bo cuoc / loi giua chung, het han cho khoa, helper khac ban app, fd ro ri."""

from __future__ import annotations

import asyncio
import json
import types

import pytest

from rcr import case_run, chia_luot_hang as h, chia_luot_leader as leader, chia_luot_tro_giup as th
from rcr import khoa_rc, preflight, rc_chan_khi_chia_luot, rc_patch, run_batch
from rcr.adb_parsers import AdbError

KEYS = [f"k{i}" for i in range(4)]
RUNNABLE = {k: {"runs": ({"x": k},), "precondition": "", "actions": (), "expects": ()} for k in KEYS}
ROWS = [{"key": k, "tab": "TC SDK 3.5.0", "label": f"case {k}"} for k in KEYS]


class FakeBaseline:
    serial = "L"
    package = "com.ai.app"
    configs = {"x": "1"}
    mirrored_keys = frozenset()
    firebase: dict = {}


@pytest.fixture
def moi_truong(monkeypatch, tmp_path):
    monkeypatch.setattr(khoa_rc, "OUT", tmp_path / "out")
    monkeypatch.setattr(leader, "NHIP_S", 0.01)

    async def restore(client, baseline):
        return None

    monkeypatch.setattr(rc_patch, "restore", restore)
    monkeypatch.setattr(run_batch.tc_select, "pick", lambda runnable, k: k)
    yield tmp_path
    khoa_rc.tat()


def _nguon(tmp_path, n=3, meta=None):
    d = tmp_path / "out" / "chia-luot" / "com.ai.app-L-000000"
    h.tao(d, meta or {"package": "com.ai.app", "rc_project": "proj"}, [[f"k{i}"] for i in range(n)], [False] * n)
    return leader.NguonChia(d, tmp_path / "tro.json", FakeBaseline(), lambda _m: None), d


# --- leader dong: helper con don vi chay bi xin dung, luot van tinh la song ---------------------------------

def test_dong_xin_helper_dung_va_luot_con_song_khi_helper_giu_don_vi(moi_truong):
    nguon, d = _nguon(moi_truong)
    u = h.lay(d, "H")                      # helper H dang chay don vi 0 (giu khoa don vi)
    asyncio.run(nguon.dong())              # leader bo cuoc: nha leader.lock
    assert h.bi_dung(d, "H")
    assert h.con_song(d) is False
    assert rc_chan_khi_chia_luot._luot_song_cua("proj") == d.name   # helper van giu key RC -> van chan tra_het
    u["khoa"].nha()                        # helper thoat
    assert rc_chan_khi_chia_luot._luot_song_cua("proj") == ""


def test_dong_khong_xin_dung_may_cua_chinh_leader(moi_truong):
    nguon, d = _nguon(moi_truong)
    u = h.lay(d, "L")
    nguon._don_vi = u
    asyncio.run(nguon.dong())
    assert not h.bi_dung(d, "L")


# --- run_batch: het han cho khoa la loi cua rieng case --------------------------------------------------------

def test_het_han_cho_khoa_chi_hong_mot_case(moi_truong, monkeypatch):
    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        if runs[0]["x"] == "k1":
            raise TimeoutError("het 3600s cho khoa RC com.ai.app")
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline

    monkeypatch.setattr(case_run, "run_case", run_case)
    monkeypatch.delenv("RCR_CHIA_LUOT", raising=False)
    args = types.SimpleNamespace(case=",".join(KEYS), no_actions=True, no_walk=True, full_walk=False, keep=False,
                                 out_dir=".", no_dex_check=True, report="", app_label="", tab="", sdk="", tc="x")
    recs = asyncio.run(run_batch.run_cases(None, FakeBaseline(), args, RUNNABLE, ROWS, {"sdk": "3.5.0"}))
    theo_key = {r["key"]: r for r in recs}
    assert theo_key["k1"].get("loi_chay") and "khoa RC" in json.dumps(theo_key["k1"], ensure_ascii=False)
    assert all(not theo_key[k].get("loi_chay") for k in ("k0", "k2", "k3"))


def test_lay_don_vi_thu_lai_khi_het_han_khoa_hang(moi_truong, monkeypatch):
    nguon, d = _nguon(moi_truong, n=1)
    that = h.lay
    lan = []

    def lay(*a, **k):
        lan.append(1)
        if len(lan) < 3:
            raise TimeoutError("het 30s cho khoa queue.lock")
        return that(*a, **k)

    monkeypatch.setattr(h, "lay", lay)
    assert asyncio.run(nguon.lay_don_vi()) == ["k0"]
    assert len(lan) == 3


def test_lay_don_vi_het_so_lan_thu_thi_ket_thuc_luot_khong_nem_loi(moi_truong, monkeypatch):
    nguon, _ = _nguon(moi_truong, n=1)

    def lay(*a, **k):
        raise TimeoutError("het 30s cho khoa queue.lock")

    monkeypatch.setattr(h, "lay", lay)
    assert asyncio.run(nguon.lay_don_vi()) == []


# --- helper: chi giup khi dung ban app, dung package -----------------------------------------------------------

META = {"package": "com.ai.app", "versionName": "1.0", "versionCode": "10", "apkSha256": "a" * 64}


def _tu_choi(monkeypatch, meta, package="com.ai.app", co=None):
    async def kiem_may(client, serial, package, out_dir, doc_firebase=True):
        return [{"ten": "Máy", "trang_thai": preflight.OK, "chi_tiet": serial}]

    async def phien_ban(client, serial, package):
        return co or {"versionName": "1.0", "versionCode": "10", "apkSha256": "a" * 64}

    monkeypatch.setattr(preflight, "kiem_may", kiem_may)
    monkeypatch.setattr(leader, "_phien_ban_app", phien_ban)
    return asyncio.run(th._tu_choi(None, "H", package, meta, "out"))


def test_helper_chap_nhan_dung_ban(monkeypatch):
    assert _tu_choi(monkeypatch, META) == ""


def test_helper_tu_choi_khac_package(monkeypatch):
    assert "package" in _tu_choi(monkeypatch, META, package="com.khac.app")


@pytest.mark.parametrize("meta", [{**META, "versionName": "", "versionCode": ""}, {k: v for k, v in META.items()
                                                                                    if k != "versionCode"}])
def test_helper_tu_choi_khi_meta_khong_co_phien_ban(monkeypatch, meta):
    assert "versionName/versionCode" in _tu_choi(monkeypatch, meta)


def test_helper_tu_choi_khi_cung_version_nhung_apk_khac(monkeypatch):
    ly_do = _tu_choi(monkeypatch, META, co={"versionName": "1.0", "versionCode": "10", "apkSha256": "b" * 64})
    assert "apkSha256" in ly_do


def test_phien_ban_app_doc_dau_van_tay_apk():
    sha = "c" * 64

    class Client:
        async def shell(self, serial, *args, timeout=None):
            if args[0] == "dumpsys":
                return "versionName=1.0\nversionCode=10 minSdk=24\n", "", 0
            if args[0] == "pm":
                return "package:/data/app/x/base.apk\npackage:/data/app/x/split_a.apk\n", "", 0
            return f"{sha}  {args[1]}\n", "", 0

    kq = asyncio.run(leader._phien_ban_app(Client(), "S", "com.ai.app"))
    assert kq == {"versionName": "1.0", "versionCode": "10", "apkSha256": sha}


def test_phien_ban_app_loi_adb_thi_dau_van_tay_rong():
    class Client:
        async def shell(self, serial, *args, timeout=None):
            if args[0] == "dumpsys":
                return "versionName=1.0\nversionCode=10\n", "", 0
            raise AdbError("no sha256sum")

    assert asyncio.run(leader._phien_ban_app(Client(), "S", "p"))["apkSha256"] == ""


# --- hang: fd khong ro ri, don vi ban khong bi doc la "het viec" -----------------------------------------------

def test_lay_ghi_hong_thi_nha_khoa_don_vi(tmp_path, monkeypatch):
    d = tmp_path / "luot"
    h.tao(d, {"package": "p"}, [["a"], ["b"]], [False, False])
    that = h._ghi
    monkeypatch.setattr(h, "_ghi", lambda *a: (_ for _ in ()).throw(OSError("dia day")))
    with pytest.raises(OSError):
        h.lay(d, "H")
    monkeypatch.setattr(h, "_ghi", that)
    u = h.lay(d, "H")                       # khoa don vi 0 da nha: lay lai duoc ngay
    assert u is not None and u["id"] == 0
    u["khoa"].nha()


def test_lay_don_vi_cho_nhung_khoa_dang_ban_thi_thu_don_vi_ke_tiep(tmp_path):
    d = tmp_path / "luot"
    h.tao(d, {"package": "p"}, [["a"], ["b"]], [False, False])
    import os
    fd = os.open(d / "unit-0.lock", os.O_RDWR | os.O_CREAT)
    assert h._khoa_file(fd)                 # nguoi khac dang giu khoa don vi 0 du trang thai van `cho`
    try:
        u = h.lay(d, "H")
        assert u is not None and u["id"] == 1
        u["khoa"].nha()
    finally:
        h._mo_khoa_file(fd)
        os.close(fd)


# --- gop record helper: giu ban moi nhat -----------------------------------------------------------------------

def test_record_tro_giup_giu_ban_moi_nhat_cua_moi_case(moi_truong):
    nguon, d = _nguon(moi_truong)
    # `kq-A` sap truoc `kq-B` theo ten nhung record cua A moi hon (don vi chay lai tren may A sau khi B bi thu hoi).
    (d / "kq-A.luot.json").write_text(json.dumps({"records": [
        {"key": "k0", "verdict": "PASS", "xong_luc": 200}, {"key": "k1", "verdict": "FAIL", "xong_luc": 50}]}))
    (d / "kq-B.luot.json").write_text(json.dumps({"records": [
        {"key": "k0", "verdict": "FAIL", "xong_luc": 100}, {"key": "k1", "verdict": "PASS", "xong_luc": 90}]}))
    kq = {r["key"]: r["verdict"] for r in nguon.record_tro_giup()}
    assert kq == {"k0": "PASS", "k1": "PASS"}


# --- mo(): buoc sau `tao` hong thi leader.lock khong ro ri ----------------------------------------------------------

def test_mo_hong_sau_khi_tao_thi_nha_leader_lock(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")

    def bat(*a, **k):
        raise OSError("khong tao duoc chot RC")

    monkeypatch.setattr(khoa_rc, "bat", bat)
    args = types.SimpleNamespace(case=",".join(KEYS), no_actions=True, no_walk=True, full_walk=False, keep=False,
                                 out_dir=".", no_dex_check=True, report="", app_label="", tab="", sdk="", tc="x")
    with pytest.raises(OSError):
        asyncio.run(leader.mo(args, RUNNABLE, {}, FakeBaseline(), frozenset(), lambda _m: None))
    luot = next((moi_truong / "out" / "chia-luot").glob("com.ai.app-L-*"))
    assert h.con_song(luot) is False
    assert not (moi_truong / "out" / "chia-luot" / "dang-chay-L.json").exists()


def test_helper_dung_giua_don_vi_khi_leader_da_ket_thuc(moi_truong, monkeypatch):
    nguon, d = _nguon(moi_truong, n=1)
    da_chay = []

    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        da_chay.append(runs[0]["x"])
        h.nha_leader(d)                      # leader bo cuoc ngay sau case dau
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline

    monkeypatch.setattr(case_run, "run_case", run_case)
    args = types.SimpleNamespace(case="k0,k1,k2", no_actions=True, no_walk=True, full_walk=False, keep=False,
                                 out_dir=".", no_dex_check=True, report="", app_label="", tab="", sdk="", tc="x",
                                 tro_giup=str(d))
    asyncio.run(run_batch.run_cases(None, FakeBaseline(), args, RUNNABLE, ROWS, {"sdk": "3.5.0"}))
    assert da_chay == ["k0"]
