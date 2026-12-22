"""Dong FA-SVC "Logging event" bi logcat lam rot nhung event co trong batch upload -> khong FAIL gia.

Log that: AIP919 2.4.0 (ads-core 2.0.1), Pixel, 21/12/2026 17:45:50. App log ca paid_ad_impression_value lan
paid_ad_impression; logcat mat dong cua _value, batch upload dump (17:45:50.834) co du ca hai.
"""

from __future__ import annotations

from pathlib import Path

from rcr import sdk_nextgen_cham_ev_3a as A
from rcr import fa_log_batch_upload as B
from rcr.sdk_nextgen_events import doc_events, loc

LOG = (Path(__file__).parent / "fixtures" / "sdk-nextgen-aip919-mat-dong-value.txt").read_text("utf-8")
DONG_PAID = "name=paid_ad_impression,"


def _bo_dong(text: str, mau: str) -> str:
    return "\n".join(d for d in text.splitlines() if mau not in d)


def test_log_that_mat_dong_value_nhung_batch_co_thi_khop():
    assert not loc(doc_events(_bo_dong(LOG, "name: paid_ad_impression_value")), "paid_ad_impression_value")  # batch cung khong co
    ev = doc_events(LOG)
    v = loc(ev, "paid_ad_impression_value")
    assert len(v) == 1 and v[0].get("tu_batch") and v[0]["params"]["adunitid"].endswith("/3154598094")
    r = A.ev09(ev)
    assert r["ket"] == "KHOP"
    assert "bị mất" in r["ghi_chu"] and "batch upload" in r["ghi_chu"]


def test_mat_dong_paid_ad_impression_nhung_batch_co_thi_khop():
    ev = doc_events(_bo_dong(LOG, DONG_PAID))
    assert [e.get("tu_batch") for e in loc(ev, "paid_ad_impression")] == [True]
    assert A.ev09(ev)["ket"] == "KHOP"


def test_khong_co_ca_trong_batch_van_fail():
    # batch khong co paid_ad_impression_value (doi ten) va logcat cung mat -> that su thieu
    log = LOG.replace("name: paid_ad_impression_value", "name: khac")
    r = A.ev09(doc_events(log))
    assert r["ket"] == "SAI" and "không có paid_ad_impression_value" in r["bang_chung"][0]


def test_batch_trung_event_da_co_dong_log_khong_nhan_doi():
    ev = doc_events(LOG)
    assert len(loc(ev, "paid_ad_impression")) == 1 and not loc(ev, "paid_ad_impression")[0].get("tu_batch")


def test_doc_batch_lay_ten_timestamp_va_param_co_kieu():
    paid = [b for b in B.doc_batch(LOG) if b["name"] == "paid_ad_impression"][0]
    assert paid["ms"] == 1797849950635
    assert paid["params"]["valuemicros"] == "0.0" and paid["params"]["precision"] == "0"
    assert paid["params"]["ad_format"] == "BANNER"


def test_batch_chua_event_truoc_luc_bat_log_khong_bi_tinh_them():
    # dong dau cua log la 17:45:50.xxx; event batch cu hon cua lan upload tre khong thuoc lan chay nay
    nam = LOG.replace("timestamp_millis: 1797849950634", "timestamp_millis: 1797849800634")
    assert not loc(doc_events(nam), "paid_ad_impression_value")
