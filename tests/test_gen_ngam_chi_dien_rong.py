"""Gen ngam khi sheet chi con case dien rong (R01 - R05): case round 1 (R06, R07, R08, S01) da pass nen bi go.

Diem phai gac:
  - nhom ma case dai dien khong con trong sheet (r06, r07, s01) thi bi bo, khong gay loi "khong co case"
  - nhom `chung` bo S01 / R08 khi sheet khong co, va cap san quyen thong bao (S01 la buoc cap quyen sau khi tu choi)
  - sheet con du case (hoac khong biet co_case) thi chay het nhu cu
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from rcr import cli_gen_ngam, gen_ngam_nhom_chung_2 as tiep, gen_ngam_nhom_dau as dau, gen_ngam_nhom_sau as sau

DIEN_RONG = {"GEN-R01-01", "GEN-R02-01", "GEN-R03-01", "GEN-R04-01", "GEN-R05-01"}


def test_nhom_mac_dinh_bo_r06_khi_sheet_khong_con_R06():
    chay, bo = cli_gen_ngam.tach_nhom_theo_sheet(cli_gen_ngam.MAC_DINH.split(","), DIEN_RONG)
    assert chay == ["r01", "chung"] and bo == ["r06"]


def test_sheet_con_du_case_thi_chay_het_nhom():
    day_du = DIEN_RONG | {"GEN-R06-01", "GEN-R07-01", "GEN-S01-01", "GEN-R08-01"}
    chay, bo = cli_gen_ngam.tach_nhom_theo_sheet(["r01", "chung", "r06", "r07", "s01"], day_du)
    assert chay == ["r01", "chung", "r06", "r07", "s01"] and bo == []


@pytest.fixture
def buoc(monkeypatch):
    """Ghi lai cac buoc nhom_chung goi, khong dung may that."""
    ghi: list = []

    async def vao_nhom(c, cho_phep=True):
        ghi.append(("vao_nhom", cho_phep))
        return {}

    def gia(ten):
        async def f(*a, **k):
            ghi.append((ten,))
        return f

    monkeypatch.setattr(dau, "vao_nhom", vao_nhom)
    monkeypatch.setattr(dau, "xem_het_moi", gia("xem_het_moi"))
    monkeypatch.setattr(dau, "dem_het_luot_anh", gia("dem_het_luot_anh"))
    monkeypatch.setattr(sau, "s01_trong_nhom", gia("s01"))
    for ten in ("r02_r03", "r04", "r05", "r08"):
        monkeypatch.setattr(tiep, ten, gia(ten))
    return ghi


def test_nhom_chung_bo_s01_va_r08_khi_sheet_chi_con_dien_rong(buoc):
    asyncio.run(dau.nhom_chung(SimpleNamespace(nho={"co_case": DIEN_RONG})))
    ten = [b[0] for b in buoc]
    assert "s01" not in ten and "r08" not in ten
    assert ten == ["vao_nhom", "xem_het_moi", "r02_r03", "r04", "r05", "dem_het_luot_anh"]
    assert buoc[0] == ("vao_nhom", True)           # cap san quyen thong bao: R03 / R05 can push


def test_nhom_chung_chay_het_khi_sheet_con_s01_va_r08(buoc):
    asyncio.run(dau.nhom_chung(SimpleNamespace(nho={"co_case": DIEN_RONG | {"GEN-S01-01", "GEN-R08-01"}})))
    ten = [b[0] for b in buoc]
    assert ten == ["vao_nhom", "s01", "xem_het_moi", "r02_r03", "r04", "r05", "r08", "dem_het_luot_anh"]
    assert buoc[0] == ("vao_nhom", False)          # tu choi quyen truoc, S01 se xin lai


def test_nhom_chung_khong_biet_co_case_thi_chay_het_nhu_cu(buoc):
    asyncio.run(dau.nhom_chung(SimpleNamespace(nho={})))
    ten = [b[0] for b in buoc]
    assert "s01" in ten and "r08" in ten
