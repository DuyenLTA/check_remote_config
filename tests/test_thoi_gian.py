"""Thoi gian chay tren report."""

import json

from rcr import luot_file, report_row, thoi_gian


def test_dinh_dang_ngan():
    assert thoi_gian.ngan(75) == "1:15" and thoi_gian.ngan(3725) == "1:02:05"
    assert thoi_gian.ngan(None) == "" and thoi_gian.ngan(0) == "0:00"


def test_tong_luot_tinh_ca_case_cu_chua_do():
    recs = [{"thoi_gian_s": 300}, {"thoi_gian_s": 420}, {}]
    assert thoi_gian.tong_luot(recs) == "12:00 · TB 6:00/case (2 case) · 1 case từ lượt cũ chưa đo"
    assert thoi_gian.tong_luot([{}]) == "—"


def test_the_tong_thoi_gian_canh_the_pass_fail():
    assert thoi_gian.the_tong([{"thoi_gian_s": 300}, {"thoi_gian_s": 420}, {}]) == {
        "tong": "12:00", "tb": "6:00", "so": 2, "thieu": 1, "ca_luot": ""}
    assert thoi_gian.the_tong([{}]) is None
    assert "tg" not in report_row.build({"key": "3.6.1#SDK361-R01-01", "thoi_gian_s": 372})   # bo tung case


def test_ca_luot_tu_moc_bot_toi_case_xong_cuoi(monkeypatch):
    """Ca luot = tu luc bot nhan job (truoc cai app) toi case xong cuoi - khong phai tong thoi gian lai case."""
    monkeypatch.setenv(thoi_gian.ENV_BAT_DAU, "1000")
    monkeypatch.setattr(thoi_gian.time, "time", lambda: 5000)
    recs = [{"thoi_gian_s": 60}, {"thoi_gian_s": 120, "xong_luc": 4000, "bat_dau_luc": 3880}]
    thoi_gian.dong_dau(recs)
    assert recs[0] == {"thoi_gian_s": 60, "xong_luc": 5000, "bat_dau_luc": 4940, "bat_dau_bot": 1000}
    assert recs[1]["xong_luc"] == 4000                     # record da dong dau thi giu nguyen
    assert thoi_gian.ca_luot(recs) == 4000
    assert thoi_gian.the_tong(recs)["ca_luot"] == "1:06:40"
    assert thoi_gian.tong_luot(recs) == "3:00 · TB 1:30/case (2 case) · cả lượt 1:06:40"


def test_khong_co_moc_bot_thi_tinh_tu_case_dau(monkeypatch):
    monkeypatch.delenv(thoi_gian.ENV_BAT_DAU, raising=False)
    recs = [{"thoi_gian_s": 100, "bat_dau_luc": 1000, "xong_luc": 1100}, {"thoi_gian_s": 50, "bat_dau_luc": 1400,
                                                                       "xong_luc": 1450}]
    assert thoi_gian.ca_luot(recs) == 450


def test_chia_nhom_iaa_gen_ngam_khong_de_case_0s(tmp_path, monkeypatch):
    """Case khung IAA / gen ngam ghi 0s; thoi gian lai ca nhom chia deu -> TB/case khong bi keo ve 0."""
    monkeypatch.delenv(thoi_gian.ENV_BAT_DAU, raising=False)
    monkeypatch.setattr(thoi_gian.time, "time", lambda: 10000)
    p = tmp_path / "x.luot.json"
    recs = [{"key": "a", "thoi_gian_s": 0, "bat_dau_luc": 8000, "xong_luc": 8000},
            {"key": "b", "thoi_gian_s": 0, "bat_dau_luc": 8000, "xong_luc": 8000}]
    luot_file.ghi(p, {"package": "com.x"}, recs, True)
    thoi_gian.chia_nhom_vao_file(str(p), "com.x", 1200)
    data = json.loads(p.read_text(encoding="utf-8"))
    assert [r["thoi_gian_s"] for r in data["records"]] == [600, 600]
    assert data["records"][0]["xong_luc"] == 10000 and data["records"][0]["bat_dau_luc"] == 8000
    assert data["package"] == "com.x" and data["xong"] is True
    assert thoi_gian.the_tong(data["records"])["ca_luot"] == "33:20"
