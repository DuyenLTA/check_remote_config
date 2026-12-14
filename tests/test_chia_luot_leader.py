"""Leader cua luot chia: cho tat thi y het cu, cho bat thi lay don vi tu hang chung va gop record cua helper."""

from __future__ import annotations

import asyncio
import json
import types

import pytest

from rcr import case_run, chia_luot_hang, chia_luot_leader, khoa_rc, luot_file, rc_patch, run_batch

KEYS = [f"k{i}" for i in range(8)]
RUNNABLE = {k: {"runs": ({"x": "1"},), "precondition": "", "actions": (), "expects": ()} for k in KEYS}
ROWS = [{"key": k, "tab": "TC SDK 3.5.0", "label": f"case {k}"} for k in KEYS]


class FakeBaseline:
    serial = "S"
    package = "com.ai.app"
    configs = {"x": "1"}
    mirrored_keys = frozenset()
    firebase: dict = {}


def _args(case=",".join(KEYS)):
    return types.SimpleNamespace(
        case=case, no_actions=True, no_walk=True, full_walk=False, keep=False, out_dir=".", no_dex_check=True,
        report="", app_label="", tab="", sdk="", tc="x.xlsx")


@pytest.fixture
def moi_truong(monkeypatch, tmp_path):
    monkeypatch.setattr(khoa_rc, "OUT", tmp_path / "out")
    monkeypatch.setattr(chia_luot_leader, "NHIP_S", 0.01)
    monkeypatch.setattr(rc_patch, "restore", _restore)
    monkeypatch.setattr(run_batch.tc_select, "pick", lambda runnable, k: k)
    yield tmp_path
    khoa_rc.tat()


async def _restore(client, baseline):
    return None


def chay(monkeypatch, tmp_path, truoc_case=None, bo_qua=frozenset(), goc=(), case=",".join(KEYS), baseline=None,
         args=None):
    """Chay run_cases voi run_case gia; `truoc_case(key)` cho test chen hanh vi cua helper. Tra (records, thu tu chay)."""
    da_chay: list[str] = []

    # Ten case suy tu `runs`: moi case co gia tri rieng de biet case nao dang chay.
    runnable = {k: {**v, "runs": ({"x": k},)} for k, v in RUNNABLE.items()}

    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        key = runs[0]["x"]
        da_chay.append(key)
        if truoc_case:
            truoc_case(key)
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline

    monkeypatch.setattr(case_run, "run_case", run_case)
    luot = {"path": tmp_path / "run.luot.json", "meta": {"package": "com.ai.app"}}
    recs = asyncio.run(run_batch.run_cases(None, baseline or FakeBaseline(), args or _args(case), runnable, ROWS, {"sdk": "3.5.0"},
                                           goc=goc, bo_qua=bo_qua, luot=luot))
    return recs, da_chay, luot["path"]


def test_co_tat_giu_nguyen_thu_tu_va_khong_co_truong_may(moi_truong, monkeypatch):
    monkeypatch.delenv("RCR_CHIA_LUOT", raising=False)
    recs, da_chay, _ = chay(monkeypatch, moi_truong)
    assert da_chay == KEYS
    assert [r["key"] for r in recs] == KEYS
    assert all("may" not in r for r in recs)
    assert not (moi_truong / "out").exists()


@pytest.mark.parametrize("them", [{"RCR_CHIA_LUOT": "0"}, {"RCR_CHIA_LUOT": ""}])
def test_co_khac_1_khong_chia(moi_truong, monkeypatch, them):
    for k, v in them.items():
        monkeypatch.setenv(k, v)
    recs, _, _ = chay(monkeypatch, moi_truong)
    assert all("may" not in r for r in recs)


def test_it_case_hon_nguong_khong_chia(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "9")
    recs, _, _ = chay(monkeypatch, moi_truong)
    assert [r["key"] for r in recs] == KEYS
    assert all("may" not in r for r in recs)
    assert not (moi_truong / "out").exists()


@pytest.mark.parametrize("co", ["khung", "keep"])
def test_che_do_dac_biet_va_helper_khong_chia(moi_truong, monkeypatch, co):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    args = _args()
    setattr(args, co, True)
    assert asyncio.run(chia_luot_leader.mo(args, RUNNABLE, {}, FakeBaseline(), frozenset(), print)) is None
    args = _args()
    args.tro_giup = "dir"
    assert asyncio.run(chia_luot_leader.mo(args, RUNNABLE, {}, FakeBaseline(), frozenset(), print)) is None
    args = _args()
    args.set = ["a=b"]
    assert asyncio.run(chia_luot_leader.mo(args, RUNNABLE, {}, FakeBaseline(), frozenset(), print)) is None


def test_bat_1_may_cung_ket_qua_va_don_dep(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")
    recs, da_chay, path = chay(monkeypatch, moi_truong)
    assert da_chay == KEYS
    assert [r["key"] for r in recs] == KEYS
    assert {r["may"] for r in recs} == {"S"}
    assert [r["key"] for r in json.loads(path.read_text(encoding="utf-8"))["records"]] == KEYS
    chia = moi_truong / "out" / "chia-luot"
    assert not list(chia.glob("dang-chay-*.json"))            # tro cho bot da go
    (thu_muc,) = [p for p in chia.iterdir() if p.is_dir()]
    assert chia_luot_hang.tien_do(thu_muc) == {"tong": 8, "xong": 8, "chay": {}, "cho": 0}
    assert not chia_luot_hang.con_song(thu_muc)               # leader.lock da nha
    assert not khoa_rc.dang_chia()


def _helper_lam_don_vi(moi_truong_dir, key_xuat):
    """Gia lap helper: lay don vi ke tiep, ghi kq-H.luot.json, danh dau xong."""
    d = khoa_rc._st.dir_chia
    u = chia_luot_hang.lay(d, "H")
    luot_file.ghi(d / "kq-H.luot.json", {"package": "com.ai.app"},
                  [{"key": k, "verdict": "PASS", "may": "H"} for k in u["keys"]], True)
    chia_luot_hang.hoan_thanh(d, u)
    key_xuat.extend(u["keys"])


def test_helper_giua_chung_file_luot_du_key_dung_thu_tu(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")
    cua_helper: list[str] = []
    recs, da_chay, path = chay(
        monkeypatch, moi_truong, truoc_case=lambda k: _helper_lam_don_vi(moi_truong, cua_helper) if k == "k2" else None)
    assert cua_helper == ["k3"]
    assert "k3" not in da_chay                                # leader khong chay lai case helper da lam
    assert [r["key"] for r in recs] == KEYS
    assert {r["key"]: r["may"] for r in recs}["k3"] == "H"
    assert [r["key"] for r in json.loads(path.read_text(encoding="utf-8"))["records"]] == KEYS


def test_helper_chet_giua_don_vi_leader_chay_lai_don_vi_do(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")

    def helper_chet(key):
        if key == "k0":
            u = chia_luot_hang.lay(khoa_rc._st.dir_chia, "H")
            u["khoa"].nha()                                   # chet: khoa don vi nha, trang thai van `chay`

    recs, da_chay, _ = chay(monkeypatch, moi_truong, truoc_case=helper_chet)
    assert da_chay == KEYS                                    # k1 (cua helper chet) leader chay lai
    assert [r["key"] for r in recs] == KEYS


def test_tiep_khong_chay_lai_case_da_xong(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")
    cu = [{"key": k, "verdict": "PASS"} for k in KEYS[:5]]
    recs, da_chay, _ = chay(monkeypatch, moi_truong, goc=cu, bo_qua=luot_file.da_xong(cu))
    assert da_chay == KEYS[5:]
    assert [r["key"] for r in recs] == KEYS


def test_record_helper_hong_bi_bo_qua_lan_do(moi_truong, monkeypatch, tmp_path):
    d = tmp_path / "luot"
    chia_luot_hang.tao(d, {}, [["a"]], [False])
    (d / "kq-H.luot.json").write_text("{ chua ghi xong", encoding="utf-8")
    luot_file.ghi(d / "kq-I.luot.json", {}, [{"key": "a"}], False)
    nguon = chia_luot_leader.NguonChia(d, tmp_path / "tro.json", FakeBaseline(), print)
    assert nguon.record_tro_giup() == [{"key": "a"}]
    chia_luot_hang.nha_leader(d)


def test_sap_theo_case_giu_record_ngoai_danh_sach_o_dau():
    rec = [{"key": "k2"}, {"key": "tool#x"}, {"key": "k0"}, {"key": "k1"}]
    ra = chia_luot_leader.sap_theo_case(rec, "k0,k1,k2", RUNNABLE)
    assert [r["key"] for r in ra] == ["tool#x", "k0", "k1", "k2"]


def test_helper_treo_qua_tran_thi_xin_dung_roi_bo_cuoc(moi_truong, monkeypatch, tmp_path):
    monkeypatch.setattr(chia_luot_leader, "TRAN_CHO_S", 0.05)
    monkeypatch.setattr(chia_luot_leader, "THEM_SAU_DUNG_S", 0.05)
    d = tmp_path / "luot"
    chia_luot_hang.tao(d, {}, [["a"]], [False])
    giu = chia_luot_hang.lay(d, "H")                          # helper song, giu khoa don vi, khong tra
    nguon = chia_luot_leader.NguonChia(d, tmp_path / "tro.json", FakeBaseline(), lambda _m: None)
    assert asyncio.run(nguon.lay_don_vi()) == []
    assert chia_luot_hang.bi_dung(d, "H")
    giu["khoa"].nha()
    chia_luot_hang.nha_leader(d)


def _meta_luot(tmp_path):
    (thu_muc,) = [p for p in (tmp_path / "out" / "chia-luot").iterdir() if p.is_dir()]
    return json.loads((thu_muc / "queue.json").read_text(encoding="utf-8"))["meta"], thu_muc


def test_meta_mang_baseline_sach_cua_leader_va_project_rc(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")

    class Release(FakeBaseline):
        app_id = "1:2:android:3"
        firebase = {"project": "proj-x", "app_id": "1:2:android:3", "package": "com.ai.app", "version": "1.0"}
    chay(monkeypatch, moi_truong, baseline=Release())
    meta, _ = _meta_luot(moi_truong)
    assert meta["firebase"] == Release.firebase and meta["rc_project"] == "proj-x"
    assert meta["rc_configs"] == {"x": "1"} and meta["rc_app_id"] == "1:2:android:3"
    from rcr import chia_luot_meta
    b = chia_luot_meta.baseline_tu_meta(meta, "H", "com.ai.app")
    assert b.firebase == Release.firebase and b.configs == {"x": "1"} and b.serial == "H"
    assert chia_luot_meta.baseline_tu_meta({**meta, "firebase": {}}, "H", "com.ai.app") is None


def test_meta_chep_bo_tc_vao_thu_muc_luot_va_ghi_duong_dan_tuyet_doi(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")
    chung = moi_truong / "tc-chung.xlsx"
    chung.write_bytes(b"ban-luc-bat-dau")
    args = _args()
    args.tc = str(chung)
    chay(monkeypatch, moi_truong, args=args)
    meta, thu_muc = _meta_luot(moi_truong)
    chung.write_bytes(b"lenh-khac-tai-lai-sheet")            # job khac tai lai file dung chung
    from pathlib import Path
    ban_chep = Path(meta["tc"])
    assert ban_chep.is_absolute() and ban_chep.parent.parent == thu_muc.resolve()
    assert ban_chep.read_bytes() == b"ban-luc-bat-dau" and meta["tc_nguon"] == str(chung)


def test_meta_mang_out_dir_tuyet_doi_va_khong_chuoi(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")
    args = _args()
    args.out_dir = str(moi_truong / "out-leader")
    args.khong_chuoi = True
    chay(monkeypatch, moi_truong, args=args)
    meta, _ = _meta_luot(moi_truong)
    assert meta["out_dir"] == str((moi_truong / "out-leader").resolve())
    assert meta["co"]["khong_chuoi"] is True and meta["co"]["chuoi"] is False


def test_record_helper_loi_chay_khong_de_len_ket_qua_that_cua_luot_truoc(moi_truong, monkeypatch):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")
    cu = [{"key": "k7", "verdict": "PASS"}]

    def helper_hong(key):
        if key == "k0":
            luot_file.ghi(khoa_rc._st.dir_chia / "kq-H.luot.json", {}, [{"key": "k7", "loi_chay": True, "may": "H"}], False)
    recs, da_chay, _ = chay(monkeypatch, moi_truong, truoc_case=helper_hong, goc=cu, bo_qua=frozenset({"k7"}))
    assert "k7" not in da_chay
    assert {r["key"]: r for r in recs}["k7"] == {"key": "k7", "verdict": "PASS"}


def _chay_meta_tiep_noi(moi_truong, monkeypatch, **co):
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    monkeypatch.setenv("RCR_CHIA_LUOT_TOI_THIEU", "2")
    args = _args()
    for k, v in co.items():
        setattr(args, k, v)
    return args


def test_meta_ghi_che_do_chuoi_leader_tu_bat_de_helper_khong_tu_quyet_lai(moi_truong, monkeypatch):
    args = _chay_meta_tiep_noi(moi_truong, monkeypatch)
    monkeypatch.setattr(run_batch, "tu_bat_chuoi", lambda runnable, case_arg: True)
    chay(monkeypatch, moi_truong, args=args)
    meta, _ = _meta_luot(moi_truong)
    assert meta["co"]["chuoi"] is True and meta["co"]["khong_chuoi"] is False


def test_meta_ghi_khong_chuoi_khi_leader_khong_bat_chuoi(moi_truong, monkeypatch):
    args = _chay_meta_tiep_noi(moi_truong, monkeypatch)
    chay(monkeypatch, moi_truong, args=args)           # khong case Tiep noi, khong co --chuoi
    meta, _ = _meta_luot(moi_truong)
    assert meta["co"]["chuoi"] is False and meta["co"]["khong_chuoi"] is True


def test_dong_van_nha_khoa_va_tat_chot_khi_unlink_file_tro_bi_tu_choi(moi_truong, monkeypatch, tmp_path):
    from pathlib import Path
    tro = tmp_path / "tro.json"
    tro.write_text("{}", encoding="utf-8")
    goc = tmp_path / "chia-luot" / "x"
    chia_luot_hang.tao(goc, {}, [["a"]], [False])
    khoa_rc.bat("com.ai.app", goc)
    nguon = chia_luot_leader.NguonChia(goc, tro, FakeBaseline(), lambda _m: None)

    def loi(self, *a, **kw):
        raise PermissionError("dang bi doc")
    monkeypatch.setattr(Path, "unlink", loi)
    asyncio.run(nguon.dong())
    assert not khoa_rc.dang_chia()                       # chot RC da tat
    assert not chia_luot_hang.con_song(goc)              # leader.lock da nha
