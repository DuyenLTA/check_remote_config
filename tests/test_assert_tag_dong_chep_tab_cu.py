"""Tab TC 3.7.2 chep case SDK361-RG01-01 tu tab 3.6.1: dong version cham theo SDK cua tab (user chot 19/11/2026)."""

from __future__ import annotations

import pytest

from rcr import assert_tag as t

LOG = {"tag_log": {t.TAG_SDK: ["Using version 3.7.2-alpha01"], "VSL_ADS": ["Version Lib Ads: 2.0.1-alpha01"]}}


@pytest.fixture
def tab_372():
    tok = t.BAN_TAB.set(t.ban_chep("3.7.2#SDK361-RG01-01"))
    yield
    t.BAN_TAB.reset(tok)


def test_ban_chep_chi_khi_ma_case_khac_tab():
    assert t.ban_chep("3.7.2#SDK361-RG01-01") == "3.7.2"
    assert t.ban_chep("3.6.1#SDK361-RG01-01") == ""
    assert t.ban_chep("3.7.2#SDKNG-KT-01") == ""
    assert t.ban_chep("rating#R01") == ""


def test_tab_372_dong_version_cu_la_pass(tab_372):
    sdk = t.cham("SDK = visionlab:tutorial 3.6.1", LOG)
    lib = t.cham("Version Lib Ads = 1.2.10", LOG)
    assert sdk["verdict"] == "PASS" and "tab 3.7.2" in sdk["reason"]
    assert lib["verdict"] == "PASS" and lib["actual"] == "2.0.1-alpha01"


def test_tab_372_build_sai_sdk_van_fail(tab_372):
    log = {"tag_log": {t.TAG_SDK: ["Using version 3.6.1"]}}
    assert t.cham("SDK = visionlab:tutorial 3.6.1", log)["verdict"] == "FAIL"


def test_case_dung_tab_van_cham_theo_so_trong_tc():
    assert t.BAN_TAB.get() == ""
    assert t.cham("SDK = visionlab:tutorial 3.6.1", LOG)["verdict"] == "FAIL"
    assert t.cham("Version Lib Ads = 1.2.10", LOG)["verdict"] == "FAIL"
