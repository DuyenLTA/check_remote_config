"""Khoa RC theo package: chi gan them / go dung key cua minh tren dieu kien testvsl, tuan tu giua cac tien trinh."""

from __future__ import annotations

import asyncio
import copy
import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from rcr import case_run, khoa_rc, khoa_rc_cho_app_lay_rc as cho, khoa_rc_cua_so as cs, rc_firebase as f, rc_firebase_app, rc_patch, rc_verify

SRC = Path(__file__).resolve().parents[1] / "src"
PKG = "com.test.app"


def _template():
    return {"conditions": [{"name": "testvsl", "expression": "app.version.contains(['1.0'])"},
                           {"name": "khac", "expression": "device.country in ['CN']"}],
            "parameters": {"a": {"defaultValue": {"value": "1"}, "conditionalValues": {"khac": {"value": "9"}}},
                           "b": {"defaultValue": {"value": "2"}}}}


class Server:
    """Thay `_sua`: ap ham sua len template trong bo nho, van qua chot chan 'chi doi testvsl' that."""

    def __init__(self):
        self.t = _template()
        self.puts = 0

    def sua(self, project, sua, dk):
        cu = copy.deepcopy(self.t)
        moi = sua(copy.deepcopy(self.t))
        f.chi_doi_dieu_kien(cu, moi, dk)
        self.t = moi
        self.puts += 1
        return self.puts

    def keys(self):
        return sorted(f.keys_dang_gan(self.t))


@pytest.fixture
def server(monkeypatch, tmp_path):
    s = Server()
    monkeypatch.setattr(f, "_sua", s.sua)
    # Khi chia, cam tuyet doi hai ham go key cua may khac.
    for ten in ("dat", "tra_het"):
        monkeypatch.setattr(f, ten, lambda *a, **k: pytest.fail("chia: khong duoc goi dat/tra_het"))
    monkeypatch.setattr(khoa_rc, "OUT", tmp_path)
    khoa_rc.bat(PKG, tmp_path / "chia")
    yield s
    khoa_rc.tat()


def _bl():
    return SimpleNamespace(package=PKG, serial="S", firebase={"project": "proj"})


def test_dat_rieng_chi_them_key_minh_va_giu_key_nguoi_khac(server):
    f.gan(server.t, {"nguoi_khac": "x"})
    khoa_rc.dat_rieng("proj", {"a": "0"})
    khoa_rc.dat_rieng("proj", {"b": "7"})          # case sau: key cu cua minh (a) bi go, key nguoi khac con
    assert server.keys() == ["b", "nguoi_khac"]
    assert server.t["parameters"]["a"]["defaultValue"] == {"value": "1"}
    assert server.t["parameters"]["a"]["conditionalValues"] == {"khac": {"value": "9"}}
    assert [c["name"] for c in server.t["conditions"]] == ["testvsl", "khac"]


def test_tra_cua_minh_chi_go_key_minh_va_xoa_so(server, tmp_path):
    f.gan(server.t, {"nguoi_khac": "x"})
    khoa_rc.dat_rieng("proj", {"a": "0", "b": "7"})
    assert json.loads((tmp_path / f".rc-{PKG}.so.json").read_text())["keys"] == ["a", "b"]
    khoa_rc.tra_cua_minh("proj")
    assert server.keys() == ["nguoi_khac"] and not (tmp_path / f".rc-{PKG}.so.json").exists()
    puts = server.puts
    khoa_rc.tra_cua_minh("proj")                   # khong con key -> khong publish them
    assert server.puts == puts


def test_dat_rieng_ngoai_cua_so_tu_mo_va_tra_cua_minh_nha_khoa(server, tmp_path):
    khoa_rc.dat_rieng("proj", {"a": "0"})
    assert khoa_rc._st.sau == 1
    khoa_rc.tra_cua_minh("proj")
    assert khoa_rc._st.sau == 0 and khoa_rc._st.fd is None


def test_nguoi_giu_truoc_chet_thi_nguoi_sau_don_key_mo_coi(server, tmp_path):
    f.gan(server.t, {"a": "0", "nguoi_khac": "x"})
    (tmp_path / f".rc-{PKG}.so.json").write_text(
        json.dumps({"project": "proj", "pid": 1, "keys": ["a"]}), encoding="utf-8")
    khoa_rc._vao("proj")
    try:
        assert server.keys() == ["nguoi_khac"]
        assert not (tmp_path / f".rc-{PKG}.so.json").exists()
    finally:
        khoa_rc._ra("proj")


def test_giu_don_vi_tai_nhap_cua_so_case_ben_trong_khong_tra_key(server):
    async def chay():
        async with cs.giu_don_vi(_bl()):
            await cs.mo_cua_so(_bl())
            khoa_rc.dat_rieng("proj", {"a": "0"})
            await cs.dong_cua_so(_bl())
            assert server.keys() == ["a"] and khoa_rc._st.sau == 1      # van giu key + khoa
            async with cs.cua_so(_bl()):
                assert khoa_rc._st.sau == 2
        assert server.keys() == [] and khoa_rc._st.sau == 0 and khoa_rc._st.fd is None
    asyncio.run(chay())


def test_cua_so_case_dong_thi_tra_key_va_nha_khoa(server):
    async def chay():
        await cs.mo_cua_so(_bl())
        await cs.mo_cua_so(_bl())             # mo lai khong cong don
        khoa_rc.dat_rieng("proj", {"a": "0"})
        await cs.dong_cua_so(_bl())
        assert server.keys() == [] and khoa_rc._st.fd is None
    asyncio.run(chay())


def test_case_nem_loi_giua_cua_so_van_tra_key_va_nha_khoa(server):
    @cs.dong_khi_loi
    async def apply_case(client, baseline):
        await cs.mo_cua_so(baseline)
        khoa_rc.dat_rieng("proj", {"a": "0"})
        raise RuntimeError("adb dut")

    with pytest.raises(RuntimeError):
        asyncio.run(apply_case(None, _bl()))
    assert server.keys() == [] and khoa_rc._st.fd is None


_SCRIPT = """
import sys, time
from pathlib import Path
from rcr import khoa_rc, rc_firebase
out, log, ten, giu = Path(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4])
khoa_rc.OUT = out
rc_firebase.tra = lambda p, k: None
khoa_rc.bat("com.x.y", out)
khoa_rc._vao("p")
open(log, "a").write(f"{ten} vao {time.time()}\\n")
time.sleep(giu)
open(log, "a").write(f"{ten} ra {time.time()}\\n")
khoa_rc._ra("p")
"""


def test_hai_tien_trinh_cung_package_khong_chong_cua_so(tmp_path):
    kich = tmp_path / "kich.py"
    kich.write_text(_SCRIPT, encoding="utf-8")
    nhat_ky = tmp_path / "nhat-ky.txt"
    nhat_ky.write_text("", encoding="utf-8")

    def chay(ten, giu):
        return subprocess.Popen([sys.executable, str(kich), str(tmp_path), str(nhat_ky), ten, str(giu)],
                                env={**__import__("os").environ, "PYTHONPATH": str(SRC)})
    a = chay("A", 1.5)
    han = time.time() + 20
    while "A vao" not in nhat_ky.read_text() and time.time() < han:
        time.sleep(0.05)
    b = chay("B", 0.2)
    assert a.wait(30) == 0 and b.wait(30) == 0
    moc = {(d[0], d[1]): float(d[2]) for d in (ln.split() for ln in nhat_ky.read_text().splitlines())}
    assert moc[("B", "vao")] >= moc[("A", "ra")] - 0.01          # B chi vao sau khi A ra
    assert moc[("A", "vao")] < moc[("B", "vao")]


def _verify_bl():
    return SimpleNamespace(package=PKG, serial="S", firebase={"project": "proj"})


def test_rc_verify_dung_anh_server_khi_chia_sau_khi_tra_key(server, monkeypatch):
    live = {"v": {"a": "0"}}
    goi = []
    monkeypatch.setattr(rc_firebase_app, "gia_tri_that", lambda info: goi.append(1) or dict(live["v"]))

    async def chay():
        await cs.mo_cua_so(_bl())
        khoa_rc.dat_rieng("proj", {"a": "0"})
        assert (await rc_verify.verify(None, _verify_bl(), {"a": "0"})).ok     # trong cua so: doc server that
        await cs.dong_cua_so(_bl())
        live["v"] = {}                                                          # server da sach key cua case
        assert (await rc_verify.verify(None, _verify_bl(), {"a": "0"})).ok     # ngoai cua so: dung anh
        assert len(goi) == 1
        khoa_rc.dat_rieng("proj", {"a": "5"})                                   # case moi: anh cu het gia tri
        assert not (await rc_verify.verify(None, _verify_bl(), {"a": "5"})).ok
        assert len(goi) == 2
        await cs.dong_cua_so(_bl())
    asyncio.run(chay())


# --- che do chia TAT: y het hom nay ---

def test_chia_tat_patch_restore_verify_goi_dung_nhu_cu(monkeypatch):
    assert not khoa_rc.dang_chia()
    goi = []
    monkeypatch.setattr(f, "dat", lambda p, gt: goi.append(("dat", p, gt)) or 1)
    monkeypatch.setattr(f, "tra_het", lambda p: goi.append(("tra_het", p)) or 2)
    monkeypatch.setattr(f, "_sua", lambda *a, **k: pytest.fail("chia tat: khong duoc dung _sua"))
    monkeypatch.setattr(khoa_rc, "_vao", lambda *a: pytest.fail("chia tat: khong duoc khoa"))
    live = {"v": {"a": "0"}}
    monkeypatch.setattr(rc_firebase_app, "gia_tri_that", lambda info: goi.append("doc") or dict(live["v"]))
    asyncio.run(rc_patch.patch(None, _verify_bl(), {"a": "0"}))
    assert asyncio.run(rc_verify.verify(None, _verify_bl(), {"a": "0"})).ok
    live["v"] = {}
    assert not asyncio.run(rc_verify.verify(None, _verify_bl(), {"a": "0"})).ok   # luon doc server that
    asyncio.run(rc_patch.restore(None, _verify_bl()))
    assert goi == [("dat", "proj", {"a": "0"}), "doc", "doc", ("tra_het", "proj")]
    assert khoa_rc.anh_server("proj") is None


def test_chia_bat_patch_restore_khong_goi_dat_tra_het(server):
    asyncio.run(rc_patch.patch(None, _verify_bl(), {"a": "0"}))
    assert server.keys() == ["a"]
    asyncio.run(rc_patch.restore(None, _verify_bl()))
    assert server.keys() == [] and khoa_rc._st.fd is None


def test_apply_case_chia_tat_khong_dong_vao_khoa(monkeypatch):
    async def hong(client, baseline, *a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(cs, "dong_cua_so", lambda b: pytest.fail("chia tat"))
    with pytest.raises(RuntimeError):
        asyncio.run(cs.dong_khi_loi(hong)(None, _verify_bl()))
    assert hasattr(case_run.apply_case, "__wrapped__")


# --- cho app lay RC ---

def _nhanh(monkeypatch, san=0.05, tran=0.4):
    from rcr import device_reset
    monkeypatch.setattr(cho, "SAN_S", san)
    monkeypatch.setattr(device_reset, "WAIT_FRC", tran)
    monkeypatch.setattr(device_reset, "POLL_INTERVAL", 0.01)


def test_cho_app_lay_rc_cho_du_san_roi_toi_request_ad_dau(monkeypatch):
    _nhanh(monkeypatch)
    ad = {"co": True}

    async def request(client, baseline):
        return ad["co"]
    monkeypatch.setattr(cho, "da_request_ad", request)
    t0 = time.monotonic()
    assert asyncio.run(khoa_rc.cho_app_lay_rc(None, _bl())) == "request_ad"
    assert time.monotonic() - t0 >= 0.05                  # request ad toi som van phai cho het san


def test_cho_app_lay_rc_khong_thay_request_thi_tran(monkeypatch):
    _nhanh(monkeypatch)

    async def khong(client, baseline):
        return False
    monkeypatch.setattr(cho, "da_request_ad", khong)
    t0 = time.monotonic()
    assert asyncio.run(khoa_rc.cho_app_lay_rc(None, _bl())) == "tran"
    assert time.monotonic() - t0 < 2


def test_cho_app_lay_rc_tin_hieu_log_thang_du_phong(monkeypatch):
    _nhanh(monkeypatch, san=5)

    async def xong(client, baseline):
        return True
    monkeypatch.setattr(cho, "tin_hieu_log", xong)
    assert asyncio.run(khoa_rc.cho_app_lay_rc(None, _bl())) == "log"


def test_cho_app_lay_rc_doc_log_hong_thi_cho_toi_tran(monkeypatch):
    _nhanh(monkeypatch)

    async def hong(client, baseline):
        raise OSError("adb")
    monkeypatch.setattr(cho, "da_request_ad", hong)
    assert asyncio.run(khoa_rc.cho_app_lay_rc(None, _bl())) == "tran"


def test_da_ap_rc_nhan_dong_log_that_cua_sdk_firstopen():
    assert cho.da_ap_rc("1797 25762 25880 D FirstOpenSDK: Handle remote config in 17.087242ms")
    assert cho.da_ap_rc("12-14 15:40:01.1 D FirstOpenSDK: Fetch firebase successfully in 1.5s")
    assert not cho.da_ap_rc("D FirstOpenSDK: Fetch firebase started")
    assert not cho.da_ap_rc("")


def test_tin_hieu_log_doc_logcat_theo_pid_cua_app(monkeypatch):
    from rcr import sdk_probe

    async def pid(client, serial, package):
        return "4242"
    monkeypatch.setattr(sdk_probe, "pid_of", pid)

    class _Client:
        def __init__(self, out):
            self.out, self.goi = out, []

        async def _run(self, *a, **k):
            self.goi.append(a)
            return self.out, "", 0
    co = _Client("D FirstOpenSDK: Fetch firebase started\nD FirstOpenSDK: Handle remote config in 9ms\n")
    assert asyncio.run(cho.tin_hieu_log(co, _bl())) is True
    assert "--pid" in co.goi[0] and "4242" in co.goi[0] and "FirstOpenSDK:V" in co.goi[0]
    assert asyncio.run(cho.tin_hieu_log(_Client("D FirstOpenSDK: Fetch firebase started\n"), _bl())) is None


_SCRIPT_GIANH = """
import sys, time
from pathlib import Path
from rcr import khoa_rc, rc_firebase
out, log, ten, so_lan, giu = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]), float(sys.argv[5])
khoa_rc.OUT = out
rc_firebase.tra = lambda p, k: None
khoa_rc.bat("com.x.y", out)
for i in range(so_lan):
    khoa_rc._vao("p")
    open(log, "a").write(f"{ten} vao {time.time()}\\n")
    time.sleep(giu)
    khoa_rc._ra("p")
"""


def test_may_vua_nha_khoa_khong_gianh_lai_truoc_may_dang_cho(tmp_path):
    kich = tmp_path / "gianh.py"
    kich.write_text(_SCRIPT_GIANH, encoding="utf-8")
    nhat_ky = tmp_path / "nhat-ky.txt"
    nhat_ky.write_text("", encoding="utf-8")

    def chay(ten, so_lan, giu):
        return subprocess.Popen([sys.executable, str(kich), str(tmp_path), str(nhat_ky), ten, str(so_lan), str(giu)],
                                env={**__import__("os").environ, "PYTHONPATH": str(SRC)})
    a = chay("A", 15, 0.3)          # A xin lai khoa ngay sau khi nha, 15 lan lien
    han = time.time() + 20
    while "A vao" not in nhat_ky.read_text() and time.time() < han:
        time.sleep(0.05)
    b = chay("B", 1, 0.1)
    assert a.wait(60) == 0 and b.wait(60) == 0
    thu_tu = [ln.split()[0] for ln in nhat_ky.read_text().splitlines()]
    # B bat dau cho khi A dang giu lan dau -> B phai vao som, khong doi A chay het 15 lan
    assert thu_tu.index("B") <= 4, thu_tu
