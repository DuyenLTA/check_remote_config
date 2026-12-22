"""Dem bug Jira cua dung app + version, tao TRONG NGAY (gom ca bug o trang thai Request / backlog)."""

import datetime as dt

from rcr import report_hang_ngay_bug as b

NGAY = dt.date(2026, 12, 22)


def bug(key, tao, uu_tien="Medium", tt="Request", tom_tat="x", mo_ta="", versions=()):
    return {"key": key, "tao": tao, "uu_tien": uu_tien, "trang_thai": tt, "tom_tat": tom_tat, "mo_ta": mo_ta,
            "versions": list(versions)}


BUGS = [
    bug("AIP919-91", "2026-12-22T11:37:36.000+0700", "Highest", mo_ta="Bản release 2.4.0 (25), user mới"),
    bug("AIP919-92", "2026-12-22T11:37:36.000+0700", "High", tt="Resolved", tom_tat="[2.4.0 (25)][Home] x"),
    bug("AIP919-93", "2026-12-22T09:00:00.000+0700", "Medium", tt="Closed", versions=["2.4.0"]),
    bug("AIP919-94", "2026-12-22T22:30:00.000+0700", "Low", tt="Request", mo_ta="v2.4.0"),
    bug("AIP919-95", "2026-12-22T10:00:00.000+0700", "Lowest", mo_ta="ver 2.4.0"),
    bug("AIP919-80", "2026-12-21T23:42:00.000+0700", "High", mo_ta="2.4.0"),           # hom qua
    bug("AIP919-96", "2026-12-23T00:05:00.000+0700", "High", mo_ta="2.4.0"),           # hom sau
    bug("AIP919-97", "2026-12-22T10:00:00.000+0700", "High", mo_ta="Bản 2.3.0 (20)"),  # version khac
    bug("AIP919-98", "2026-12-22T10:00:00.000+0700", "High", mo_ta="Bản 12.4.0"),      # khong phai 2.4.0
]


def test_dem_theo_muc_uu_tien_trong_ngay_ca_request_va_trang_thai_khac():
    h = b.dem_bug(BUGS, "2.4.0", NGAY)
    assert h["so"] == [1, 1, 1, 2]            # Highest / High / Medium / Low (+Lowest) ; chi bug ngay 22
    assert h["tong"] == 5


def test_ngay_tinh_theo_gio_viet_nam_khong_theo_gio_may():
    utc = bug("AIP919-1", "2026-12-21T18:30:00.000+0000", mo_ta="2.4.0")      # = 01:30 22/12 gio VN
    assert b.dem_bug([utc], "2.4.0", NGAY)["tong"] == 1
    assert b.dem_bug([utc], "2.4.0", dt.date(2026, 12, 21))["tong"] == 0


def test_chi_hieu_request_cho_so_sanh():
    h = b.dem_bug(BUGS, "2.4.0", NGAY, chi_request=True)
    assert h["tong"] == 3 and h["so"] == [1, 0, 0, 2]     # AIP919-91 / 94 / 95 con Request


def test_bug_khong_ghi_version_tinh_cho_ban_duy_nhat_cua_app():
    khong_ver = bug("AIP894-82", "2026-12-22T14:20:00.000+0700", "High", tt="Resolved", tom_tat="ads nho")
    assert b.dem_bug([khong_ver], "2.1.0", NGAY)["tong"] == 0
    h = b.dem_bug([khong_ver], "2.1.0", NGAY, uv_mot_ban=True)
    assert h["tong"] == 1 and h["so"] == [0, 1, 0, 0] and h["khong_ghi_version"] == 1


def test_version_trong_affects_versions_cung_tinh():
    assert b.dem_bug([bug("A-1", "2026-12-22T10:00:00.000+0700", versions=["2.4.0"])], "2.4.0", NGAY)["tong"] == 1


def test_tai_bug_goi_jira_dung_project_va_chuan_hoa(monkeypatch):
    goi = {}

    def gia(url, token, method, path, body=None):
        goi["path"] = path
        return {"issues": [{"key": "AIP919-92", "fields": {
            "created": "2026-12-22T11:37:36.000+0700", "summary": "s", "description": "2.4.0 (25)",
            "priority": {"name": "Medium"}, "status": {"name": "Request"}, "versions": [{"name": "2.4.0"}]}}]}

    monkeypatch.setattr(b.jira_rest, "_goi", gia)
    ds = b.tai_bug("https://jira.x", "tok", "AIP919", NGAY)
    assert "project+%3D+AIP919" in goi["path"] and "issuetype" in goi["path"].lower()
    assert ds == [{"key": "AIP919-92", "tao": "2026-12-22T11:37:36.000+0700", "uu_tien": "Medium",
                   "trang_thai": "Request", "tom_tat": "s", "mo_ta": "2.4.0 (25)", "versions": ["2.4.0"]}]


def test_ma_project_sai_mau_bi_chan():
    import pytest
    with pytest.raises(b.jira_rest.JiraLoi):
        b.tai_bug("https://jira.x", "tok", "AIP919 OR 1=1", NGAY)
