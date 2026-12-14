"""Trang thai de xuat: ghi nguyen tu, chan dang lai theo trang thai."""

from rcr import kinh_nghiem_trang_thai as tt

NGAY = 86400


def _data(**de):
    return {"de_xuat": {"A": {"dau_van_tay": "x", **de}}}


def test_ghi_doc_nguyen_tu(tmp_path):
    tt.luu(tmp_path, {"lan_cuoi": "2026-12-21", "tom_tat": {}, "de_xuat": {"A": {"trang_thai": "cho"}}})
    assert tt.doc(tmp_path)["de_xuat"]["A"]["trang_thai"] == "cho"
    assert not list((tmp_path / "kinh-nghiem").glob("*.tmp"))
    assert tt.cap_nhat(tmp_path, "A", trang_thai="bo")["trang_thai"] == "bo"
    assert tt.cap_nhat(tmp_path, "Z", trang_thai="bo") is None


def test_file_hong_thi_trang_thai_rong(tmp_path):
    (tmp_path / "kinh-nghiem").mkdir()
    tt.duong_dan(tmp_path).write_text("{hong", encoding="utf-8")
    assert tt.doc(tmp_path)["de_xuat"] == {} and tt.doc(tmp_path)["lan_cuoi"] == ""


def test_bo_chan_4_tuan():
    d = _data(trang_thai="bo", luc_bam=1)
    assert tt.bi_chan(d, "x", 27 * NGAY) and not tt.bi_chan(d, "x", 29 * NGAY)
    assert not tt.bi_chan(d, "khac", NGAY)


def test_duyet_chan_2_tuan():
    d = _data(trang_thai="duyet", luc_bam=1)
    assert tt.bi_chan(d, "x", 13 * NGAY) and not tt.bi_chan(d, "x", 15 * NGAY)


def test_dang_cho_chan_mai_va_da_lam_khong_chan():
    assert tt.bi_chan(_data(trang_thai="cho", luc=1), "x", 400 * NGAY)
    d = _data(trang_thai="da_lam", luc_bam=5.0)
    assert not tt.bi_chan(d, "x", NGAY) and tt.lan_da_lam_gan_nhat(d, "x") == 5.0
    assert tt.lan_da_lam_gan_nhat(_data(trang_thai="bo"), "x") is None
