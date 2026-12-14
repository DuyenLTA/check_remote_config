"""cham tay ghi de verdict dong: phai giu verdict tool truoc do trong `v_truoc`."""

from __future__ import annotations

from rcr import cham_tay


def _rec():
    return {"key": "C1", "verdict": "NEEDS_HUMAN",
            "lines": [{"e": "a", "v": "NEEDS_HUMAN", "r": ""}, {"e": "b", "v": "PASS", "r": ""}]}


def test_v_truoc_la_verdict_tool_truoc_khi_ghi_de():
    ra = cham_tay.cham(_rec(), [1], "PASS", "do tay OK")
    assert ra["cham_tay"][-1]["v_truoc"] == "NEEDS_HUMAN" and ra["cham_tay"][-1]["v"] == "PASS"
    assert ra["lines"][0]["v"] == "PASS"


def test_cham_lai_lan_hai_v_truoc_la_ket_qua_cham_tay_lan_dau():
    ra = cham_tay.cham(cham_tay.cham(_rec(), [1], "FAIL", "sai"), [1], "PASS", "do lai")
    assert [c["v_truoc"] for c in ra["cham_tay"]] == ["NEEDS_HUMAN", "FAIL"]
