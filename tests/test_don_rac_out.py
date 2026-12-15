"""Don rac out/: giu ket qua luot + trang thai bot, xoa rac trung gian / qua han."""
import json
import os
import time

from rcr import don_rac_out as d

MB = 1024 * 1024


def _file(p, n=10, tuoi_ngay=0):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * n)
    if tuoi_ngay:
        t = time.time() - tuoi_ngay * 86400
        os.utime(p, (t, t))
    return p


def test_don_thu_muc_luot_giu_ket_qua_xoa_rac_nang(tmp_path):
    luot = tmp_path / "luot"
    giu = [_file(luot / "run-a.luot.json", 3 * MB), _file(luot / "run-a.html", 3 * MB),
           _file(luot / "nho.png", 500), _file(luot / "ghi-chu.txt", 100)]
    rac = [_file(luot / "log-nhom-f.txt", 2 * MB), _file(luot / "tmp.png", 2 * MB),
           _file(luot / "base.apk", 100), _file(luot / "sub" / "video.mp4", 2 * MB)]
    _file(luot / "fv" / "pyvenv.cfg")
    _file(luot / "fv" / "Lib" / "x.py")

    assert d.don_thu_muc_luot(luot) > 0
    assert all(f.exists() for f in giu)
    assert not any(f.exists() for f in rac)
    assert not (luot / "fv").exists()


def test_don_thu_muc_luot_khong_co_thu_muc():
    assert d.don_thu_muc_luot("khong-ton-tai") == 0


def test_xoa_ban_gop_cu_chi_xoa_ban_gop(tmp_path):
    goc = tmp_path / "run-a-1205.luot.json"
    goc.write_text(json.dumps({"records": [], "report": str(tmp_path / "run-a-1205.html")}))
    _file(tmp_path / "run-a-1205.html")
    gop1_html = _file(tmp_path / "run-a-gop1.html")
    gop1 = tmp_path / "run-a-gop1.luot.json"
    gop1.write_text(json.dumps({"records": [], "gop_tu": [str(goc)], "report": str(gop1_html)}))
    moi = tmp_path / "run-a-gop2.luot.json"
    moi.write_text("{}")

    d.xoa_ban_gop_cu([str(goc), str(gop1)], moi, str(tmp_path / "run-a-gop2.html"))

    assert goc.exists() and (tmp_path / "run-a-1205.html").exists()   # luot goc de don_qua_han lo
    assert not gop1.exists() and not gop1_html.exists()


def test_xoa_ban_gop_cu_khong_xoa_file_vua_ghi(tmp_path):
    f = tmp_path / "run-a-gop.luot.json"
    f.write_text(json.dumps({"records": [], "gop_tu": ["x"], "report": str(tmp_path / "r.html")}))
    _file(tmp_path / "r.html")
    d.xoa_ban_gop_cu([str(f)], f, str(tmp_path / "r.html"))
    assert f.exists() and (tmp_path / "r.html").exists()


def test_don_qua_han_giu_trang_thai_va_file_moi(tmp_path):
    out = tmp_path / "out"
    trang_thai = [_file(out / "bot-hang-doi.json", tuoi_ngay=30), _file(out / ".may-ABC.lock", tuoi_ngay=30),
                  _file(out / "app-tester-app-id.json", tuoi_ngay=30), _file(out / "artifact-com.x.json", tuoi_ngay=30),
                  _file(out / "kinh-nghiem" / "a.json", tuoi_ngay=30), _file(out / "gen-ngam-com.x-so.json", tuoi_ngay=30)]
    moi = [_file(out / "run-moi.luot.json", tuoi_ngay=2), _file(out / "scratch-261215" / "luot-moi" / "a.txt", tuoi_ngay=1)]
    cu = [_file(out / "run-cu.luot.json", tuoi_ngay=10), _file(out / "manual" / "a.png", tuoi_ngay=40),
          _file(out / "scratch-261201" / "luot-cu" / "log.txt", tuoi_ngay=14)]
    # thu muc cu nhung con file moi ben trong -> dang dung, giu
    _file(out / "manual-dang-dung" / "cu.png", tuoi_ngay=40)
    con_moi = _file(out / "manual-dang-dung" / "moi.png", tuoi_ngay=1)

    so, _ = d.don_qua_han(out)

    assert so == 3
    assert all(f.exists() for f in trang_thai + moi + [con_moi])
    assert not any(f.exists() for f in cu)
    assert not (out / "scratch-261201").exists()   # scratch rong thi xoa luon


def test_cat_log_bot_qua_lon(tmp_path, monkeypatch):
    monkeypatch.setattr(d, "LOG_BOT_TOI_DA", 100)
    monkeypatch.setattr(d, "LOG_BOT_GIU_DUOI", 30)
    f = _file(tmp_path / "bot-run.log", 200)
    d.don_qua_han(tmp_path)
    assert f.stat().st_size == 30
