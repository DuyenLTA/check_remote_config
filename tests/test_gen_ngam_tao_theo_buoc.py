"""rcr-gen-ngam voi app khong co tab tao anh / video (AIP872 08/12/2026): mo man tao bang `tao_buoc` khai trong
cong thuc, o History chi la khung anh (khong ten / nhan), popup "Add <ten app> Widget" o Home."""

from __future__ import annotations

import asyncio
import re

from rcr import gen_ngam_may as may
from rcr import gen_ngam_tao_buoc as tb
from rcr.ui_dump import Bounds, DeviceNode

P = "com.aiphotogenearator.aivideogenerator.photogallery"
CT = may.cong_thuc(P)


def _n(text="", desc="", b=(0, 0, 10, 10), click=False, i=0):
    return DeviceNode(str(i), "", "android.view.View", text, desc, Bounds(*b), click, True, True, P, None, 0)


def test_cong_thuc_app_co_buoc_tao_anh_video_va_t2i():
    assert tb.co_buoc(CT, "anh") and tb.co_buoc(CT, "video")
    assert CT["tao_buoc"]["anh"]["buoc"][-1] == {"tap": "^Generate$"}       # buoc cuoi = nut tao
    assert CT["t2i"]["style_co_ten"] is False
    assert not tb.co_buoc(may.cong_thuc("com.aiphotogenerator.aivideomaker.photoslideshow"), "anh")


def test_widget_co_ten_app_van_khop():
    assert re.search(CT["widget"], "Add Pictoryn Widget") and re.search(CT["widget"], "Add Widget")
    assert not re.search(CT["widget"], "Add Widget Now")


def test_het_luot_khuon_chung_khop_chu_free():
    for s in ("Daily Free limit Reached", "Daily Limit Reached", "Today's Free limit Reached"):
        assert re.search(CT["het_luot"], s)


def test_o_history_chi_la_khung_anh():
    man = may.Man(0, P, "HistoryScreen", [
        _n("History", b=(154, 181, 1003, 256)), _n(b=(41, 296, 173, 400), click=True), _n("All", b=(83, 338, 131, 385)),
        _n("Today", b=(44, 444, 184, 506)), _n("2 items", b=(912, 452, 1036, 499)),
        _n(b=(44, 528, 366, 850), click=True, i=1), _n("00:05", b=(108, 787, 192, 827)), _n("New", b=(78, 551, 145, 591)),
        _n(b=(380, 528, 701, 849), click=True, i=2), _n("Generating…", b=(420, 711, 600, 751))])
    o = may.o_lich_su(man, CT)
    assert [(x["video"], x["moi"], x["dang_tao"]) for x in o] == [(True, True, False), (False, False, True)]
    assert o[0]["ten"] == "" and o[0]["xy"] == (205, 689)


def test_bat_dau_moc_confirm_truoc_buoc_cuoi(monkeypatch):
    from rcr import iaa_lai
    gio = iter([10.0, 99.0])
    lam: list = []

    async def buoc(client, serial, package, b, log):
        lam.append(b)
        return True

    async def gio_may(client, serial):
        return next(gio)

    async def vao_tab(*a):
        lam.append("home")

    monkeypatch.setattr(iaa_lai, "buoc", buoc)
    monkeypatch.setattr(may, "gio", gio_may)
    kq = asyncio.run(tb.bat_dau(None, "S", P, CT, "video", vao_tab))
    assert kq == {"t_confirm": 10.0, "style": "Image to Video"}
    assert lam[0] == "home" and lam[-1] == {"tap": "^Generate$"} and len(lam) == len(CT["tao_buoc"]["video"]["buoc"]) + 1


def test_bat_dau_buoc_hut_bao_loi(monkeypatch):
    from rcr import iaa_lai

    async def buoc(client, serial, package, b, log):
        log.append(f"hết giờ ở bước {b}")
        return "chon_anh" not in b

    async def vao_tab(*a):
        return None

    monkeypatch.setattr(iaa_lai, "buoc", buoc)
    kq = asyncio.run(tb.bat_dau(None, "S", P, CT, "anh", vao_tab))
    assert kq["loi"].startswith("không mở được màn Image to Image") and "chon_anh" in kq["loi"]


def test_tao_theo_buoc_moc_vao_man_cho_la_luc_bam_tao(monkeypatch):
    """Chon anh xong con go prompt: focus photopicker -> app nam TRUOC t_confirm -> vao man cho = luc bam Generate."""
    from rcr import gen_ngam_tao as tao

    async def log(client, serial, tu):
        return []

    monkeypatch.setattr(may, "log", log)
    monkeypatch.setattr(may, "MAN_THEO_CHU", {"ProcessingScreen": "x"})
    kq = {"kieu": "buoc", "t_confirm": 50.0, "t_roi": 70.0, "roi_toi": "Main"}
    assert asyncio.run(tao.gio_vao_ra_man_cho(None, "S", P, CT, kq))["log_vao"] == 50.0
    assert asyncio.run(tao.gio_vao_ra_man_cho(None, "S", P, CT, {**kq, "kieu": "style"}))["log_vao"] == 0.0
