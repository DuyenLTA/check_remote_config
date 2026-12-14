"""May helper cua luot chia: tu choi may hong / khac ban app, chay tung don vi tu hang chung, ghi record kem may."""

from __future__ import annotations

import asyncio
import json
import types
from pathlib import Path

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

    async def kiem_may(client, serial, package, out_dir, doc_firebase=True):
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

    async def kiem_may(client, serial, package, out_dir, doc_firebase=True):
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


# --- baseline RC lay tu meta cua leader, khong doc Firebase ---

FB = {"project": "proj-x", "app_id": "1:2:android:3", "api_key": "k", "package": "com.ai.app", "version": "1.0"}


def _hang_meta(tmp_path, **them):
    d = tmp_path / "chia"
    chia_luot_hang.tao(d, {**META, **them}, [["k0", "k1"], ["k2", "k3"]], [False, False])
    return d


def _cam_doc_firebase(monkeypatch):
    from rcr import rc_firebase, rc_firebase_app

    def cam(*a, **k):
        pytest.fail("helper khong duoc doc / go Remote Config tren server")
    monkeypatch.setattr(rc_firebase, "tra_het", cam)
    monkeypatch.setattr(rc_firebase_app, "doc_baseline", cam)
    monkeypatch.setattr(rc_baseline, "read", cam)


def test_helper_dung_baseline_tu_meta_va_bo_qua_doc_firebase_khi_kiem_may(moi_truong, monkeypatch):
    _cam_doc_firebase(monkeypatch)
    thay: dict = {}

    async def kiem_may(client, serial, package, out_dir, doc_firebase=True):
        thay["doc_firebase"] = doc_firebase
        return [{"ten": "Máy", "trang_thai": preflight.OK, "chi_tiet": serial}]
    monkeypatch.setattr(preflight, "kiem_may", kiem_may)
    d = _hang_meta(moi_truong, firebase=FB, rc_project="proj-x", rc_app_id=FB["app_id"], rc_configs={"x": "1"})
    baseline_nhan: list = []
    da_chay: list[str] = []

    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        baseline_nhan.append(baseline)
        da_chay.append(runs[0]["x"])
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline
    monkeypatch.setattr(case_run, "run_case", run_case)
    kq = asyncio.run(th.chay(_args(d, moi_truong), None, "H"))
    assert kq["so_don_vi"] == 2 and da_chay == KEYS
    assert thay["doc_firebase"] is False
    b = baseline_nhan[0]
    assert b.firebase == FB and b.configs == {"x": "1"} and b.serial == "H" and b.write_mode == "firebase"


def test_helper_ban_release_khong_co_baseline_meta_ma_doc_that_bai_thi_bao_loi_khong_chay(moi_truong, monkeypatch):
    from rcr.models import RcError

    async def doc(*a, **k):
        raise RcError("đang chia lượt: bị chặn")
    monkeypatch.setattr(rc_baseline, "read", doc)
    d = _hang(moi_truong)
    kq, da_chay = _chay(monkeypatch, d, moi_truong)
    assert "baseline" in kq["loi"] and da_chay == [] and _trang_thai(d) == ["cho", "cho"]


# --- co nha may cu, out_dir, khong_chuoi, ghi file loi ---

def test_helper_ton_trong_co_dung_co_san_khi_vao(moi_truong, monkeypatch):
    # Bot xoa co cu truoc khi tao helper; co nao co luc helper khoi dong la co moi (bot xin nha may luc cai build).
    d = _hang(moi_truong)
    chia_luot_hang.dat_dung(d, "H")
    kq, da_chay = _chay(monkeypatch, d, moi_truong)
    assert da_chay == [] and kq["so_don_vi"] == 0


def test_helper_xoa_chi_co_cua_minh(moi_truong, monkeypatch):
    d = _hang(moi_truong)
    chia_luot_hang.dat_dung(d, "KHAC")
    _chay(monkeypatch, d, moi_truong)
    assert chia_luot_hang.bi_dung(d, "KHAC")


def test_helper_dung_out_dir_cua_leader_cho_case(moi_truong, monkeypatch):
    out_leader = moi_truong / "out-leader"
    d = _hang_meta(moi_truong, out_dir=str(out_leader))
    thay: list[str] = []

    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        thay.append(kw["out_dir"])
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline
    monkeypatch.setattr(case_run, "run_case", run_case)
    args = _args(d, moi_truong)
    args.out_dir = str(moi_truong / "out-mac-dinh-cua-helper")
    asyncio.run(th.chay(args, None, "H"))
    assert thay and set(thay) == {str(out_leader)}
    # duong dan anh trong record phan giai duoc duoi out cua leader (noi leader dung report)
    assert (out_leader / "x.png").resolve().is_relative_to(Path(thay[0]).resolve())


def test_helper_ton_trong_khong_chuoi_cua_leader(moi_truong, monkeypatch):
    d = _hang_meta(moi_truong, co={"no_walk": True, "no_dex_check": True, "khong_chuoi": True})
    thay = []
    real = th._args_don_vi
    monkeypatch.setattr(th, "_args_don_vi", lambda *a: thay.append(real(*a)) or thay[-1])
    _chay(monkeypatch, d, moi_truong)
    assert thay and all(a.khong_chuoi is True for a in thay)
    d2 = moi_truong / "chia2"
    chia_luot_hang.tao(d2, META, [["k0"]], [False])
    assert real(META, ["k0"], d2, moi_truong).khong_chuoi is False


def test_helper_ghi_file_luot_loi_thi_khong_danh_dau_xong(moi_truong, monkeypatch):
    d = _hang(moi_truong)

    that = run_batch.luot_file.ghi
    lan = []

    def hong(*a, **k):          # chi lan ghi giua don vi hong; lan ghi cuoi se thanh cong -> truoc day van danh dau xong
        lan.append(1)
        if len(lan) == 1:
            raise PermissionError("file bi khoa")
        return that(*a, **k)
    monkeypatch.setattr(run_batch.luot_file, "ghi", hong)

    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline
    monkeypatch.setattr(case_run, "run_case", run_case)
    with pytest.raises(OSError):
        asyncio.run(th.chay(_args(d, moi_truong), None, "H"))
    assert "xong" not in _trang_thai(d)            # van `chay` voi khoa nha: leader thu hoi chay lai


def _server_rc(monkeypatch, tmp_path, hong=False):
    """Server RC gia (thay `_sua`); `hong` -> moi lan go / gan key deu loi mang."""
    from test_khoa_rc import Server
    from rcr import rc_firebase
    from rcr.models import RcError

    s = Server()
    s.hong = hong

    def sua(project, ham, dk):
        if s.hong:
            raise RcError("mất mạng")
        return Server.sua(s, project, ham, dk)
    monkeypatch.setattr(rc_firebase, "_sua", sua)
    return s


def _luot_ban_release(moi_truong, monkeypatch, giu_rc, don_vi=(("k0", "k1"), ("k2", "k3"))):
    d = moi_truong / "chia"
    meta = {**META, "firebase": {**FB, "project": "proj"}, "rc_project": "proj", "rc_configs": {"x": "1"}}
    chia_luot_hang.tao(d, meta, [list(u) for u in don_vi], [giu_rc] * len(don_vi))
    return d


def _run_case_mo_cua_so_ro_ri(monkeypatch, server):
    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        khoa_rc.dat_rieng("proj", {runs[0]["x"]: "0"})       # publish ngoai cua so: tu mo, khong ai dong
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline
    monkeypatch.setattr(case_run, "run_case", run_case)


@pytest.mark.parametrize("giu_rc", [False, True])
def test_helper_cua_so_tu_mo_khong_giu_khoa_va_key_ve_sach_truoc_khi_danh_dau_xong(moi_truong, monkeypatch, giu_rc):
    s = _server_rc(monkeypatch, moi_truong)
    d = _luot_ban_release(moi_truong, monkeypatch, giu_rc)
    _run_case_mo_cua_so_ro_ri(monkeypatch, s)
    kq = asyncio.run(th.chay(_args(d, moi_truong), None, "H"))
    assert kq["so_don_vi"] == 2 and _trang_thai(d) == ["xong", "xong"]
    assert s.keys() == [] and khoa_rc._st.fd is None


def test_helper_tra_key_hong_cuoi_don_vi_van_danh_dau_xong_khong_chay_lai(moi_truong, monkeypatch):
    s = _server_rc(monkeypatch, moi_truong)
    d = _luot_ban_release(moi_truong, monkeypatch, True, don_vi=(("k0", "k1"),))

    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        khoa_rc.dat_rieng("proj", {runs[0]["x"]: "0"})
        s.hong = True                                         # tu day tra key deu hong
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline
    monkeypatch.setattr(case_run, "run_case", run_case)
    nhat_ky: list[str] = []
    asyncio.run(th.chay(_args(d, moi_truong), None, "H", nhat_ky.append))
    assert _trang_thai(d) == ["xong"] and khoa_rc._st.fd is None
    assert any("mất mạng" in m for m in nhat_ky)
