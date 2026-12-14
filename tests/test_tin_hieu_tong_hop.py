import json

from rcr.tin_hieu_tong_hop import chuan_ly_do, doc, doc_co_hong, gom_mau


def _luot(msg, **kw):
    return {"loai": "luot", "luc": 100, "msg_id": msg, "ma": "AIP1", "version": "1.0", "ten_may": "Pixel", **kw}


def _menu(msg, de_xuat, chon=()):
    return {"loai": "menu_bug", "luc": 100, "msg_id": msg, "ma": f"AIP{msg}", "version": "1", "ket": "log",
            "de_xuat": de_xuat, "chon": list(chon)}


def test_chuan_ly_do_serial_va_so_cung_khoa():
    a = chuan_ly_do("device not found: R58M12ABCD after 30 s")
    b = chuan_ly_do("Device not found: ZY22XQ9999 after 45 s")
    assert a == b and "device not found" in a
    assert chuan_ly_do('loi "abc xyz" 0xdeadbeef') == chuan_ly_do('loi "khac" 0x1f')
    assert len(chuan_ly_do("x" * 300)) <= 80


def test_mau_mot_luot_bi_loai_hai_luot_co():
    loi = [{"case": "C1", "loi": "uiautomator dump that bai 27"}]
    assert gom_mau([_luot(1, loi_chay=loi)]) == []
    m = gom_mau([_luot(1, loi_chay=loi), _luot(2, loi_chay=loi)])
    assert len(m) == 1 and m[0]["id"] == "M01" and m[0]["loai"] == "loi_tool" and m[0]["so_luot"] == 2


def test_cung_msg_id_ghi_hai_lan_tinh_mot_luot():
    loi = [{"case": "C1", "loi": "device not found"}]
    assert gom_mau([_luot(1, loi_chay=loi), _luot(1, loi_chay=loi)]) == []


def test_bug_gia_expected_hai_app_cung_cau_mot_mau():
    bug = {"case": "C9", "tab": "T", "expected": "Hien native 5 lan"}
    m = [x for x in gom_mau([_menu(1, [bug]), _menu(2, [bug])]) if x["loai"] == "bug_gia_expected"]
    assert len(m) == 1 and m[0]["so_luot"] == 2 and m[0]["vi_du"][0]["case"] == "C9"


def test_bug_duoc_chon_khong_phai_bug_gia():
    bug = {"case": "C9", "tab": "T", "expected": "x"}
    assert gom_mau([_menu(1, [bug], ["C9"]), _menu(2, [bug], ["C9"])]) == []


def test_cham_tay_lech_va_verify_giu_va_blocked():
    ct = [{"case": "C1", "v_truoc": "PASS", "v": "FAIL"}]
    vf = {"loai": "verify", "luc": 1, "msg_id": 5, "dong": [{"case": "C", "ket": "giu", "ly_do": "chua fix"}]}
    vf2 = {**vf, "msg_id": 6}
    bl = [{"case": "C2", "ly_do": "can OPPO"}]
    m = gom_mau([_luot(1, cham_tay=ct, blocked=bl), _luot(2, cham_tay=ct, blocked=bl), vf, vf2])
    assert {x["loai"] for x in m} == {"cham_tay_lech", "blocked", "verify_giu"}
    assert next(x for x in m if x["loai"] == "cham_tay_lech")["khoa"] == "PASS->FAIL"


def test_toi_da_20_mau():
    rows = [_luot(i, blocked=[{"case": "C", "ly_do": f"ly do {chr(97 + j)}"} for j in range(25)]) for i in (1, 2)]
    assert len(gom_mau(rows)) == 20


def test_dong_hong_bi_bo(tmp_path):
    f = tmp_path / "tin-hieu-luot.jsonl"
    f.write_text('{"loai": "luot", "luc": 10}\nkhong phai json\n[1]\n{"loai": "luot", "luc": 500}\n', encoding="utf-8")
    rows, hong = doc_co_hong(tmp_path)
    assert len(rows) == 2 and hong == 2
    assert len(doc(tmp_path, 100)) == 1
    assert doc(tmp_path / "khong-co") == []


def test_gom_mau_chiu_dong_la():
    assert gom_mau([None, {"loai": "luot", "can_nguoi": "rac", "luc": 1}]) == []
    json.dumps(gom_mau([]))


def _cham(ma, msg, ds):
    return _luot(msg, ma=ma, giay_cham_nhat=ds)


def test_cham_nhat_khoa_theo_ma_va_case_va_chi_dem_khi_vuot_nguong():
    top = [["C1", 600], ["C2", 100], ["C3", 90], ["C4", 80]]       # C1 > 2x trung vi (95) va > 180s
    m = gom_mau([_cham("AIP1", 1, top), _cham("AIP1", 2, top)])
    assert [(x["loai"], x["khoa"]) for x in m] == [("cham_nhat", "AIP1|C1")]
    # cung case o app khac nhau khong gop thanh mot mau
    assert gom_mau([_cham("AIP1", 1, top), _cham("AIP2", 2, top)]) == []


def test_cham_nhat_duoi_180s_hoac_khong_vuot_2_lan_trung_vi_khong_tinh():
    gan_nhau = [["C1", 170], ["C2", 100], ["C3", 90]]               # 170 > 2x95? khong; duoi 180s
    deu = [["C1", 400], ["C2", 380], ["C3", 360]]                   # tren 180s nhung khong vuot 2x trung vi
    assert gom_mau([_cham("A", 1, gan_nhau), _cham("A", 2, gan_nhau)]) == []
    assert gom_mau([_cham("A", 1, deu), _cham("A", 2, deu)]) == []
