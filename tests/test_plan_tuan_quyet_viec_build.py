"""Viec cua build lay theo plan tuan (dong cua dung version), khong theo chu trong tin build."""

import datetime as dt

import openpyxl

from rcr import bot_cong_viec, build_ma_app, plan_tuan

NGAY = dt.date(2026, 12, 9)


def _plan(tmp_path, *dong):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "0712-11122026"
    ws.append(["STT", "Loại dự án", "OS", "Tên dự án", "App version", "Detail", "Ưu tiên", "PIC", "Trạng thái"])
    for d in dong:
        ws.append(d)
    f = tmp_path / "plan.xlsx"
    wb.save(f)
    return f


def _ap(monkeypatch, f, tin):
    monkeypatch.setenv(plan_tuan.ENV, "x")
    monkeypatch.setattr(plan_tuan, "tai", lambda link, out: f)
    return plan_tuan.ap_plan(tin, "out", NGAY)


def test_tin_ghi_next_gen_ma_plan_ghi_372_thi_chay_bo_tc(tmp_path, monkeypatch):
    """AIP882 4.6.0 (43) 09/12/2026: tin build ghi next-gen, plan ghi Apply SDK 3.7.2 -> bo TC tab 3.7.2."""
    f = _plan(tmp_path, [1, "VSL", "Android", "AIP882", "4.6.0", "- Apply SDK 3.7.2\n- Base 3.6.2", 1, "", ""],
              [2, "VSL", "Android", "AIP882", "", "test v4.6.0 doing", 1, "", ""])
    tin = build_ma_app.tach("AIP882 AI-Video v4.6.0 (43) apply sdk next-gen")
    assert build_ma_app.la_next_gen(tin)
    tin = _ap(monkeypatch, f, tin)
    assert not build_ma_app.la_next_gen(tin)
    assert tin["tutorial"] == "3.7.2" and tin["sdk"] is True and tin["tinh_nang"] == []
    assert "Apply SDK 3.7.2" in tin["theo_plan"]


def test_plan_ghi_tinh_nang_tin_khong_ghi_thi_chay_tinh_nang(tmp_path, monkeypatch):
    f = _plan(tmp_path, [1, "VSL", "Android", "AIP872", "2.0.0", "- Apply IAA\n- SDK Widget\n- Luồng gen ngầm", 1, "", ""],
              [2, "VSL", "Android", "AIP872", "2.2.0", "- Apply SDK 3.7.2", 1, "", ""])
    tin = _ap(monkeypatch, f, build_ma_app.tach("AIP872 v2.0.0 (15) apply sdk 3.7.2"))
    assert tin["tutorial"] == "" and tin["sdk"] is False
    assert tin["tinh_nang"] == ["iaa", "widget", "gen-ngam"] and build_ma_app.chi_tinh_nang(tin)


def test_plan_ghi_next_gen_thi_checklist(tmp_path, monkeypatch):
    f = _plan(tmp_path, [1, "VSL", "Android", "AIP918", "2.4.0", "- SDK Next Gen thêm SDK tiktok\n- Base 3.7.0", 1, "", ""])
    tin = _ap(monkeypatch, f, build_ma_app.tach("AIP918 v2.4.0 (9) apply tutorial 3.6.1"))
    assert build_ma_app.la_next_gen(tin)


def test_plan_khong_co_dong_version_thi_giu_tin_build_va_bao(tmp_path, monkeypatch):
    f = _plan(tmp_path, [1, "VSL", "Android", "AIP882", "4.5.0", "- Apply SDK 3.6.2", 1, "", ""])
    tin = _ap(monkeypatch, f, build_ma_app.tach("AIP882 v4.6.0 (43) apply sdk next-gen"))
    assert build_ma_app.la_next_gen(tin) and "theo_plan" not in tin
    assert "chưa có dòng AIP882 4.6.0 (43)" in tin["plan_thieu"]


def test_plan_chua_cau_hinh_hoac_hong_khong_chan(monkeypatch):
    tin = build_ma_app.tach("AIP882 v4.6.0 (43) apply sdk 3.7.2")
    monkeypatch.delenv(plan_tuan.ENV, raising=False)
    assert plan_tuan.ap_plan(tin, "out")["tutorial"] == "3.7.2"
    monkeypatch.setenv(plan_tuan.ENV, "x")

    def hong(link, out):
        raise RuntimeError("mat mang")
    monkeypatch.setattr(plan_tuan, "tai", hong)
    assert "mat mang" in plan_tuan.ap_plan(tin, "out")["plan_thieu"]


def test_tin_hoi_ghi_nguon_plan():
    c = {"ma": "AIP882", "ten": "AI-Video", "version": "4.6.0 (43)", "package": "p", "sdk": True,
         "tutorial": "3.7.2", "next_gen": None, "tinh_nang": [], "theo_plan": "- Apply SDK 3.7.2 - Base 3.6.2"}
    t = bot_cong_viec.tin_hoi(c)
    assert "next-gen" not in t and "Theo plan tuần: - Apply SDK 3.7.2" in t
    assert "tạm theo chữ trong tin build" in bot_cong_viec.tin_hoi({**c, "theo_plan": "", "plan_thieu": "plan x"})


def test_plan_doc_duoc_ma_khong_co_dong_thi_danh_dau_ngoai_plan(tmp_path, monkeypatch):
    f = _plan(tmp_path, [1, "VSL", "Android", "AIP882", "4.5.0", "- Apply SDK 3.6.2", 1, "", ""])
    assert _ap(monkeypatch, f, build_ma_app.tach("AIP882 v4.6.0 (43) apply sdk 3.7.2"))["ngoai_plan"] is True
    monkeypatch.delenv(plan_tuan.ENV)
    assert "ngoai_plan" not in plan_tuan.ap_plan(build_ma_app.tach("AIP882 v4.6.0 (43)"), "out", NGAY)


def test_build_bao_thu_7_thuoc_tab_tuan_do_khong_lan_tuan_khac(tmp_path, monkeypatch):
    """13/12/2026 (thu 7) AIP893 2.8.0 nam o tab 0712-11122026; 14/12 (thu 2) da sang tab moi."""
    f = _plan(tmp_path, [1, "VSL", "Android", "AIP893", "2.8.0", "- Apply SDK 3.7.2", 1, "", ""])
    monkeypatch.setenv(plan_tuan.ENV, "x")
    monkeypatch.setattr(plan_tuan, "tai", lambda link, out: f)
    tin = plan_tuan.ap_plan(build_ma_app.tach("AIP893 v2.8.0 (21)"), "out", dt.date(2026, 12, 13))
    assert "ngoai_plan" not in tin and tin["tutorial"] == "3.7.2"
    assert plan_tuan.yeu_cau(f, "AIP893", dt.date(2026, 12, 14)) is None


def test_build_bao_cuoi_tuan_sai_version_thi_bo(tmp_path, monkeypatch):
    """User chot 14/12/2026: thu 7 / CN van so voi plan tuan do - dung version moi nhan, sai thi bo."""
    f = _plan(tmp_path, [1, "VSL", "Android", "AIP872", "2.0.0", "- Apply IAA", 1, "", ""])
    monkeypatch.setenv(plan_tuan.ENV, "x")
    monkeypatch.setattr(plan_tuan, "tai", lambda link, out: f)
    for ngay in (dt.date(2026, 12, 12), dt.date(2026, 12, 13)):
        assert plan_tuan.ap_plan(build_ma_app.tach("AIP872 v1.9.1 (18)"), "out", ngay)["ngoai_plan"] is True
        assert "ngoai_plan" not in plan_tuan.ap_plan(build_ma_app.tach("AIP872 v2.0.0 (19)"), "out", ngay)
