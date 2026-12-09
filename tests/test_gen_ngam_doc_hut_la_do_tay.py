"""Tool doc man hinh ra gia tri vo nghia (khong thay nut History, so sanh badge khong doc duoc) -> dong cham
NEEDS_HUMAN, khong FAIL."""
from rcr.gen_ngam_may import Man, badge
from rcr.gen_ngam_nhom_dau import bang, va


def test_khong_thay_nut_history_thi_badge_khong_doc_duoc():
    m = Man(t=0.0, pkg="p", act="A", nodes=[])
    assert badge(m, {"lich_su": "^History$"}) is None


def test_bang_none_la_do_tay_con_lech_that_van_fail():
    assert bang(None, 1) is None
    assert bang(3, 2) is False
    assert bang(0, 0) is True
    assert va(True, bang(None, 0)) is None
    assert va(False, bang(None, 0)) is False      # khong ve Home: FAIL that du badge khong doc duoc


def test_toast_khong_bat_duoc_la_do_tay():
    assert va(True if [] else None, True) is None
    assert va(True if ["2 items deleted"] else None, False) is False
