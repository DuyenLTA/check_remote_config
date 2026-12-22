"""Luot verify gom bug khac nhom case (AIP872 2.1.0 (21)): EV-06 + HT-11 (checklist) + IAA-09-01 (IAA) phai duoc tach
nhom va chay lan luot, khong ném "không chạy lẫn các nhóm case" lam dung ca luot."""

from pathlib import Path

import pytest

from rcr import bot_chay_claude as c

CASES = ["EV-06", "HT-11", "IAA-09-01"]
BUGS = [{"key": "AIP872-144", "case": "EV-06"}, {"key": "AIP872-141", "case": "HT-11"},
        {"key": "AIP872-140", "case": "IAA-09-01"}]


def test_lenh_van_tu_choi_tron_nhom():
    with pytest.raises(ValueError, match="không chạy lẫn"):
        c.lenh("com.apero.app", "emulator-5554", CASES)


def test_chay_tach_nhom_va_chay_lan_luot(monkeypatch, tmp_path: Path):
    goi: list[tuple[list[str], list[str]]] = []

    def gia(package, serial, repo, timeout, log_dir, cases=None, *a, verify_bugs=None, **k):
        goi.append((cases, [b["case"] for b in verify_bugs or []]))
        return {"trang_thai": "XONG", "tom_tat": "ok", "cases": [{"case": x, "ket_qua": "PASS"} for x in cases],
                "bugs": [], "anh_huong": []}

    monkeypatch.setattr(c, "_chay_mot_nhom", gia)
    kq = c.chay("com.apero.app", "emulator-5554", tmp_path, 60, tmp_path, CASES, verify_bugs=BUGS)
    assert goi == [(["EV-06", "HT-11"], ["EV-06", "HT-11"]), (["IAA-09-01"], ["IAA-09-01"])]
    assert kq["trang_thai"] == "XONG"
    assert {x["case"] for x in kq["cases"]} == set(CASES)
