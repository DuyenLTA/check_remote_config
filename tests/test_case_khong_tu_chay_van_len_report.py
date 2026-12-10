from rcr import case_khong_tu_chay_van_len_report as m


def _row(n, chay=True, tab="TC SDK 3.7.2"):
    r = {"n": n, "key": f"3.7.2#{n}", "tab": tab, "label": f"#{n} x", "precondition": "1. Clear data.",
         "feature": "F", "user_state": "", "runnable": chay}
    if not chay:
        r |= {"needs_human": "khong boc duoc cap key=value", "expects": ["Dòng A.", "Dòng B."]}
    return r


ROWS = [_row("SDK361-R01-01"), _row("SDK361-R01-02"), _row("SDKNG-R01-01", False), _row("SDKNG-S06-01", False)]


def test_chay_ca_tab_thi_case_khong_tu_chay_len_report_cho_do_tay():
    ra = m.bo_sung(ROWS, "3.7.2#SDK361-R01-01,3.7.2#SDK361-R01-02", set())
    assert [r["key"] for r in ra] == ["3.7.2#SDKNG-R01-01", "3.7.2#SDKNG-S06-01"]
    assert all(r["verdict"] == "NEEDS_HUMAN" for r in ra)
    assert [l["e"] for l in ra[0]["lines"]] == ["Dòng A.", "Dòng B."]
    assert "đo tay" in ra[0]["actual"]


def test_case_le_khong_them_case_khac():
    assert m.bo_sung(ROWS, "3.7.2#SDK361-R01-01", set()) == []


def test_case_da_co_ket_qua_cham_tay_thi_khong_de():
    ra = m.bo_sung(ROWS, "SDK361-R01-01,SDK361-R01-02", {"3.7.2#SDKNG-R01-01"})
    assert [r["key"] for r in ra] == ["3.7.2#SDKNG-S06-01"]


def test_chi_tab_duoc_chay_ca():
    rows = ROWS + [_row("SDK354-A", tab="TC SDK 3.5.4"), _row("SDK354-B", False, tab="TC SDK 3.5.4")]
    ra = m.bo_sung(rows, "3.7.2#SDK361-R01-01,3.7.2#SDK361-R01-02", set())
    assert "3.7.2#SDK354-B" not in [r["key"] for r in ra]
