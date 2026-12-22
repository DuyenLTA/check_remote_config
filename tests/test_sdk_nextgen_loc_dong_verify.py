from rcr import sdk_nextgen_loc_dong_verify as loc
from rcr import verify_anh_huong


def _data():
    return {"meta": {"package": "p"}, "ket_qua": [{"ma": m, "ket": "KHOP"} for m in ("HT-01", "HT-11", "EV-06", "EV-07")]}


def test_luot_thuong_khong_loc(monkeypatch):
    monkeypatch.delenv(verify_anh_huong.ENV_CASE_BUG, raising=False)
    d = loc.chot(_data())
    assert "chi_dong" not in d["meta"]
    assert len(loc.cho_report(d)["ket_qua"]) == 4


def test_luot_verify_chi_giu_dong_bug_va_anh_huong(monkeypatch):
    monkeypatch.setenv(verify_anh_huong.ENV_CASE_BUG, "HT-11,EV-06,IAA-09-01")
    d = loc.chot(_data(), "ev-07 ")
    assert [r["ma"] for r in loc.cho_report(d)["ket_qua"]] == ["HT-11", "EV-06", "EV-07"]
    assert len(d["ket_qua"]) == 4              # ket-qua.json van du dong


def test_cham_tay_sau_do_van_giu_bo_loc(monkeypatch):
    monkeypatch.setenv(verify_anh_huong.ENV_CASE_BUG, "HT-11")
    d = loc.chot(_data())
    monkeypatch.delenv(verify_anh_huong.ENV_CASE_BUG)
    d = loc.chot(d)
    assert [r["ma"] for r in loc.cho_report(d)["ket_qua"]] == ["HT-11"]


def test_bug_khong_thuoc_checklist_hien_du(monkeypatch):
    monkeypatch.setenv(verify_anh_huong.ENV_CASE_BUG, "IAA-09-01")
    d = loc.chot(_data())
    assert len(loc.cho_report(d)["ket_qua"]) == 4
