"""Bot chia luot: moi may ranh vao giup, nha may khi co job, dong tien do, Dung. Khong Discord / may that."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from rcr import bot_canh_may, bot_chia_luot as cl
from rcr import bot_hang_doi as h
from rcr import chia_luot_hang, chia_luot_leader


class TinGia:
    def __init__(self, noi_dung):
        self.content, self.lan_sua, self.edited_at = noi_dung, [], None

    async def edit(self, **kw):
        self.lan_sua.append(kw)
        self.content = kw["content"]
        self.edited_at = len(self.lan_sua)


def _job(msg_id=1, package="pkg.a"):
    return {"msg_id": msg_id, "package": package, "version": "1.0 (1)", "loai_ban": "release"}


@pytest.fixture
def luot(tmp_path, monkeypatch):
    """Mot luot chia 8 don vi (1 case/don vi) do may L chay; tra (bot, thu muc luot)."""
    monkeypatch.setattr(chia_luot_leader, "_thu_muc_goc", lambda: tmp_path / "chia-luot")
    goc = tmp_path / "chia-luot" / "pkg.a-L-000000"
    chia_luot_hang.tao(goc, {}, [[f"c{i}"] for i in range(8)], [False] * 8)
    (tmp_path / "chia-luot" / "dang-chay-L.json").write_text(
        json.dumps({"dir": str(goc), "package": "pkg.a", "serial": "L"}), encoding="utf-8")
    q = h.HangDoi(tmp_path / "q.json")
    q.them(_job())
    q.lay()                                     # luot leader dang chay, hang het job cho
    tin = TinGia("**AIP1** `1.0`\nđang chạy")

    async def tin_qa(_msg_id):
        return tin
    bot = SimpleNamespace(q=q, ban={"L": 1}, tro_giup={}, _tin_qa=tin_qa, tin=tin)
    yield bot, goc
    chia_luot_hang.nha_leader(goc)


@pytest.fixture
def khong_chay(monkeypatch):
    """Chan viec chay helper that: ghi lai (job, serial) thay vi cai build / tao tien trinh."""
    goi = []

    async def gia(bot, job, serial, thu_muc):
        goi.append(serial)
    monkeypatch.setattr(cl, "_chay_tro_giup", gia)
    return goi


def _chay_moi(bot, may):
    async def do():
        await cl.moi_tro_giup(bot, may)
        await asyncio.sleep(0)                  # cho task _chay_tro_giup gia chay
    asyncio.run(do())


def test_co_tat_thi_khong_bat(monkeypatch):
    monkeypatch.delenv("RCR_CHIA_LUOT", raising=False)
    assert cl.bat() is False
    monkeypatch.setenv("RCR_CHIA_LUOT", "1")
    assert cl.bat() is True


def test_luot_dang_chay_chi_lay_luot_cua_bot(luot):
    bot, goc = luot
    assert [x["msg_id"] for x in cl.luot_dang_chay(bot)] == [1]
    bot.ban.clear()                            # leader khong thuoc bot (chay tay) -> khong vao giup
    assert cl.luot_dang_chay(bot) == []


def test_moi_helper_khi_rong_job_va_du_case_cho(luot, khong_chay):
    bot, _ = luot
    _chay_moi(bot, ["H1"])
    assert khong_chay == ["H1"] and bot.tro_giup == {"H1": 1}


def test_hai_may_ranh_cho_8_chi_moi_mot(luot, khong_chay):
    bot, _ = luot                              # 8 don vi cho: 1 helper dang cai tru 6 -> con 2 < 6
    _chay_moi(bot, ["H1", "H2"])
    assert khong_chay == ["H1"]


def test_duoi_nguong_khong_moi(luot, khong_chay):
    bot, goc = luot
    for _ in range(3):                         # leader an 3 don vi: con 5 cho < 6
        chia_luot_hang.hoan_thanh(goc, chia_luot_hang.lay(goc, "L"))
    _chay_moi(bot, ["H1"])
    assert khong_chay == []


def test_con_job_lay_duoc_thi_khong_moi(luot, khong_chay):
    bot, _ = luot
    bot.q.them(_job(2, "pkg.b"))
    _chay_moi(bot, ["H1"])
    assert khong_chay == []


def test_serial_xau_khong_duoc_chay(luot, khong_chay):
    bot, _ = luot
    _chay_moi(bot, ["a b; rm"])
    assert khong_chay == []


def test_job_moi_vao_thi_ghi_dung_cho_helper(luot):
    bot, goc = luot
    bot.tro_giup["H1"] = 1
    asyncio.run(cl.nha_khi_co_job(bot))
    assert not chia_luot_hang.bi_dung(goc, "H1")      # hang het job -> giu helper
    bot.q.them(_job(2, "pkg.b"))
    asyncio.run(cl.nha_khi_co_job(bot))
    assert chia_luot_hang.bi_dung(goc, "H1")


def test_dung_goi_dung_cho_moi_helper_cua_luot(luot, monkeypatch):
    bot, _ = luot
    bot.tro_giup.update({"H1": 1, "H2": 1, "H3": 7})
    goi = []
    monkeypatch.setattr(cl.bot_tien_trinh, "dung", lambda s, ly, chu: goi.append((s, chu)) or True)
    assert cl.dung_tro_giup(bot, 1, "QA bam Dung") == 2
    assert sorted(goi) == [("H1", 1), ("H2", 1)]


def test_tien_do_sua_tin_goc_toi_da_moi_60s_va_chi_khi_doi(luot):
    bot, goc = luot
    asyncio.run(cl.cap_nhat_tien_do(bot, 1000))
    assert bot.tin.lan_sua == []                       # chua co helper: khong co dong
    bot.tro_giup["H1"] = 1
    asyncio.run(cl.cap_nhat_tien_do(bot, 1000))
    assert bot.tin.content == "**AIP1** `1.0`\nđang chạy\n🔀 Chia lượt: 2 máy (L, H1) · 0/8 case xong"
    asyncio.run(cl.cap_nhat_tien_do(bot, 1030))        # khong doi
    chia_luot_hang.hoan_thanh(goc, chia_luot_hang.lay(goc, "L"))
    asyncio.run(cl.cap_nhat_tien_do(bot, 1030))        # doi nhung chua du 60s
    assert len(bot.tin.lan_sua) == 1
    asyncio.run(cl.cap_nhat_tien_do(bot, 1061))
    assert len(bot.tin.lan_sua) == 2
    assert bot.tin.content.count("🔀") == 1 and bot.tin.content.endswith("1/8 case xong")
    assert all(set(k) == {"content"} for k in bot.tin.lan_sua)   # khong dong vao view / embed


def test_tien_do_khong_sua_khi_job_da_co_ket_qua(luot):
    bot, _ = luot
    bot.tro_giup["H1"] = 1
    bot.q.jobs[0]["kq"] = {"trang_thai": "XONG"}
    asyncio.run(cl.cap_nhat_tien_do(bot, 1000))
    assert bot.tin.lan_sua == []


def test_canh_may_canh_ca_helper(monkeypatch):
    goi = []
    monkeypatch.setattr(bot_canh_may.bot_tien_trinh, "dung", lambda s, ly, chu: goi.append((s, chu)))
    bot = SimpleNamespace(ban={"L": 1}, tro_giup={"H1": 1})
    monkeypatch.setattr(bot_canh_may.time, "time", lambda: 1000)
    asyncio.run(bot_canh_may.kiem(bot, {"L"}))
    monkeypatch.setattr(bot_canh_may.time, "time", lambda: 1000 + bot_canh_may.HAN_MAT_MAY)
    asyncio.run(bot_canh_may.kiem(bot, {"L"}))
    assert goi == [("H1", 1)]


def test_chay_tro_giup_cai_roi_chay_va_don_dep(luot, monkeypatch, tmp_path):
    bot, goc = luot
    bot.tro_giup["H1"] = 1
    goi = {}
    monkeypatch.setattr(cl.bot_cong_viec, "cai", lambda *a: goi.setdefault("cai", a) and {"ok": 1})
    monkeypatch.setattr(cl.bot_tien_trinh, "chay",
                        lambda cmd, khoa, timeout, **kw: goi.setdefault("cmd", cmd) and SimpleNamespace(returncode=0, stderr=""))
    asyncio.run(cl._chay_tro_giup(bot, _job(), "H1", goc))
    assert goi["cai"] == ("pkg.a", "1.0 (1)", "release", "H1")
    assert goi["cmd"][-2:] == ["--tro-giup", str(goc)] and "--serial" in goi["cmd"]
    assert bot.tro_giup == {}


def test_cai_hong_thi_bo_khong_chay_helper(luot, monkeypatch):
    bot, goc = luot
    bot.tro_giup["H1"] = 1
    monkeypatch.setattr(cl.bot_cong_viec, "cai", lambda *a: {"loi": "App Tester chua co build"})
    monkeypatch.setattr(cl.bot_tien_trinh, "chay", lambda *a, **k: pytest.fail("khong duoc chay helper"))
    asyncio.run(cl._chay_tro_giup(bot, _job(), "H1", goc))
    assert bot.tro_giup == {} and bot.tin.lan_sua == []    # khong dung toi tin goc


def _chay_worker(monkeypatch, tmp_path, bat):
    """Chay dung mot nhip BuildBot.worker voi bot gia, 1 may ranh; tra danh sach ham chia luot da duoc goi."""
    from rcr import discord_bot as db

    goi = []
    monkeypatch.setattr(db, "OUT", tmp_path)

    class Adb:
        async def devices(self):
            return [SimpleNamespace(ready=True, serial="S1", model="")]
    monkeypatch.setattr(db, "AdbClient", Adb)
    sleep_that = asyncio.sleep

    async def nhanh(_s):
        await sleep_that(0)
    monkeypatch.setattr(db.asyncio, "sleep", nhanh)
    monkeypatch.setattr(db.bot_chia_luot, "bat", lambda: bat)
    for ten in ("nha_khi_co_job", "cap_nhat_tien_do"):
        async def f(_bot, _ten=ten):
            goi.append(_ten)
        monkeypatch.setattr(db.bot_chia_luot, ten, f)

    async def moi(_bot, may):
        goi.append(("moi_tro_giup", may))
    monkeypatch.setattr(db.bot_chia_luot, "moi_tro_giup", moi)
    lan = iter([False, True])

    async def san():
        return None
    fake = SimpleNamespace(wait_until_ready=san, is_closed=lambda: next(lan), q=h.HangDoi(tmp_path / "q.json"),
                           ban={}, tro_giup={}, dieu_phoi=0, _da_bao_firebase=False)
    asyncio.run(db.BuildBot.worker(fake))
    return goi


def test_worker_co_tat_khong_goi_chia_luot(monkeypatch, tmp_path):
    assert _chay_worker(monkeypatch, tmp_path, False) == []


def test_worker_co_bat_moi_may_ranh_vao_giup(monkeypatch, tmp_path):
    assert _chay_worker(monkeypatch, tmp_path, True) == ["nha_khi_co_job", ("moi_tro_giup", ["S1"]), "cap_nhat_tien_do"]


def test_may_da_moi_vao_luot_roi_thi_khong_moi_lai_du_con_ranh(luot, khong_chay):
    bot, _ = luot
    _chay_moi(bot, ["H1"])
    assert khong_chay == ["H1"]
    bot.tro_giup.pop("H1")                     # helper thoat ngay (cai hong / bi xin nha may) -> may lai ranh
    _chay_moi(bot, ["H1"])
    _chay_moi(bot, ["H1"])
    assert khong_chay == ["H1"]                # khong go app + cai lai + moi lai mai mai
    _chay_moi(bot, ["H2"])                     # may khac van duoc moi
    assert khong_chay == ["H1", "H2"]


def test_het_luot_thi_quen_cac_cap_da_moi(luot, khong_chay):
    bot, goc = luot
    _chay_moi(bot, ["H1"])
    assert len(bot.tro_da_thu) == 1
    chia_luot_hang.nha_leader(goc)
    bot.tro_giup.clear()
    _chay_moi(bot, ["H2"])
    assert bot.tro_da_thu == set()


def test_nguong_moi_dem_case_khong_dem_don_vi(luot, khong_chay):
    bot, goc = luot                            # 2 don vi x 3 case = 6 case cho: du nguong du chi co 2 don vi
    data = chia_luot_hang._doc(goc)
    data["don_vi"] = [{**u, "keys": [f"a{u['id']}{j}" for j in range(3)]} for u in data["don_vi"][:2]]
    chia_luot_hang._ghi(goc, data)
    assert cl.luot_dang_chay(bot)[0]["case_cho"] == 6
    _chay_moi(bot, ["H1"])
    assert khong_chay == ["H1"]


def test_nguong_moi_5_case_cho_thi_khong_moi_du_nhieu_don_vi_it_case(luot, khong_chay):
    bot, goc = luot
    data = chia_luot_hang._doc(goc)
    data["don_vi"] = [{**u, "keys": ["a"] if u["id"] < 5 else []} for u in data["don_vi"]]    # 5 case, 8 don vi
    chia_luot_hang._ghi(goc, data)
    _chay_moi(bot, ["H1"])
    assert khong_chay == []


def test_dang_cai_tru_theo_case(luot, khong_chay):
    bot, goc = luot
    data = chia_luot_hang._doc(goc)
    data["don_vi"] = [{**u, "keys": [f"a{u['id']}{j}" for j in range(3)]} for u in data["don_vi"][:3]]   # 9 case
    chia_luot_hang._ghi(goc, data)
    _chay_moi(bot, ["H1", "H2"])               # H1 dang cai tru 6 -> con 3 < 6
    assert khong_chay == ["H1"]


def test_tien_do_bo_qua_khi_tin_goc_vua_bi_cho_khac_sua_giua_hai_lan_doc(luot):
    bot, _ = luot
    bot.tro_giup["H1"] = 1
    tin = bot.tin
    so_lan = []

    async def tin_qa(_msg_id):
        so_lan.append(1)
        if len(so_lan) == 2:                   # giua hai lan doc: cho khac ghi de ca noi dung tin goc
            tin.content = "**AIP1** `1.0`\n⛔ Cài không được"
            tin.edited_at = "vua-sua"
        return tin
    bot._tin_qa = tin_qa
    asyncio.run(cl.cap_nhat_tien_do(bot, 1000))
    assert tin.lan_sua == [] and "🔀" not in tin.content    # khong de len ban sua cua cho khac
    so_lan.clear()
    so_lan.extend([0, 0])                      # nhip sau tin da on dinh -> them dong tien do vao noi dung MOI
    asyncio.run(cl.cap_nhat_tien_do(bot, 1001))
    assert tin.content.startswith("**AIP1** `1.0`\n⛔ Cài không được\n🔀") and len(tin.lan_sua) == 1


def test_tien_do_khong_de_len_tin_khi_ket_qua_ve_sau_lan_doc_cuoi(luot):
    bot, _ = luot
    bot.tro_giup["H1"] = 1
    job = bot.q.jobs[0]
    tin = bot.tin

    async def tin_qa(_msg_id):
        job["kq"] = {"trang_thai": "XONG"}      # ket qua ve ngay truoc luc sua
        return tin
    bot._tin_qa = tin_qa
    asyncio.run(cl.cap_nhat_tien_do(bot, 1000))
    assert tin.lan_sua == []


def test_tien_do_cho_khoa_tin_goc_cua_cho_sua_khac(luot):
    from rcr import bot_khoa_tin_goc
    bot, _ = luot
    bot.tro_giup["H1"] = 1
    tin = bot.tin

    async def do():
        async with bot_khoa_tin_goc.khoa(1):             # cho khac (ket qua / dung luot) dang sua tin
            t = asyncio.create_task(cl.cap_nhat_tien_do(bot, 1000))
            await asyncio.sleep(0.05)
            assert tin.lan_sua == []                     # chua duoc sua trong luc khoa bi giu
        await t
    asyncio.run(do())
    assert len(tin.lan_sua) == 1


def test_luot_vang_mat_thoang_qua_van_nho_cap_da_moi(luot, khong_chay):
    bot, goc = luot
    _chay_moi(bot, ["H1"])
    assert khong_chay == ["H1"]
    bot.ban.pop("L")                                     # leader tam thoi khong nam trong bot.ban
    _chay_moi(bot, ["H2"])
    assert (("H1", str(goc)) in bot.tro_da_thu)          # luot van song: khong quen cap da moi
    bot.ban["L"] = 1
    bot.tro_giup.clear()
    _chay_moi(bot, ["H1"])
    assert khong_chay.count("H1") == 1                   # H1 khong bi moi lai


def test_co_dung_cu_xoa_truoc_khi_tao_helper_va_co_moi_duoc_giu(luot, monkeypatch):
    bot, goc = luot
    chia_luot_hang.dat_dung(goc, "H1")                  # co cu tu lan vao truoc
    thay = []

    async def gia(bot_, job, serial, thu_muc):
        thay.append(chia_luot_hang.bi_dung(thu_muc, serial))
        chia_luot_hang.dat_dung(thu_muc, serial)         # bot xin nha may trong luc cai build
    monkeypatch.setattr(cl, "_chay_tro_giup", gia)
    _chay_moi(bot, ["H1"])
    assert thay == [False]                               # co cu da bi go truoc khi helper tao
    assert chia_luot_hang.bi_dung(goc, "H1")             # co moi con nguyen cho helper ton trong
