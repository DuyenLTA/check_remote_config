import json

from rcr import cli_kinh_nghiem
from rcr.tin_hieu_so_do_tuan import TRONG, bang, chia_tuan, so_do, tom_tat

NGAY = 86400


def _luot(luc, so_case=10, giay_tb=0, **kw):
    return {"loai": "luot", "luc": luc, "so_case": so_case, "giay_tb": giay_tb, **kw}


def test_so_do_tay_40_phan_tram_bug_gia():
    menu = {"loai": "menu_bug", "luc": 1, "de_xuat": [{"case": str(i)} for i in range(10)], "chon": list("012345")[:6]}
    d = so_do([_luot(1), _luot(2), _luot(3), menu])
    assert d["so_luot"] == 3 and d["ti_le_bug_gia"] == 0.4


def test_so_do_cham_tay_loi_tool_giay():
    a = _luot(1, so_case=10, giay_tb=20, cham_tay=[{"case": "A"}], can_nguoi=[{"case": "A"}, {"case": "B"}],
              loi_chay=[{"case": "X"}, {"case": "Y"}])
    b = _luot(2, so_case=30, giay_tb=40)
    d = so_do([a, b])
    assert d["ti_le_cham_tay"] == 2 / 40
    assert d["loi_tool_moi_luot"] == 1.0
    assert d["giay_tb_moi_case"] == (20 * 10 + 40 * 30) / 40


def test_chia_0_ra_none_va_bang_khong_loi():
    d = so_do([])
    assert all(d[k] is None for k in ("ti_le_bug_gia", "ti_le_cham_tay", "loi_tool_moi_luot", "giay_tb_moi_case"))
    out = bang([], [])
    assert TRONG in out and "ZeroDivision" not in out
    assert so_do([_luot(1, so_case=0)])["ti_le_cham_tay"] is None


def test_bang_co_chenh_va_menu_chua_duyet():
    nay = [_luot(1, so_case=10, cham_tay=[{"case": "A"}])]
    truoc = [_luot(1, so_case=10, cham_tay=[{"case": "A"}, {"case": "B"}, {"case": "C"}])]
    out = bang(nay, truoc, menu_chua_duyet=7)
    assert "10.0%" in out and "30.0%" in out and "-20.0 điểm %" in out and "chưa duyệt | 7" in out


def test_chia_tuan_cua_so_14_7_ngay():
    now = 100 * NGAY
    nay, truoc = chia_tuan([{"luc": now - 1}, {"luc": now - 8 * NGAY}, {"luc": now - 20 * NGAY}], now)
    assert len(nay) == 1 and len(truoc) == 1


def test_cli_json_hop_le(tmp_path, capsys):
    import time
    f = tmp_path / "tin-hieu-luot.jsonl"
    now = time.time()
    f.write_text(json.dumps(_luot(now - 100)) + "\nrac\n", encoding="utf-8")
    assert cli_kinh_nghiem.main(["gom", "--json", "--out-dir", str(tmp_path)]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["tuan_nay"]["so_luot"] == 1 and d["dong_hong"] == 1 and d["mau"] == []


def test_cli_khong_co_file_in_bang(tmp_path, capsys):
    assert cli_kinh_nghiem.main(["gom", "--out-dir", str(tmp_path)]) == 0
    assert TRONG in capsys.readouterr().out


def test_tom_tat_tuan_trong_thi_khong_gui():
    assert tom_tat([], [], 0, 24, []) is None


def test_tom_tat_doc_hieu_khong_bang_khong_chu_chua_co_du_lieu():
    nay = [_luot(1, so_case=10, cham_tay=[{"case": "A"}])]
    truoc = [_luot(1, so_case=10, cham_tay=[{"case": "A"}, {"case": "B"}, {"case": "C"}])]
    dx = [{"van_de": "Popup AdMob che nút Close nên case ad_close bị BLOCKED", "de_xuat_sua": "Né popup bằng tap ngoài khung"}]
    out = tom_tat(nay, truoc, 2, 24, dx)
    assert "1 lượt, 10 case" in out and "phải chấm tay: 10% (tuần trước 30%)" in out
    assert "quá 24 giờ: **2**" in out and "Đồng ý" in out
    assert "Đề xuất sửa (1)" in out and "1. Popup AdMob che nút Close" in out and "→ Sửa: Né popup" in out
    assert "|" not in out and TRONG not in out


def test_tom_tat_chi_co_menu_qua_han_van_gui():
    out = tom_tat([], [], 3, 24, [])
    assert "chưa chạy lượt nào" in out and "**3**" in out and "không có" in out
