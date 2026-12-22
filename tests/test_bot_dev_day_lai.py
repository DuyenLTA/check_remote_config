"""Dev bao lai CUNG ma + version (build lai, khong tang so) o kenh project: bot phai hoi Check lai + xep verify.

11/11/2026: AIP922 3.9.0 (32) day lai them TikTok config + ads-core 2.0.1, bot im vi coi la build da hoi roi.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from rcr import bot_nhan_build as nb

TIN_DEV = ("Bản build **AIP922** v3.9.0 (32) đã được hoàn thiện. Please check\n"
           "- apply Tutorial SDK 3.7.1, fix ANR cold-start, add TikTok ad config")
PHUT = 60 * 1000


def sf(phut: int) -> int:
    """Snowflake Discord cua mot tin gui luc `phut` (tinh tu moc bat ky)."""
    return (phut * PHUT) << 22


class _Kenh:
    def __init__(self):
        self.sent = []

    async def send(self, chu, **k):
        self.sent.append(chu)


def _bot(tin_luu: dict, dang_chay: bool = False):
    goi = {"verify": []}
    da_bao = set()

    def bao_lan_dau(khoa):
        moi = khoa not in da_bao
        da_bao.add(khoa)
        return moi
    bot = SimpleNamespace(kenh_qa=1, kenh_build={1}, duyet=set(), role=0)
    bot.q = SimpleNamespace(tin=tin_luu, vi_tri=lambda mid: 1 if dang_chay else None, bao_lan_dau=bao_lan_dau,
                            nho_tin=lambda c: tin_luu.update({str(c["msg_id"]): c}))
    bot._duoc_duyet = lambda user: True
    bot._la_qa = lambda user: False

    async def xep_verify(c, kenh):
        goi["verify"].append(c)

    async def hoi_lai(m, tin):
        goi.setdefault("hoi_qa", []).append(tin)
    bot._xep_verify, bot._hoi_lai = xep_verify, hoi_lai
    kenh = _Kenh()
    bot.get_channel = lambda cid: kenh
    return bot, goi, kenh


def _tin(link, phut=24 * 60, webhook=None, tac_gia=6, chu=TIN_DEV):
    return SimpleNamespace(id=sf(phut), author=SimpleNamespace(bot=True, id=tac_gia), webhook_id=webhook,
                           guild=SimpleNamespace(id=9), message_snapshots=[], content=chu, jump_url=link,
                           channel=SimpleNamespace(id=8, name="aip922-nexsus-ai-video-official-group"))


def _cu(link="https://discord.com/x/cu", loai_job=None, da_bam=True):
    c = {"msg_id": sf(0), "ma": "AIP922", "version": "3.9.0 (32)", "package": "p.aip922", "loai_ban": "release",
         "sdk": True, "tutorial": "3.7.1", "link_tin": link, **({"da_bam": True} if da_bam else {})}
    if loai_job:
        c["loai_job"] = loai_job
    return {str(c["msg_id"]): c}


def _gia_lap(monkeypatch, bot_dev=6):
    monkeypatch.setattr(nb.bot_kenh_project, "la_bot_dev", lambda i: i == bot_dev)
    hoi = []

    async def hoi_lai_build(bot, tin, link_tin, gui, doi=None, ban_moi=False):
        if not ban_moi and any(bot.q.vi_tri(t["msg_id"]) is not None for t in nb.tin_da_hoi(bot, tin)):
            return f"Build **{tin['ma']}** đang chờ / đang chạy"
        bot.q.nho_tin({**next(iter(_cu().values())), "msg_id": sf(24 * 60 + 1), "link_tin": link_tin, **(doi or {})})
        hoi.append((link_tin, doi))
        return "Đã gửi tin hỏi Check mới: u"
    monkeypatch.setattr(nb, "hoi_lai_build", hoi_lai_build)
    moi = []

    async def hoi_build_moi(bot, tin, link_tin, kenh, out):
        moi.append(link_tin)
    monkeypatch.setattr(nb, "hoi_build_moi", hoi_build_moi)
    return hoi, moi


def test_dev_day_lai_cung_version_thi_hoi_check_lai_theo_sdk_moi_va_xep_verify(monkeypatch):
    hoi, _ = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu())
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/moi"), None))
    assert [h[0] for h in hoi] == ["https://discord.com/x/moi"] and hoi[0][1]["tutorial"] == "3.7.1"
    assert len(goi["verify"]) == 1 and goi["verify"][0]["msg_id"] == sf(24 * 60 + 1)
    assert goi["verify"][0]["link_tin"] == "https://discord.com/x/moi"


def test_cung_tin_dev_den_hai_lan_chi_xu_ly_mot_lan(monkeypatch):
    """Reconnect phat lai dung tin vua xu ly (link chua kip luu o nhanh ban): khong hoi lap."""
    hoi, _ = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu())
    bot.q.vi_tri = lambda mid: 1
    for _ in range(2):
        asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/moi", webhook=4), None))
    assert [h[0] for h in hoi] == ["https://discord.com/x/moi"] and len(goi["verify"]) == 1

    m = _tin("https://discord.com/x/chat", tac_gia=77)
    m.author.bot = False
    asyncio.run(nb.nhan_tin_build(bot, m, None))
    assert len(hoi) == 1 and len(goi["verify"]) == 1

def test_tin_cu_hon_lan_hoi_gan_nhat_khong_tinh_la_day_lai(monkeypatch):
    """Build hoi qua /check (link rong): quet lai tin lo khi reconnect phat lai tin dev CU -> im."""
    hoi, moi = _gia_lap(monkeypatch)
    luu = _cu(link="")
    c = next(iter(luu.values()))
    c["msg_id"] = sf(10)
    bot, goi, _ = _bot({str(c["msg_id"]): c})
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/dev-0", phut=0), None))
    assert hoi == [] and moi == [] and goi["verify"] == []


def test_dev_dang_cheo_kenh_cung_noi_dung_khong_hoi_trung(monkeypatch):
    """Dev dang CUNG tin build sang kenh khac (chi khac tag nguoi) -> khong phai ban moi, khong hoi lai."""
    hoi, _ = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu())

    async def doc(bot_, link):
        return "<@111> <@222> " + TIN_DEV if link == "https://discord.com/x/cu" else None
    monkeypatch.setattr(nb.bot_dev_day_lai, "_noi_dung_link", doc)
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/kenh-khac", phut=5,
                                            chu="<@333>\n" + TIN_DEV), None))
    assert hoi == [] and goi["verify"] == []


def test_dev_build_lai_trong_15_phut_van_hoi_check(monkeypatch):
    """09/12/2026 user chot khong bao gio lo build: truoc day tin dev trong 15 phut sau lan hoi bi coi la dang cheo
    kenh. Gio noi dung khac (ban build lai) thi van hoi Check, du chi cach 5 phut."""
    hoi, _ = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu())

    async def doc(bot_, link):
        return TIN_DEV
    monkeypatch.setattr(nb.bot_dev_day_lai, "_noi_dung_link", doc)
    moi = TIN_DEV.replace("fix ANR cold-start", "fix crash Home")
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/build-lai", phut=5, chu=moi), None))
    assert [h[0] for h in hoi] == ["https://discord.com/x/build-lai"] and len(goi["verify"]) == 1


def test_khong_doc_duoc_tin_cu_thi_van_hoi(monkeypatch):
    """Tin build cu da xoa / mat quyen doc -> khong biet co trung khong: hoi Check (thua con hon lo build)."""
    hoi, _ = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu())

    async def doc(bot_, link):
        return None
    monkeypatch.setattr(nb.bot_dev_day_lai, "_noi_dung_link", doc)
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/kenh-khac", phut=5), None))
    assert [h[0] for h in hoi] == ["https://discord.com/x/kenh-khac"]


def test_chuan_noi_dung_bo_tag_va_khoang_trang():
    from rcr.bot_dev_day_lai import chuan_noi_dung
    assert chuan_noi_dung("<@1> <@&2>  Bản build  X\n<#3>v1") == chuan_noi_dung("<@!9> bản BUILD x v1")

def test_dev_tra_loi_nhac_version_khong_phai_tin_build(monkeypatch):
    hoi, _ = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu())
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/rep", chu="AIP922 đã fix trên v3.9.0 (32) nhé"), None))
    assert hoi == [] and goi["verify"] == []


def test_nguoi_thuong_o_kenh_project_nhac_lai_version_khong_hoi(monkeypatch):
    hoi, _ = _gia_lap(monkeypatch, bot_dev=6)
    bot, goi, _ = _bot(_cu())
    m = _tin("https://discord.com/x/chat", tac_gia=77)
    m.author.bot = False
    asyncio.run(nb.nhan_tin_build(bot, m, None))
    assert hoi == [] and goi["verify"] == []


def test_luot_cu_dang_chay_van_hoi_check_ban_moi_ngay(monkeypatch):
    """09/12/2026 AIP882 4.6.0 (43): dev day lai luc 11:22 khi luot ban 11:06 dang chay -> truoc day chi ghi mot dong
    vao tin luot cu (bi ghi de khi bam Dung) nen ban moi bi lo. Gio phai hoi Check ban moi ngay, theo SDK tin moi."""
    hoi, _ = _gia_lap(monkeypatch)
    luu = _cu()
    cu_a = next(iter(luu.values()))
    bot, goi, _ = _bot(luu)
    bot.q.vi_tri = lambda mid: 1 if mid == cu_a["msg_id"] else None
    tin = _tin("https://discord.com/x/moi", webhook=4,
               chu=TIN_DEV.replace("Tutorial SDK 3.7.1", "Tutorial SDK 3.7.2"))
    asyncio.run(nb.nhan_tin_build(bot, tin, None))
    assert [h[0] for h in hoi] == ["https://discord.com/x/moi"] and hoi[0][1]["tutorial"] == "3.7.2"
    assert len(goi["verify"]) == 1

def test_lan_dau_khong_ghi_sdk_lan_nay_co_thi_hoi_check_nhu_build_moi(monkeypatch):
    hoi, moi = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu(loai_job="verify"))
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/moi"), None))
    assert moi == ["https://discord.com/x/moi"] and hoi == []


def test_build_chi_co_verify_khong_ghi_sdk_thi_xep_verify_lai(monkeypatch):
    hoi, moi = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu(loai_job="verify"))
    chu = "Bản build **AIP922** v3.9.0 (32) đã được hoàn thiện. Please check\n- fix crash màn Home"
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/moi", chu=chu), None))
    assert hoi == [] and moi == [] and len(goi["verify"]) == 1
    assert goi["verify"][0]["link_tin"] == "https://discord.com/x/moi"
    assert goi["verify"][0]["ban_fix"] is True                 # tin co chu "fix" -> ban fix


def test_dev_day_lai_cung_version_khong_ghi_fix_van_la_ban_fix(monkeypatch):
    hoi, moi = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu(loai_job="verify"))
    chu = "Bản build **AIP922** v3.9.0 (32) đã được hoàn thiện. Please check"
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/moi", chu=chu), None))
    assert len(goi["verify"]) == 1 and goi["verify"][0]["ban_fix"] is True


def test_tin_check_chua_bam_thi_sua_tin_goc_khong_gui_tin_moi(monkeypatch):
    """AIP886 09/12/2026: dev build lien tuc cung version -> moi version chi bao 1 lan, dong 'day lai lan N'."""
    hoi, moi = _gia_lap(monkeypatch)
    luu = _cu(da_bam=False)
    bot, goi, kenh = _bot(luu)
    canh_bao = []

    async def ghi(bot_, c, kenh_, dong):
        canh_bao.append((c["msg_id"], dong))
    monkeypatch.setattr(nb, "_canh_bao", ghi)
    for i, phut in enumerate((24 * 60, 48 * 60)):
        asyncio.run(nb.nhan_tin_build(bot, _tin(f"https://discord.com/x/moi{i}", phut=phut, webhook=4), None))
    c = luu[str(sf(0))]
    assert hoi == [] and moi == [] and kenh.sent == [] and len(luu) == 1
    assert c["link_tin"] == "https://discord.com/x/moi1" and c["so_lan_day"] == 2
    assert [d[0] for d in canh_bao] == [sf(0), sf(0)] and "lần 2" in canh_bao[1][1]
    assert all(v["day_lai"] for v in goi["verify"])


def test_luot_dang_chay_thi_hoi_check_ban_moi_va_ping_qa(monkeypatch):
    hoi, _ = _gia_lap(monkeypatch)
    bot, goi, _ = _bot(_cu(), dang_chay=True)
    ping = []

    async def ping_xong(bot_, tin, chu):
        ping.append(chu)

    async def tin_qa(mid):
        return mid
    monkeypatch.setattr(nb.bot_dev_day_lai.tin_goc, "ping_xong", ping_xong)
    bot._tin_qa = tin_qa

    async def ghi(*a):
        return None
    monkeypatch.setattr(nb, "_canh_bao", ghi)
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/moi", webhook=4), None))
    # Van hoi Check ban moi (khong chi ghi dong vao tin cu) va ping QA o tin hoi MOI.
    assert [h[0] for h in hoi] == ["https://discord.com/x/moi"]
    assert len(ping) == 1 and "đang chờ / chạy" in ping[0]


def test_day_lai_khong_co_bug_thi_im(monkeypatch):
    kenh = _Kenh()

    async def xep(bot, c, kenh_, **k):
        return "không có bug nào của AIP922 cần verify."
    monkeypatch.setattr(nb.bot_job_verify, "xep", xep)
    gui = []

    async def gui_goc(bot, c, chu, send):
        gui.append(chu)
    monkeypatch.setattr(nb.bot_forum, "gui_goc", gui_goc)
    c = {"ma": "AIP922", "version": "3.9.0 (32)", "ban_fix": True}
    asyncio.run(nb.xep_verify(None, {**c, "day_lai": True}, kenh))
    assert gui == []
    asyncio.run(nb.xep_verify(None, c, kenh))     # ban fix lan dau van bao
    assert len(gui) == 1


def test_day_lai_ban_fix_cung_version_thi_plan_fixing_ve_san_build(monkeypatch):
    """Dev day lai ban fix trung ma + version + so build: van doi plan "Fixing" -> "sẵn build" (10/12/2026)."""
    _gia_lap(monkeypatch)
    monkeypatch.setattr(nb.plan_tuan, "ap_plan", lambda tin, out: tin)
    san = []

    async def danh_dau(bot, tin, kenh, out):
        san.append(tin["version"])
    monkeypatch.setattr(nb, "danh_dau_san_build", danh_dau)
    bot, _, _ = _bot(_cu())
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/moi"), None))
    assert san == ["3.9.0 (32)"]


def test_build_ngoai_plan_tuan_o_kenh_project_thi_im(monkeypatch):
    """14/12/2026: build khong co dong trong plan tuan -> khong mo bai Forum, khong hoi Check, khong verify."""
    hoi, moi = _gia_lap(monkeypatch)
    monkeypatch.setattr(nb.plan_tuan, "ap_plan", lambda tin, out: {**tin, "plan_thieu": "x", "ngoai_plan": True})
    bot, goi, kenh = _bot({})
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/moi"), None))
    assert moi == [] and hoi == [] and goi["verify"] == [] and kenh.sent == []


def test_build_ngoai_plan_qa_gui_o_qa_auto_van_hoi(monkeypatch):
    hoi, moi = _gia_lap(monkeypatch)
    monkeypatch.setattr(nb.plan_tuan, "ap_plan", lambda tin, out: {**tin, "plan_thieu": "x", "ngoai_plan": True})
    bot, goi, _ = _bot({})
    m = _tin("https://discord.com/x/qa", chu="AIP922 v3.9.0 (32) apply sdk 3.7.1")
    m.channel = SimpleNamespace(id=1, name="qa-auto")
    asyncio.run(nb.nhan_tin_build(bot, m, None))
    assert moi == ["https://discord.com/x/qa"]


def test_dev_bao_cung_build_hai_tin_cung_luc_chi_hoi_mot_lan(monkeypatch):
    """AIP805 1.5.0 (18) 15/12/2026: 2 tin bao build cach nhau < 1 giay -> bot hoi + bao "Bản fix" 2 lan."""
    _gia_lap(monkeypatch)
    bot, _, _ = _bot({})
    moi = []

    async def hoi_build_moi(bot_, tin, link_tin, kenh, out):
        await asyncio.sleep(0.01)                      # nhuong luot cho tin thu hai chen vao
        moi.append(tin)
        bot_.q.nho_tin({**tin, "msg_id": sf(24 * 60 + 2), "link_tin": link_tin})
    monkeypatch.setattr(nb, "hoi_build_moi", hoi_build_moi)

    async def hai_tin():
        await asyncio.gather(nb.nhan_tin_build(bot, _tin("https://discord.com/x/a", webhook=4), None),
                             nb.nhan_tin_build(bot, _tin("https://discord.com/x/b", webhook=4), None))
    asyncio.run(hai_tin())
    assert len(moi) == 1


def test_tin_build_ghi_fix_update_khong_phai_ban_fix(monkeypatch):
    """AIP805 1.5.0 / AIP927 1.3.0 (15/12/2026): "fix update (app)" la hang muc tinh nang, khong phai ban sua bug."""
    _gia_lap(monkeypatch)
    seen = []

    async def hoi_build_moi(bot_, tin, link_tin, kenh, out):
        seen.append(tin["ban_fix"])
    monkeypatch.setattr(nb, "hoi_build_moi", hoi_build_moi)
    chu = ("Bản build **AIP927** v1.3.0 (8) đã được hoàn thiện. Please check\n"
           "- Tutorial SDK 3.7.1 (từ 3.5.4) + fix update + event tracking AI service")
    bot, _, _ = _bot({})
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/a", chu=chu), None))
    asyncio.run(nb.nhan_tin_build(bot, _tin("https://discord.com/x/b", chu=chu.replace("1.3.0 (8)", "1.4.0 (9)")
                                                          + "\n- fix bug round 1"), None))
    assert seen == [False, True]
