"""Cuoi luot gen ngam xoa file app da luu vao Thu vien (result_*.jpg/mp4 trong Download), khong de day may test."""
import asyncio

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
            "--where", "\"_display_name='result_1.jpg'\"") in c.lenh
    assert ("rm", "-f", "'/sdcard/Download/result_2.mp4'") in c.lenh
    assert may.DA_LUU == []


def test_bo_qua_file_khong_co_duong_va_loi_adb_khong_vo_luot():
    may.DA_LUU[:] = [{"ten": "x.jpg", "bang": "images"},
                     {"ten": "y.jpg", "bang": "images", "duong": "/sdcard/Download/y.jpg"}]
    ghi = []
    assert asyncio.run(may.xoa_da_luu(_Client(loi=True), "S", ghi.append)) == 0
    assert any("không xoá được y.jpg" in g for g in ghi)
    assert may.DA_LUU == []
