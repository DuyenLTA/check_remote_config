"""Gen ngam tren may < Android 13 (khong co hop thoai xin quyen thong bao): bo S01 + dong R01-01 'xin quyen',
nhom chung chay tiep thay vi dung (user chot 30/11/2026: "may nao chay cung duoc")."""

from __future__ import annotations

import asyncio

import pytest

from rcr import gen_ngam_nhom_sau as sau
from rcr.gen_ngam_cham import So
from rcr.gen_ngam_nhom_dau import LaiHut
from rcr.gen_ngam_nhom_dau import Ctx


def _ctx(khong_hop_quyen: bool) -> Ctx:
    c = Ctx(client=None, serial="S", package="p", ct={}, so=So(), out=None, log=lambda _m: None)
    c.nho["khong_hop_quyen"] = khong_hop_quyen
    return c


def test_may_duoi_android_13_bo_s01_khong_dung_nhom():
    c = _ctx(True)
    assert asyncio.run(sau.s01_trong_nhom(c, {"hoi_quyen": False})) is False
    assert "GEN-S01-01" not in c.so.dong          # de cham tay BLOCKED, khong ghi FAIL gia


def test_may_android_13_khong_thay_hop_thoai_van_dung_nhom():
    with pytest.raises(LaiHut):
        asyncio.run(sau.s01_trong_nhom(_ctx(False), {"hoi_quyen": False}))
