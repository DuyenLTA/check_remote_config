"""/publish-report tren Discord (02/12/2026): tach link tin, dong cho, danh thuc phien tmux, hang cho khong mat muc."""

import asyncio
import subprocess
import time
from types import SimpleNamespace

from rcr import bot_cho_publish as cp
from rcr import bot_lenh_publish as lp


def test_tach_link_tin_discord():
    assert lp.tach_link_tin("https://discord.com/channels/1/22/333") == (22, 333)
    assert lp.tach_link_tin("https://discordapp.com/channels/@me/5/6") == (5, 6)
    assert lp.tach_link_tin("abc") is None


def test_file_html_va_dong_cho_them_mot_lan():
    tin = SimpleNamespace(attachments=[SimpleNamespace(filename="r.HTML"), SimpleNamespace(filename="a.png")])
    assert [a.filename for a in lp.file_html(tin)] == ["r.HTML"]
    c = lp.them_dong_cho("Kết quả")
    assert c.endswith(cp.CHO) and lp.them_dong_cho(c) == c
    assert len(lp.them_dong_cho("x" * 2000)) == 2000


def _chay(ma_has=0, ma_restart=0):
    goi = []

    def chay(cmd, **k):
        goi.append(cmd)
        if cmd[:2] == ["tmux", "has-session"]:
            return subprocess.CompletedProcess(cmd, ma_has)
        if cmd[:2] == ["systemctl", "--user"]:
            return subprocess.CompletedProcess(cmd, ma_restart)
        return subprocess.CompletedProcess(cmd, 0)
    return chay, goi


def test_danh_thuc_phien_go_clear_roi_lenh(monkeypatch):
    monkeypatch.setattr(lp.shutil, "which", lambda x: "/usr/bin/tmux")
    chay, goi = _chay()
    assert lp.danh_thuc_phien(chay) == ""
    go = [c[-1] for c in goi if c[:2] == ["tmux", "send-keys"]]
    assert go == ["/clear", "Enter", lp.LENH_PHIEN, "Enter"]


def test_danh_thuc_phien_chet_thi_mo_lai_service(monkeypatch):
    monkeypatch.setattr(lp.shutil, "which", lambda x: "/usr/bin/tmux")
    chay, goi = _chay(ma_has=1)
    assert "mở lại" in lp.danh_thuc_phien(chay)
    assert ["systemctl", "--user", "restart", lp.PHIEN] in goi
    chay, _ = _chay(ma_has=1, ma_restart=1)
    assert "không mở được" in lp.danh_thuc_phien(chay)
    monkeypatch.setattr(lp.shutil, "which", lambda x: None)
    assert "không có tmux" in lp.danh_thuc_phien(chay)


def test_vong_go_lai_khi_cho_lau_bo_muc_qua_1_ngay(tmp_path, monkeypatch):
    f = tmp_path / "r.html"
    f.write_text("x")
    cp.them(tmp_path, f, 1, 2, "moi")
    cu = cp.them(tmp_path, f, 1, 3, "cu")
    ds = cp.doc(tmp_path)
    for m in ds:
        m["luc"] = time.time() - (2 * 86400 if m["id"] == cu else cp.GOI_LAI_SAU + 5)
    cp._ghi(tmp_path, ds)
    monkeypatch.setattr(cp, "_goi_luc", 0.0)
    goi = []

    async def bao(chu):
        pass
    asyncio.run(cp.mot_vong(None, tmp_path, bao, mo_lai=lambda: False, goi_lai=lambda: goi.append(1)))
    assert goi == [1]
    assert [m["ten"] for m in cp.doc(tmp_path)] == ["moi"]
