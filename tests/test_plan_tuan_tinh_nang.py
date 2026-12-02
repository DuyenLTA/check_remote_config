from rcr import plan_tuan


def test_tinh_nang_lay_tu_scope_plan(monkeypatch):
    monkeypatch.setenv(plan_tuan.ENV, "https://docs.google.com/spreadsheets/d/x/edit")
    monkeypatch.setattr(plan_tuan, "tai", lambda link, out: "plan.xlsx")
    monkeypatch.setattr(plan_tuan, "yeu_cau", lambda f, ma, ngay: {"pham_vi": [
        "- Apply IAA\n- SDK Widget\n- SDK Rating\n- SDK Daily Checkin\n- Luồng gen ngầm\n- Uninstall",
        "- Apply SDK 3.7.2"]})
    assert plan_tuan.tinh_nang("AIP944", "out") == ["iaa", "widget", "rating", "daily checkin", "gen-ngam"]


def test_tinh_nang_plan_hong_hoac_chua_cau_hinh_tra_rong(monkeypatch):
    monkeypatch.delenv(plan_tuan.ENV, raising=False)
    assert plan_tuan.tinh_nang("AIP944", "out") == []
    monkeypatch.setenv(plan_tuan.ENV, "x")

    def hong(link, out):
        raise RuntimeError("mat mang")
    monkeypatch.setattr(plan_tuan, "tai", hong)
    assert plan_tuan.tinh_nang("AIP944", "out") == []
    monkeypatch.setattr(plan_tuan, "tai", lambda link, out: "p")
    monkeypatch.setattr(plan_tuan, "yeu_cau", lambda f, ma, ngay: None)
    assert plan_tuan.tinh_nang("AIP944", "out") == []


def test_tinh_nang_chi_lay_dong_plan_cua_version_build(tmp_path, monkeypatch):
    """AIP919 02/12/2026: dong 2.1.0 (Released) ghi IAA/Widget/..., dong 2.2.0 chi SDK -> build 2.2.0 khong chay tinh nang."""
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "3011-04122026"
    ws.append(["STT", "Loại dự án", "OS", "Tên dự án", "App version", "Detail", "Ưu tiên", "PIC", "Trạng thái"])
    ws.append([6, "VSL - Inhouse", "Android", "AIP919", "2.1.0", "- Apply IAA\n- SDK Widget\n- SDK Rating\n"
               "- SDK Daily Checkin\n- Luồng gen ngầm\n- Uninstall", 1, "Duyên", "Released"])
    ws.append([15, "VSL - Inhouse", "Android", "AIP919", "2.2.0", "- Apply SDK 3.6.2", 10, None, "Chưa có build"])
    f = tmp_path / "plan.xlsx"
    wb.save(f)
    monkeypatch.setenv(plan_tuan.ENV, "x")
    monkeypatch.setattr(plan_tuan, "tai", lambda link, out: f)
    import datetime as dt
    ngay = dt.date(2026, 12, 2)
    assert plan_tuan.tinh_nang("AIP919", "out", ngay, "2.2.0 (22)") == []
    assert plan_tuan.tinh_nang("AIP919", "out", ngay, "2.1.0 (18)") == ["iaa", "widget", "rating", "daily checkin",
                                                                      "gen-ngam"]
    assert "iaa" in plan_tuan.tinh_nang("AIP919", "out", ngay)      # khong biet version -> nhu cu
