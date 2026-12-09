"""Test chay nhieu case lien tiep. Khong can may that.

Diem phai gac:
  - MOT case hong khong duoc giet ca luot (53 case chay 50 phut)
  - case hong van len report, khong bi bo qua im lang
  - mat ket noi may thi DUNG han: chay tiep la vo nghia
"""

from __future__ import annotations

import asyncio
import types

import pytest

from rcr import case_run, rc_patch, report_data, run_batch
from rcr.adb_parsers import AdbTransportError
from rcr.models import RcError

ARGS = types.SimpleNamespace(
    case="a,b,c", no_actions=True, no_walk=True, full_walk=False, keep=False, out_dir=".",
    no_dex_check=True, report="", app_label="", tab="", sdk="",
)
RUNNABLE = {k: {"runs": ({"k": "v"},), "precondition": "", "actions": (), "expects": ()}
            for k in ("a", "b", "c")}
ROWS = [{"key": k, "tab": "TC SDK 3.5.0", "label": f"case {k}"} for k in ("a", "b", "c")]


class FakeBaseline:
    serial = "S"
    package = "com.ai.app"
    configs = {"k": "v"}
    mirrored_keys = frozenset()


def run(monkeypatch, outcomes, lan=1):
    """outcomes: {key: Exception | verdict}"""
    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        key = run.order.pop(0)
        got = outcomes[key]
        if isinstance(got, list):          # ket qua tung lan chay lai
            got = got.pop(0)
            if outcomes[key]:
                run.order.insert(0, key)
        if isinstance(got, Exception):
            raise got
        if isinstance(got, dict):          # ket qua day du (vd co ad_click)
            return got, baseline
        return {"verdict": got, "runs": [{"overrides": {}, "verdict": got}]}, baseline

    run.order = ["a", "b", "c"]
    monkeypatch.setattr(run_batch, "LAN_CHAY_LAI", lan)
    monkeypatch.setattr(case_run, "run_case", run_case)
    monkeypatch.setattr(rc_patch, "restore", _noop_restore)
    monkeypatch.setattr(run_batch.tc_select, "pick", lambda runnable, k: k)
    return asyncio.run(
        run_batch.run_cases(None, FakeBaseline(), ARGS, RUNNABLE, ROWS, {"sdk": "3.5.0"})
    )


async def _noop_restore(client, baseline):
    return None


def test_mot_case_hong_khong_giet_ca_luot(monkeypatch):
    recs = run(monkeypatch, {"a": "PASS", "b": RcError("khong dat duoc swipe_onb2='null'"), "c": "PASS"})
    assert [r["key"] for r in recs] == ["a", "b", "c"]
    assert [r["verdict"] for r in recs] == ["PASS", "BLOCKED", "PASS"]
    # case hong van len report kem ly do that
    assert "swipe_onb2" in recs[1]["actual"]


def test_mat_ket_noi_may_thi_dung_han(monkeypatch):
    with pytest.raises(AdbTransportError):
        run(monkeypatch, {"a": "PASS", "b": AdbTransportError("device offline"), "c": "PASS"})


def test_case_hong_van_giu_ten_va_nhom_de_tim(monkeypatch):
    recs = run(monkeypatch, {"a": RcError("x"), "b": "PASS", "c": "PASS"})
    rec = report_data.error_record("a", ROWS[0], "x")
    assert rec["label"] == "case a" and rec["tab"] == "3.5.0"
    assert recs[0]["group"] == "Không chạy được"


def test_go_nham_ten_case_khong_lam_mat_ket_qua_da_chay(monkeypatch):
    """Ten case sai la loi cua nguoi go - khong duoc xoa cong cua 2 case truoc."""
    def pick(runnable, wanted):
        if wanted == "b":
            raise RcError(f"Case {wanted} khong ton tai")
        return wanted

    monkeypatch.setattr(run_batch.tc_select, "pick", pick)

    async def run_case(client, baseline, runs, pre, steps, expects, goto="", **kw):
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline

    monkeypatch.setattr(case_run, "run_case", run_case)
    monkeypatch.setattr(rc_patch, "restore", _noop_restore)
    recs = asyncio.run(
        run_batch.run_cases(None, FakeBaseline(), ARGS, RUNNABLE, ROWS, {"sdk": "3.5.0"})
    )
    assert [r["verdict"] for r in recs] == ["PASS", "BLOCKED", "PASS"]


def test_cong_tac_tong_ads_luon_bat_lam_nen_tru_khi_case_tu_dat(monkeypatch):
    """Sau `pm clear` config moi co enable_all_ads=false -> khong ads nao chay."""
    nhan: list[dict] = []

    async def run_case(client, baseline, runs, *a, **kw):
        nhan.extend(runs)
        return {"verdict": "PASS", "runs": [{"overrides": {}, "verdict": "PASS"}]}, baseline

    class Bl(FakeBaseline):
        configs = {"k": "v", "enable_all_ads": "false", "enable_all_ads_tutorial": "false"}

    runnable = {"a": {"runs": ({"k": "v"},), "precondition": "", "actions": (), "expects": ()},
                "b": {"runs": ({"enable_all_ads": "false"},), "precondition": "",
                      "actions": (), "expects": ()}}
    monkeypatch.setattr(case_run, "run_case", run_case)
    monkeypatch.setattr(run_batch.tc_select, "pick", lambda r, k: k)
    args = types.SimpleNamespace(**{**vars(ARGS), "case": "a,b"})
    asyncio.run(run_batch.run_cases(None, Bl(), args, runnable, ROWS, {"sdk": "3.5.0"}))
    assert nhan[0] == {"enable_all_ads": "true", "enable_all_ads_tutorial": "true", "k": "v"}
    assert nhan[1]["enable_all_ads"] == "false"          # case tu dat thi case thang
    assert "enable_all_ads_in_app" not in nhan[0]        # app khong co key thi khong them


def test_ket_qua_lo_lung_thi_tu_chay_lai_toi_khi_ra_PASS_FAIL(monkeypatch):
    """Report chi PASS/FAIL: doc file trung luc SDK ghi -> chay lai, khong BLOCKED."""
    recs = run(monkeypatch, {"a": [RcError("activate.json khong phai JSON"), "PASS"],
                             "b": ["NEEDS_HUMAN", "FAIL"], "c": "PASS"}, lan=3)
    assert [r["verdict"] for r in recs] == ["PASS", "FAIL", "PASS"]


def test_fail_mot_lan_la_du_khong_chay_lai_xac_nhan(monkeypatch):
    """User chot 24/10/2026: FAIL chay mot lan la du - chay lai xac nhan chi nhan doi thoi gian luot."""
    recs = run(monkeypatch, {"a": ["FAIL", "PASS"], "b": "PASS", "c": "PASS"}, lan=3)
    assert recs[0]["verdict"] == "FAIL"
    assert recs[0]["lich_su_verdict"] == ["FAIL"]
    assert not recs[0].get("khong_on_dinh")


def test_pass_ngay_lan_dau_khong_chay_lai(monkeypatch):
    recs = run(monkeypatch, {"a": "PASS", "b": "PASS", "c": "PASS"}, lan=3)
    assert [r["lich_su_verdict"] for r in recs] == [["PASS"]] * 3


def test_lan_cuoi_khong_ro_thi_giu_ket_qua_da_do(monkeypatch):
    recs = run(monkeypatch, {"a": ["NEEDS_HUMAN", "FAIL", "NEEDS_HUMAN", "NEEDS_HUMAN"],
                             "b": "PASS", "c": "PASS"}, lan=3)
    assert recs[0]["verdict"] == "FAIL"


CLICK = {"verdict": "BLOCKED", "ad_click": 2,
         "runs": [{"overrides": {}, "verdict": "BLOCKED", "ad_click": 2}]}


def test_ad_click_thi_chay_lai_case_mot_lan_va_khong_dung_luot(monkeypatch):
    """29/10/2026: moi may QA la may test AdMob - ad_click ghi vao report, chay lai
    case bi click roi chay tiep cac case sau (truoc do dung ca luot)."""
    recs = run(monkeypatch, {"a": [dict(CLICK), "PASS"], "b": "PASS", "c": "PASS"}, lan=3)
    assert [r["key"] for r in recs] == ["a", "b", "c"]
    assert recs[0]["verdict"] == "PASS" and recs[0]["lich_su_verdict"] == ["BLOCKED", "PASS"]
    assert recs[0]["ad_click_lan_truoc"] == 2


def test_chay_lai_van_ad_click_thi_giu_blocked_va_chay_tiep(monkeypatch):
    recs = run(monkeypatch, {"a": [dict(CLICK), dict(CLICK)], "b": "PASS", "c": "PASS"}, lan=3)
    assert recs[0]["verdict"] == "BLOCKED" and recs[0]["ad_click"] == 2
    assert recs[0]["lich_su_verdict"] == ["BLOCKED", "BLOCKED"]
    assert [r["verdict"] for r in recs[1:]] == ["PASS", "PASS"]


def test_precondition_khong_tao_duoc_thi_blocked_va_khong_chay_lai(monkeypatch):
    """Precondition may nay khong tao duoc (mediation test mode): lan nao cung NEEDS_HUMAN.
    Phai BLOCKED kem ly do, chay 1 lan."""
    monkeypatch.setitem(RUNNABLE["a"], "precondition", "1. Bật mediation test mode.")
    recs = run(monkeypatch, {"a": "NEEDS_HUMAN", "b": "PASS", "c": "PASS"}, lan=3)
    assert recs[0]["verdict"] == "BLOCKED" and recs[0]["lich_su_verdict"] == ["NEEDS_HUMAN"]
    assert any("mediation" in t for t in recs[0]["precondition_thieu"])
    assert [r["verdict"] for r in recs[1:]] == ["PASS", "PASS"]


def test_moi_case_ghi_thoi_gian_chay_len_report(monkeypatch):
    recs = run(monkeypatch, {"a": "PASS", "b": "FAIL", "c": "PASS"}, lan=3)
    assert all(isinstance(r["thoi_gian_s"], int) and r["thoi_gian_s"] >= 0 for r in recs)


def test_so_lan_chay_tab_sdk_va_tab_tinh_nang_deu_chay_lai_mot_lan():
    # SDK FO chay lai 1 lan tu 09/12/2026 (truoc la 3 lan); tinh nang chay lai 1 lan (user chot 16/11/2026)
    assert run_batch.so_lan_chay("3.6.1#SDK361-RG01-03") == 2
    assert run_batch.so_lan_chay("SDK361-R02-01") == 2
    for key in ("daily checkin#CHECKIN-R04-01", "rating#RATING-R01-01", "widget#WIDGET-R01-01", "GEN-R01-03"):
        assert run_batch.so_lan_chay(key) == 2


def test_tab_tinh_nang_chay_du_lan_thi_vong_gop_bo_qua():
    # AIP893 17/11/2026: rating chay 1 luot + 4 vong --gop, NEEDS_HUMAN khong doi o 2 vong cuoi
    from rcr import run_batch
    cu = {"key": "rating#RATING-R06-01", "lich_su_verdict": ["NEEDS_HUMAN", "NEEDS_HUMAN"], "code": "abc123"}
    assert run_batch.da_chay_du("rating#RATING-R06-01", cu, "abc123")
    # Tool vua sua (code khac) -> cho chay lai
    assert not run_batch.da_chay_du("rating#RATING-R06-01", cu, "def456")
    # Record cu chua ghi code (luot truoc ban sua nay) -> khong chan
    assert not run_batch.da_chay_du("rating#RATING-R06-01", {**cu, "code": None}, "abc123")
    # Moi chay 1 lan (tool tu dung chay lai) -> vong --gop van duoc chay them
    assert not run_batch.da_chay_du("rating#RATING-R06-01", {**cu, "lich_su_verdict": ["BLOCKED"]}, "abc123")
    # Cong don qua cac vong: vong truoc 1 lan + vong nay 1 lan = 2 -> du
    assert run_batch.da_chay_du("widget#W-01", {"lich_su_verdict": ["NEEDS_HUMAN"], "so_lan_tong": 2,
                                                 "code": "abc123"}, "abc123")


def test_tab_sdk_fo_cung_code_chay_du_2_lan_thi_vong_gop_bo_qua():
    """AIP886 2.9.0 08/12/2026: vong --gop chay lai 21 case SDK ~45 phut, case con mo van y het."""
    from rcr import run_batch
    cu = {"lich_su_verdict": ["NEEDS_HUMAN", "NEEDS_HUMAN"], "so_lan_tong": 2, "code": "abc123"}
    assert run_batch.da_chay_du("3.6.1#SDK361-102-01", cu, "abc123")
    assert not run_batch.da_chay_du("3.6.1#SDK361-102-01", cu, "def456")
    assert not run_batch.da_chay_du("3.6.1#SDK361-102-01", {**cu, "lich_su_verdict": ["BLOCKED"], "so_lan_tong": 1},
                                    "abc123")
