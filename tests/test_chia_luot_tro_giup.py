"""May helper cua luot chia: tu choi may hong / khac ban app, chay tung don vi tu hang chung, ghi record kem may."""

from __future__ import annotations

import asyncio
import json
import types

import pytest

from rcr import (
    case_run, chia_luot_hang, chia_luot_leader, chia_luot_tro_giup as th, khoa_rc, preflight, rc_baseline,
    rc_patch, run_batch, tc_select,
)

KEYS = ["k0", "k1", "k2", "k3"]
RUNNABLE = {k: {"runs": ({"x": k},), "precondition": "", "actions": (), "expects": ()} for k in KEYS}
ROWS = [{"key": k, "tab": "TC SDK 3.5.0", "label": f"case {k}"} for k in KEYS]
META = {"package": "com.ai.app", "serial": "L", "tc": "x.xlsx", "tab": "", "sdk": "3.5.0", "bo_qua": [],
        "co": {"no_walk": True, "no_dex_check": True}, "ad_units": {"id_1": "ca-app-pub-1/2"}, "firebase": False,
        "versionName": "1.0", "versionCode": "10"}


class FakeBaseline:
    serial = "H"
    package = "com.ai.app"
    configs = {"x": "1"}
    mirrored_keys = frozenset()
    firebase: dict = {}
    dex_keys = frozenset()


@pytest.fixture
def moi_truong(monkeypatch, tmp_path):
    monkeypatch.setattr(khoa_rc, "OUT", tmp_path / "out")
    monkeypatch.setattr(rc_patch, "restore", _restore)
    monkeypatch.setattr(run_batch.tc_select, "pick", lambda runnable, k: k)
    monkeypatch.setattr(tc_select, "pick", lambda runnable, k: k)
    monkeypatch.setattr(tc_select, "needs_sdk", lambda p: False)
    monkeypatch.setattr(tc_select, "load_cases", lambda *a, **k: (ROWS, RUNNABLE, []))

    async def kiem_may(client, serial, package, out_dir):
        return [{"ten": "Máy", "trang_thai": preflight.OK, "chi_tiet": serial}]

    async def doc(client, serial, package):
        return FakeBaseline()

    async def phien_ban(client, serial, package):
        return {"versionName": "1.0", "versionCode": "10"}

    monkeypatch.setattr(preflight, "kiem_may", kiem_may)
    monkeypatch.setattr(rc_baseline, "read", doc)
    monkeypatch.setattr(chia_luot_leader, "_phien_ban_app", phien_ban)
    yield tmp_path
    khoa_rc.tat()


async def _restore(client, baseline):
    return None


def _hang(tmp_path, don_vi=(("k0", "k1"), ("k2", "k3"))):
    d = tmp_path / "chia"
    chia_luot_hang.tao(d, META, [list(u) for u in don_vi], [False] * len(don_vi))
    return d


def _args(d, tmp_path):
    return types.SimpleNamespace(tro_giup=str(d), package="com.ai.app", out_dir=str(tmp_path / "out"))


def _chay(monkeypatch, d, tmp_path, truoc_case=None):
    da_chay: list[str] = []

    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        key = runs[0]["x"]
        da_chay.append(key)
        if truoc_case:
            truoc_case(key)
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline

    monkeypatch.setattr(case_run, "run_case", run_case)
    kq = asyncio.run(th.chay(_args(d, tmp_path), None, "H"))
    return kq, da_chay


def _trang_thai(d):
    return [u["trang_thai"] for u in json.loads((d / "queue.json").read_text(encoding="utf-8"))["don_vi"]]


def test_hai_don_vi_ghi_du_record_kem_may(moi_truong, monkeypatch):
    d = _hang(moi_truong)
    kq, da_chay = _chay(monkeypatch, d, moi_truong)
    assert da_chay == KEYS
    assert kq == {"serial": "H", "so_don_vi": 2, "so_case": 4}
    ghi = json.loads((d / "kq-H.luot.json").read_text(encoding="utf-8"))["records"]
    assert [r["key"] for r in ghi] == KEYS
    assert all(r["may"] == "H" for r in ghi)
    assert _trang_thai(d) == ["xong", "xong"]
    # khoa don vi da nha: nguoi khac lay duoc lai neu can
    assert chia_luot_hang.lay(d, "X") is None


def test_khac_version_thi_khong_chay_case(moi_truong, monkeypatch):
    d = _hang(moi_truong)

    async def phien_ban(client, serial, package):
        return {"versionName": "1.0", "versionCode": "11"}

    monkeypatch.setattr(chia_luot_leader, "_phien_ban_app", phien_ban)
    kq, da_chay = _chay(monkeypatch, d, moi_truong)
    assert "versionCode" in kq["loi"] and da_chay == []
    assert _trang_thai(d) == ["cho", "cho"]


def test_may_hong_thi_khong_chay_case(moi_truong, monkeypatch):
    d = _hang(moi_truong)

    async def kiem_may(client, serial, package, out_dir):
        return [{"ten": "Màn hình", "trang_thai": preflight.LOI, "chi_tiet": "máy đang khoá màn hình"}]

    monkeypatch.setattr(preflight, "kiem_may", kiem_may)
    kq, da_chay = _chay(monkeypatch, d, moi_truong)
    assert "khoá màn hình" in kq["loi"] and da_chay == []


def test_leader_da_xong_thi_thoat(moi_truong, monkeypatch):
    d = _hang(moi_truong)
    chia_luot_hang.nha_leader(d)
    kq, da_chay = _chay(monkeypatch, d, moi_truong)
    assert kq == {"serial": "H", "bo_qua": "leader đã xong"} and da_chay == []


def test_dat_dung_giua_chung_thi_xong_don_vi_dang_chay_roi_thoat(moi_truong, monkeypatch):
    d = _hang(moi_truong)
    kq, da_chay = _chay(monkeypatch, d, moi_truong,
                        truoc_case=lambda k: chia_luot_hang.dat_dung(d, "H") if k == "k0" else None)
    assert da_chay == ["k0", "k1"] and kq["so_don_vi"] == 1
    assert _trang_thai(d) == ["xong", "cho"]


def test_don_vi_bi_chan_tren_may_nay_de_lai_cho_leader(moi_truong, monkeypatch):
    d = _hang(moi_truong)
    monkeypatch.setattr(th.precond_android, "thieu_android",
                        lambda tien_dk, release, sdk=0: ["can Android < 8"] if "k0" in tien_dk else [])
    monkeypatch.setattr(th.fo_ngon_ngu, "tien_dk_chuoi", lambda key, runnable: key)
    kq, da_chay = _chay(monkeypatch, d, moi_truong)
    assert da_chay == ["k2", "k3"] and kq["so_don_vi"] == 1
    assert _trang_thai(d) == ["cho", "xong"]
