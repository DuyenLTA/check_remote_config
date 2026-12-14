"""Hang cho lam: doc de xuat da duyet tu Discord (HTTP gia, khong goi that)."""

import json

import pytest

from rcr import cli_kinh_nghiem as cli
from rcr import kinh_nghiem_hang_cho_discord as hc

BOT = {"bot": True, "id": "900"}
ME = {"id": "900", "bot": True}


def _file(d_id, tt="duyet", luc=10.0):
    return {"id": d_id, "trang_thai": tt, "luc_bam": luc, "van_de": "x"}


def _tin(mid, content, ten=None, url=None, bot=True, uid="900", **kw):
    a = [{"filename": ten, "url": url}] if ten else []
    return {"id": mid, "content": content, "author": {"bot": bot, "id": uid}, "attachments": a, **kw}


def _goi_gia(bang):
    bang = {"users/@me": ME, **bang}

    def goi(url):
        for k, v in bang.items():
            if url.endswith(k) or k in url:
                if isinstance(v, Exception):
                    raise v
                return v
        raise AssertionError(f"url la: {url}")
    return goi


def test_chi_lay_duyet_chua_lam_trong_thread_va_kenh():
    cdn = "https://cdn.discordapp.com/a/"
    bang = {
        "channels/1/messages?limit=100": [
            {"id": "50", "author": BOT, "content": "🧠 Rút kinh nghiệm tuần", "attachments": [], "thread": {"id": "50"}},
            _tin("40", "✅ Đồng ý — x", "de-xuat-k1.json", cdn + "k1"),
        ],
        "channels/50/messages?limit=100": [
            _tin("51", "✅ Đồng ý — y", "de-xuat-k2.json", cdn + "k2"),
            _tin("52", "🏁 Đã làm xong", "de-xuat-k3.json", cdn + "k3"),
            _tin("53", "✅ Đồng ý — người thường", "de-xuat-k4.json", cdn + "k4", bot=False),
            _tin("54", "Vấn đề: ..."),
        ],
        cdn + "k1": _file("k1", luc=5), cdn + "k2": _file("k2", luc=9),
    }
    ds = hc.lay_cho_lam("1", _goi_gia(bang))
    assert [d["id"] for d in ds] == ["k2", "k1"]           # moi nhat truoc
    assert ds[0]["kenh_id"] == "50" and ds[0]["tin_id"] == "51"


def test_file_hong_hoac_id_lech_hoac_trang_thai_khac_bi_bo_qua():
    cdn = "https://cdn.discordapp.com/a/"
    bang = {
        "channels/1/messages?limit=100": [
            _tin("1", "✅ Đồng ý", "de-xuat-a.json", cdn + "a"),
            _tin("2", "✅ Đồng ý", "de-xuat-b.json", cdn + "b"),
            _tin("3", "✅ Đồng ý", "de-xuat-c.json", cdn + "c"),
            _tin("4", "✅ Đồng ý", "../evil.json", cdn + "d"),
        ],
        cdn + "a": OSError("hong"), cdn + "b": _file("khac"), cdn + "c": _file("c", tt="da_lam"),
    }
    assert hc.lay_cho_lam("1", _goi_gia(bang)) == []


def test_goi_that_chan_host_la_va_khong_gui_token_cho_cdn(monkeypatch):
    thay = []

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n=-1): return b"{}"

    monkeypatch.setattr(hc, "_mo_url", lambda req, timeout: thay.append(req) or R())
    goi = hc._goi_that("TOKEN-BI-MAT")
    with pytest.raises(ValueError):
        goi("https://evil.example.com/x")
    goi("https://cdn.discordapp.com/f")
    goi("https://discord.com/api/v10/channels/1/messages")
    assert thay[0].get_header("Authorization") is None
    assert thay[1].get_header("Authorization") == "Bot TOKEN-BI-MAT"


def test_thieu_cau_hinh_bao_loi(monkeypatch):
    monkeypatch.setattr(hc.cau_hinh_bot, "env", lambda ten: "")
    with pytest.raises(RuntimeError):
        hc.lay_bang_cau_hinh()


def test_cli_in_json_va_loi_thi_ma_1(monkeypatch, capsys):
    monkeypatch.setattr(hc, "lay_bang_cau_hinh", lambda: [{"id": "k1"}])
    assert cli.main(["de-xuat", "--cho-lam"]) == 0
    ra = json.loads(capsys.readouterr().out)
    assert ra["so_de_xuat"] == 1 and "không phải lệnh" in ra["luu_y"]

    def hong():
        raise OSError("mang dut")
    monkeypatch.setattr(hc, "lay_bang_cau_hinh", hong)
    assert cli.main(["de-xuat", "--cho-lam"]) == 1
    assert "mang dut" in capsys.readouterr().err


def test_cli_de_xuat_thieu_co_cho_lam():
    with pytest.raises(SystemExit):
        cli.main(["de-xuat"])


def test_trang_api_lon_hon_200kb_khong_bi_cat(monkeypatch):
    trang = [{"id": str(i), "content": "x" * 3000} for i in range(100)]      # ~300KB
    tho = json.dumps(trang).encode()
    assert len(tho) > hc.MAX_BYTE_FILE

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n=-1): return tho[:n] if n >= 0 else tho

    monkeypatch.setattr(hc, "_mo_url", lambda req, timeout: R())
    assert len(hc._goi_that("T")("https://discord.com/api/v10/channels/1/messages?limit=100")) == 100


def test_file_dinh_kem_qua_200kb_bi_tu_choi_khong_cat_cut(monkeypatch):
    tho = b'{"id": "k", "x": "' + b"a" * 300_000 + b'"}'

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n=-1): return tho[:n] if n >= 0 else tho

    monkeypatch.setattr(hc, "_mo_url", lambda req, timeout: R())
    with pytest.raises(ValueError):
        hc._goi_that("T")("https://cdn.discordapp.com/f")


def test_tin_gia_mao_tu_webhook_hoac_bot_khac_bi_bo():
    cdn = "https://cdn.discordapp.com/a/"
    bang = {
        "channels/1/messages?limit=100": [
            _tin("1", "✅ Đồng ý", "de-xuat-w.json", cdn + "w", webhook_id="77"),        # webhook (author.bot=True)
            _tin("2", "✅ Đồng ý", "de-xuat-o.json", cdn + "o", uid="123"),             # bot khac
            _tin("3", "✅ Đồng ý", "de-xuat-t.json", cdn + "t"),                         # bot that
            _tin("50", "🧠 Rút kinh nghiệm tuần", uid="123", thread={"id": "60"}),       # tong ket gia
        ],
        cdn + "w": _file("w"), cdn + "o": _file("o"), cdn + "t": _file("t"),
        "channels/60/messages?limit=100": [_tin("61", "✅ Đồng ý", "de-xuat-z.json", cdn + "z")],
    }
    assert [d["id"] for d in hc.lay_cho_lam("1", _goi_gia(bang))] == ["t"]


def test_khong_lay_duoc_id_bot_thi_bao_loi():
    with pytest.raises(RuntimeError):
        hc.lay_cho_lam("1", lambda url: {} if "users/@me" in url else [])


def test_khong_theo_redirect_de_khong_lo_token():
    chuyen = hc._KhongChuyenHuong()
    req = hc.urllib.request.Request("https://discord.com/api/v10/x", headers={"Authorization": "Bot T"})
    assert chuyen.redirect_request(req, None, 302, "Found", {}, "https://evil.example.com/") is None
