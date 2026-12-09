"""Khuon IAA `ai_photo` lai duoc AIP872 Pictoryn (com.aiphotogenearator.aivideogenerator.photogallery): Home "Hi dear,"
the chu xuong dong "Image to Image\\nGenerate", man unlock style "Free Generate (1 left)" + "Generate" (xem ads);
ten package chua "gallery" khong bi coi la trinh chon anh (buoc `ve_man` BACK mai o Splash cua app)."""

import re

from rcr import iaa_khuon, rating_cong_thuc
from rcr.ui_dump import parse_dump

PKG = "com.aiphotogenearator.aivideogenerator.photogallery"

HOME_AIP872 = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation="0">
<node index="0" text="" resource-id="" class="android.widget.FrameLayout" package="p" content-desc="" clickable="false" enabled="true" bounds="[0,0][1080,2400]">
<node index="0" text="Hi dear," resource-id="" class="android.widget.TextView" package="p" content-desc="" clickable="false" enabled="true" bounds="[44,286][1080,357]" />
<node index="1" text="Your creativity starts here!" resource-id="" class="android.widget.TextView" package="p" content-desc="" clickable="false" enabled="true" bounds="[44,357][1080,444]" />
<node index="2" text="Image to Image&#10;Generate" resource-id="" class="android.widget.TextView" package="p" content-desc="" clickable="false" enabled="true" bounds="[77,631][425,755]" />
<node index="3" text="Text to Image" resource-id="" class="android.widget.TextView" package="p" content-desc="" clickable="false" enabled="true" bounds="[666,541][968,601]" />
<node index="4" text="Trending Now" resource-id="" class="android.widget.TextView" package="p" content-desc="" clickable="false" enabled="true" bounds="[44,1189][371,1251]" />
<node index="5" text="" resource-id="" class="android.view.View" package="p" content-desc="More" clickable="false" enabled="true" bounds="[937,1154][1069,1286]" />
<node index="6" text="" resource-id="" class="android.view.View" package="p" content-desc="Animate the uploaded baby photo into a funny dance video synced to music." clickable="false" enabled="true" bounds="[44,1307][540,1900]" />
<node index="7" text="Trending Dance" resource-id="" class="android.widget.TextView" package="p" content-desc="" clickable="false" enabled="true" bounds="[44,1950][420,2010]" />
<node index="8" text="" resource-id="" class="android.view.View" package="p" content-desc="More" clickable="false" enabled="true" bounds="[937,1915][1069,2045]" />
<node index="9" text="" resource-id="" class="android.view.View" package="p" content-desc="Vertical 9:16. Disco" clickable="false" enabled="true" bounds="[44,2060][400,2300]" />
</node></hierarchy>"""


def _doan(ten: str) -> list[dict]:
    return next(d["buoc"] for d in iaa_khuon.cac_khuon()["ai_photo"]["doan"] if d["ten"].startswith(ten))


def test_app_ghim_khuon_ai_photo_va_home_khop_nhan_dien():
    assert iaa_khuon.doan_khai_san(PKG)[0] == "khuôn ai_photo"
    assert iaa_khuon.khuon_khop(parse_dump(HOME_AIP872))[0] == "khuôn ai_photo"


def test_bam_the_image_to_image_chu_xuong_dong():
    nodes = parse_dump(HOME_AIP872)
    tap = next(b["tap"] for b in _doan("Image to Image") if "tap" in b)
    assert rating_cong_thuc.tim(nodes, tap).text == "Image to Image\nGenerate"


def test_style_bam_the_baby_dance_duoi_trending_now_khong_bam_more():
    nodes = parse_dump(HOME_AIP872)
    mau = next(b["tap_duoi"] for b in _doan("Style ở Home") if "tap_duoi" in b)
    assert rating_cong_thuc.tim_duoi(nodes, mau).content_desc.startswith("Animate the uploaded baby")


def test_style_lan_2_bam_the_thu_2_khong_bam_nut_more_canh_tieu_de_hang():
    nodes = parse_dump(HOME_AIP872)
    b = next(b for b in _doan("Style lần 2") if "tap_duoi" in b)
    assert rating_cong_thuc.tim_duoi(nodes, b["tap_duoi"], int(b.get("thu", 1))).content_desc == "Vertical 9:16. Disco"


def test_man_unlock_style_bam_generate_xem_ads_khong_bam_free_generate():
    mau = next(b["xem_ads_chu"] for b in _doan("Style ở Home") if "xem_ads_chu" in b)
    assert re.search(mau, "Generate")
    assert not re.search(mau, "Free Generate (1 left)")


def test_app_ten_co_gallery_khong_phai_trinh_chon_anh():
    assert not rating_cong_thuc.la_trinh_chon(PKG, PKG)
    assert rating_cong_thuc.la_trinh_chon("com.google.android.providers.media.module", PKG)
    assert not rating_cong_thuc.la_trinh_chon("", PKG)
