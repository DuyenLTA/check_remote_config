"""Cuoi luot gen ngam xoa file app da luu vao Thu vien (result_*.jpg/mp4 trong Download), khong de day may test."""
import asyncio
import shlex

from rcr import gen_ngam_may as may


class _Client:
    def __init__(self, loi=False):
        self.lenh, self.loi = [], loi

    async def shell(self, serial, *args):
        self.lenh.append(args)
        if self.loi:
            raise RuntimeError("adb mat ket noi")
        return "", "", 0


def test_xoa_ca_mediastore_va_file_roi_xoa_danh_sach():
    may.DA_LUU[:] = [{"ten": "result_1.jpg", "bang": "images", "duong": "/sdcard/Download/result_1.jpg"},
                     {"ten": "result_2.mp4", "bang": "video", "duong": "/sdcard/Download/result_2.mp4"}]
    c = _Client()
    assert asyncio.run(may.xoa_da_luu(c, "S")) == 2
    assert ("content", "delete", "--uri", "content://media/external/images/media",
            "--where", shlex.quote("_display_name='result_1.jpg'")) in c.lenh
    assert ("rm", "-f", "/sdcard/Download/result_2.mp4") in c.lenh
    assert may.DA_LUU == []


def test_bo_qua_file_khong_co_duong_va_loi_adb_khong_vo_luot():
    may.DA_LUU[:] = [{"ten": "x.jpg", "bang": "images"},
                     {"ten": "y.jpg", "bang": "images", "duong": "/sdcard/Download/y.jpg"}]
    ghi = []
    assert asyncio.run(may.xoa_da_luu(_Client(loi=True), "S", ghi.append)) == 0
    assert any("không xoá được y.jpg" in g for g in ghi)
    assert may.DA_LUU == []


def test_ten_file_co_nhay_don_khong_pha_vo_quote_tren_may():
    ten = "a'; rm -rf /sdcard; echo '.jpg"
    may.DA_LUU[:] = [{"ten": ten, "bang": "images", "duong": f"/sdcard/Download/{ten}"}]
    c = _Client()
    assert asyncio.run(may.xoa_da_luu(c, "S")) == 1
    where = next(a for a in c.lenh if a[0] == "content")[-1]
    rm = next(a for a in c.lenh if a[0] == "rm")[-1]
    # Shell tren may boc lai dung mot chuoi: gia tri that sau khi shlex.split == menh de SQL da escape ' -> ''.
    assert shlex.split(where) == ["_display_name='a''; rm -rf /sdcard; echo ''.jpg'"]
    assert shlex.split(rm) == [f"/sdcard/Download/{ten}"]


def test_doc_hang_mediastore_khong_cat_ten_file_chua_dau_phay():
    d = ("Row: 3 _display_name=cat, dog (1).jpg, mime_type=image/jpeg, relative_path=Pictures/App/, "
         "date_added=1700000000")
    assert may.doc_hang_mediastore(d) == {"_display_name": "cat, dog (1).jpg", "mime_type": "image/jpeg",
                                          "relative_path": "Pictures/App/", "date_added": "1700000000"}


def test_tep_moi_dung_duong_dan_va_quote_dieu_kien_where():
    class C:
        def __init__(self):
            self.lenh = []

        async def shell(self, serial, *args, **k):
            self.lenh.append(args)
            if args[0] == "content" and "images" in args[3]:
                return ("Row: 0 _display_name=x, y.jpg, mime_type=image/jpeg, relative_path=Pictures/App/, "
                        "date_added=5"), "", 0
            return "", "", 0

    c = C()
    ra = asyncio.run(may.tep_moi(c, "S", "Pictures/App", 5))
    assert ra[0]["ten"] == "x, y.jpg" and ra[0]["duong"] == "/sdcard/Pictures/App/x, y.jpg"
    assert any(a[3] == "'/sdcard/Pictures/App/x, y.jpg'" for a in c.lenh if a[0] == "head")
    assert [a[-1] for a in c.lenh if a[0] == "content"][0] == "'date_added>=5'"
