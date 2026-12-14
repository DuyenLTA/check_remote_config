"""`dat` / `tra_het` bi chan khi chia luot: tien trinh dang chia, hoac co luot chia song cung project RC."""

from __future__ import annotations


import pytest

from rcr import chia_luot_hang, khoa_rc, rc_firebase as f
from rcr.models import RcError


@pytest.fixture
def server(monkeypatch, tmp_path):
    goi = []
    monkeypatch.setattr(khoa_rc, "OUT", tmp_path)
    monkeypatch.setattr(f, "_sua", lambda project, sua, dk: goi.append(project) or 5)
    monkeypatch.setattr(f, "mau_da_nho", lambda project: ({"parameters": {"a": {"conditionalValues": {"testvsl": {}}}}}, "e"))
    yield goi
    khoa_rc.tat()


def _luot_song(tmp_path, project, ten="com.x-L-000000"):
    d = tmp_path / "chia-luot" / ten
    chia_luot_hang.tao(d, {"package": "com.x", "rc_project": project}, [["a"]], [False])
    return d


@pytest.mark.parametrize("ham", ["dat", "tra_het"])
def test_tien_trinh_dang_chia_thi_tu_choi(server, tmp_path, ham):
    khoa_rc.bat("com.x", tmp_path / "chia")
    with pytest.raises(RcError, match="chia lượt"):
        getattr(f, ham)("proj", *([{"a": "1"}] if ham == "dat" else []))
    assert server == []


@pytest.mark.parametrize("ham", ["dat", "tra_het"])
def test_luot_chia_khac_dang_song_cung_project_thi_tu_choi(server, tmp_path, ham):
    d = _luot_song(tmp_path, "proj")
    try:
        with pytest.raises(RcError, match="com.x-L-000000"):
            getattr(f, ham)("proj", *([{"a": "1"}] if ham == "dat" else []))
        assert server == []
    finally:
        chia_luot_hang.nha_leader(d)


def test_luot_chia_project_khac_hoac_da_ket_thuc_thi_van_chay_nhu_cu(server, tmp_path):
    d = _luot_song(tmp_path, "proj-khac")
    f.tra_het("proj")
    f.dat("proj", {"a": "1"})
    assert server == ["proj", "proj"]
    chia_luot_hang.nha_leader(d)
    d2 = _luot_song(tmp_path, "proj", "com.x-L-000001")
    chia_luot_hang.nha_leader(d2)                       # leader xong
    f.tra_het("proj")
    assert server == ["proj"] * 3


def test_khong_co_thu_muc_chia_luot_thi_khong_chan(server):
    f.tra_het("proj")
    f.dat("proj", {"a": "1"})
    assert server == ["proj", "proj"]


def test_luot_song_ma_queue_hong_thi_chan_cho_an_toan(server, tmp_path):
    d = _luot_song(tmp_path, "proj")
    (d / "queue.json").write_text("{ hong", encoding="utf-8")
    try:
        with pytest.raises(RcError):
            f.tra_het("proj")
    finally:
        chia_luot_hang.nha_leader(d)


def test_tien_trinh_leader_chinh_no_van_go_key_rieng_duoc(server, tmp_path, monkeypatch):
    """Duong chia (khoa_rc) dung `_sua` truc tiep nen khong vuong chot chan."""
    d = _luot_song(tmp_path, "proj")
    khoa_rc.bat("com.x", d)
    try:
        khoa_rc.dat_rieng("proj", {"a": "1"})
        khoa_rc.tra_cua_minh("proj")
        assert server == ["proj", "proj"]
    finally:
        chia_luot_hang.nha_leader(d)


def test_luot_debug_khong_qua_firebase_khong_chan_project_release(server, tmp_path):
    d = _luot_song(tmp_path, "")                       # rc_project rong = ban debug
    try:
        f.tra_het("proj")
        f.dat("proj", {"a": "1"})
        assert server == ["proj", "proj"]
    finally:
        chia_luot_hang.nha_leader(d)


def test_meta_cu_khong_co_rc_project_thi_chan_cho_an_toan(server, tmp_path):
    d = tmp_path / "chia-luot" / "com.x-L-000002"
    chia_luot_hang.tao(d, {"package": "com.x"}, [["a"]], [False])
    try:
        with pytest.raises(RcError, match="com.x-L-000002"):
            f.tra_het("proj")
    finally:
        chia_luot_hang.nha_leader(d)


def test_doc_queue_loi_thoang_qua_thu_lai_khong_chan_nham(server, tmp_path, monkeypatch):
    from pathlib import Path
    from rcr import rc_chan_khi_chia_luot as chan
    monkeypatch.setattr(chan, "NGHI_DOC_S", 0)
    d = _luot_song(tmp_path, "proj-khac")
    that = Path.read_text
    lan = []

    def doc(self, *a, **kw):
        if self.name == "queue.json" and len(lan) < 2:
            lan.append(1)
            raise PermissionError("dang os.replace")
        return that(self, *a, **kw)
    monkeypatch.setattr(Path, "read_text", doc)
    try:
        f.tra_het("proj")                              # doc loi 2 lan roi duoc: project khac -> khong chan
        assert server == ["proj"] and len(lan) == 2
    finally:
        chia_luot_hang.nha_leader(d)
