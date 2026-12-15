"""Bot chinh nhan tin bao build: tach ma app + version, tra package, hoi QA o kenh QA (nut Check), xep luot
verify bug Reviewing; QA gui lai tin build de chay lai.

Goi tu `BuildBot.on_message` (sau khi da loai tin dieu phoi, may phu, hoi dap). Ham nhan `bot` (BuildBot) va goi
lai cac method mong cua no (`bot._hoi_lai`, `bot._xep_verify`) de test thay duoc tung buoc.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import discord

from . import (bot_cong_viec, bot_dev_day_lai, bot_forum, bot_jira_rest, bot_job_verify, bot_kenh_project,
               bot_testvsl, build_ma_app, plan_tuan, plan_tuan_fixing, plan_tuan_san_build)
from . import bot_tin_goc as tin_goc
from .bot_giao_dien import GIU_KHI_HOI_LAI, NUT_HOI, noi_dung, nut

log = logging.getLogger("rcr-bot")
CHO_JIRA, SO_LAN_JIRA = 5 * 60, 6     # Jira mat ket noi khi xep verify: thu lai moi 5 phut, toi da 30 phut


async def nhan_tin_build(bot, m: discord.Message, out: Path) -> None:
    # dev bao build qua webhook "Build Notification" (author.bot=True) hoac bot Assistant cua dev
    # (DungNT2-Assistant, co trong bang tag dev) -> nhan; bo bot khac
    if m.author.bot and not m.webhook_id and not bot_kenh_project.la_bot_dev(m.author.id):
        return
    # Chi nhan build o kenh rieng cua tung project (`aip922-...`, moi server bot dang o) va kenh trong
    # DISCORD_BUILD_CHANNEL_ID (qa-auto). Kenh chung build-notification bo tu 30/10/2026 (user chot: chat
    # thuong o do bi bot hoi nham la tin build).
    if build_ma_app.la_kenh_bo(getattr(m.channel, "name", "")):
        return
    o_kenh_build = m.channel.id in bot.kenh_build
    ma_kenh = "" if o_kenh_build else build_ma_app.ma_cua_kenh(
        getattr(getattr(m.channel, "parent", None) or m.channel, "name", ""))
    if not o_kenh_build and not (ma_kenh and m.guild):
        return
    # QA nhan o kenh project ("test pass v1.4.0(14)... rls") khong phai tin bao build: khong hoi
    # (user chot 30/10/2026 - tin bao rls AIP805 bi nhan nham la build). QA gui lai build thi gui o qa-auto.
    # Tin do bao "test pass" thi nhac xoa condition testvsl o qa-auto (user chot 20/11/2026, `bot_testvsl`).
    if m.channel.id != bot.kenh_qa and not m.webhook_id and bot._la_qa(m.author):
        # QA tu tag dev nho check bug -> plan tuan "Testing" thanh "Fixing" (user chot 10/12/2026)
        if not await plan_tuan_fixing.nhan_tin_qa(bot, m, ma_kenh, noi_dung(m), out):
            await bot_testvsl.nhan_tin_pass(bot, m, ma_kenh, out)
        return
    chu = noi_dung(m)
    # Kenh project: chi tin dung mau dev bao build ("Bản build ... đã được hoàn thiện") moi la build - chat nhac
    # ma app + version khong tinh (user chot 23/11/2026). qa-auto: QA tu gui build, doc theo ma app + version nhu cu.
    tin = build_ma_app.tach(chu, ma_kenh) if o_kenh_build or build_ma_app.la_tin_bao_build(chu) else None
    kenh = bot.get_channel(bot.kenh_qa)
    if tin is not None:
        # Build can test gi lay theo plan tuan (dong cua dung version), chu trong tin build chi de nhan ma + version.
        tin = await asyncio.to_thread(plan_tuan.ap_plan, tin, out)
        # Build khong co dong trong plan tuan -> im lang, khong mo bai Forum, khong hoi Check / verify (user chot
        # 14/12/2026: "co trong plan dau ma cu bao"). QA tu gui build o qa-auto hoac go /check thi van chay.
        if tin.get("ngoai_plan") and not o_kenh_build:
            log.info("build ngoai plan tuan, bo qua: %s %s (%s)", tin["ma"], tin["version"], m.jump_url)
            return
    if tin is None:
        # Tin sai mau (chat nhac ma app, webhook khac) -> im lang: bao "khong doc duoc" cho moi tin nhu vay lam on
        # qa-auto (user chot 23/11/2026). Chi bao khi tin DUNG mau dev bao build ma khong doc ra ma app + version.
        # Webhook o kenh QA la thong bao cua chinh cac tool (audit, rc-check), khong phai tin bao build -> bo qua.
        if m.webhook_id and m.channel.id == bot.kenh_qa:
            return
        if build_ma_app.la_tin_bao_build(chu):
            await kenh.send(f"Bot không đọc được mã app + version (dạng `AIP922 v3.7.0 (30)`) "
                            f"trong tin báo build — QA xem giúp: {m.jump_url}")
        return
    # Dev hay bao CUNG build 2 lan cach nhau < 1 giay (2 tin AIP805 1.5.0 (18) 15/12/2026): khoa theo ma + version de tin
    # sau doi tin truoc luu xong roi moi xet -> thay "da hoi roi", khong hoi / bao lan 2.
    async with _khoa_build(tin):
        await _xu_ly_build(bot, m, tin, chu, kenh, out)


_KHOA: dict[tuple[str, str], asyncio.Lock] = {}


def _khoa_build(tin: dict) -> asyncio.Lock:
    return _KHOA.setdefault((str(tin.get("ma")), str(tin.get("version"))), asyncio.Lock())


def _gon(chu: str) -> str:
    return " ".join(chu.strip(" -•*\t").split()).casefold()


def chu_ngoai_scope(chu: str, tin: dict) -> str:
    """Tin build bo cac dong trung hang muc plan tuan (`theo_plan`) - de tim chu "fix" that su noi ve sua bug."""
    tach = str(tin.get("theo_plan") or "").replace(" · ", "\n").replace(" - ", "\n")
    scope = {_gon(c) for c in tach.splitlines()} - {""}
    return "\n".join(d for d in (chu or "").splitlines() if _gon(d) not in scope)


def co_ban_truoc(bot, tin: dict) -> bool:
    """Bot da nhan mot build khac cua cung ma app + cung X.Y.Z (so build khac) -> build nay la ban sua cua version do."""
    xyz = build_ma_app.VER_XYZ_RE.search(str(tin.get("version") or ""))
    return bool(xyz) and any(t.get("ma") == tin["ma"] and t.get("version") != tin["version"]
                             and (v := build_ma_app.VER_XYZ_RE.search(str(t.get("version") or "")))
                             and v.group(0) == xyz.group(0) for t in bot.q.tin.values())


async def _xu_ly_build(bot, m: discord.Message, tin: dict, chu: str, kenh, out: Path) -> None:
    cu = tin_da_hoi(bot, tin)
    # Chu "fix" nam trong dong scope plan tuan ("- Fix update app") la hang muc tinh nang, khong phai ban sua bug
    # (user 15/12/2026: AIP805 1.5.0 build dau bi bao "Bản fix"). Chi tinh khi "fix" o ngoai scope ("fix bug round 1"),
    # hoac version nay da co build truoc (day lai / tang so build).
    tin["ban_fix"] = build_ma_app.la_ban_fix(chu_ngoai_scope(chu, tin)) or (
        build_ma_app.la_ban_fix(chu) and bool(cu or co_ban_truoc(bot, tin)))
    if cu:
        # Giai doan chuyen kenh dev co the bao mot build o ca kenh chung lan kenh project.
        log.info("build da hoi roi: %s %s (%s)", tin["ma"], tin["version"], m.jump_url)
        # QA gui lai tin build de chay lai -> tro ve tin Check cu (build chi co luot verify thi khong co tin Check)
        if m.channel.id == bot.kenh_qa and any(t.get("loai_job") in (None, "check") for t in cu):
            await bot._hoi_lai(m, tin)
        elif bot_dev_day_lai.la_dev_day_lai(bot, m, cu):
            log.info("dev day lai cung version: %s %s (%s)", tin["ma"], tin["version"], m.jump_url)
            await bot_dev_day_lai.dev_day_lai(bot, tin, m.jump_url, kenh, out)
            # Dev day lai ban fix cung version + so build: plan dang "Fixing" cung ve "sẵn build" (user hoi 10/12/2026)
            if not tin.get("plan_thieu"):
                await danh_dau_san_build(bot, tin, kenh, out)
        return
    await hoi_build_moi(bot, tin, m.jump_url, kenh, out)
    if not tin.get("plan_thieu"):
        await danh_dau_san_build(bot, tin, kenh, out)


async def danh_dau_san_build(bot, tin: dict, kenh, out: Path) -> None:
    """Build khop dong plan tuan (dung ma + version) -> o Trang thai "Chưa có build" thanh "sẵn build" (user chot
    09/12/2026). Ghi duoc thi them 1 dong vao tin goc cua build; loi chi log, khong lam hong luong nhan build."""
    if not plan_tuan_san_build.bat():
        return
    import datetime as dt
    try:
        kq = await asyncio.to_thread(plan_tuan_san_build.ghi_san_build, tin["ma"], str(tin.get("version") or ""),
                                     dt.date.today(), out)
    except Exception as exc:      # noqa: BLE001
        log.warning("plan tuan san build %s %s: %s", tin["ma"], tin.get("version"), exc)
        return
    if kq is None:
        log.info("plan tuan %s %s: trang thai khong phai Chua co build, giu nguyen", tin["ma"], tin.get("version"))
        return
    log.info("plan tuan %s %s -> san build (%s dong %s)", tin["ma"], tin.get("version"), kq["tab"], kq["dong"])
    goc = max(tin_da_hoi(bot, tin), key=lambda t: int(t.get("msg_id") or 0), default=None)
    if goc and goc.get("msg_id"):
        await _canh_bao(bot, goc, kenh, plan_tuan_san_build.cau_bao(tin["ma"], tin.get("version", ""), kq))


def tin_da_hoi(bot, tin: dict) -> list[dict]:
    """Moi tin bot da luu (hoi Check / verify) cua cung ma app + version."""
    return [t for t in bot.q.tin.values() if t.get("ma") == tin["ma"] and t.get("version") == tin["version"]]


async def hoi_build_moi(bot, tin: dict, link_tin: str, kenh, out: Path) -> str:
    """Build bot chua tung hoi: tra package, gui tin hoi (nut Check) o kenh QA + xep verify bug Reviewing.
    Dung chung cho tin bao build va lenh /check. Tra cau tom tat cho nguoi go lenh."""
    pkg = await asyncio.to_thread(bot_cong_viec.package_cua, tin["ma"], out)
    goc = f" — {link_tin}" if link_tin else ""
    if not build_ma_app.co_viec(tin):
        # Build chuc nang / fix bug, khong apply SDK: khong hoi Check (chua co workflow, user chot 28/10/2026)
        # nhung VAN verify bug dev da keo Reviewing - build fix bug thuong khong ghi SDK (user chot 28/10/2026).
        if not bot.q.bao_lan_dau(f"{tin['ma']}|{tin['version']}"):   # quet lai tin lo sau restart: da bao roi
            return f"Build **{tin['ma']}** `{tin['version']}` không ghi SDK — đã báo trước đó."
        log.info("build khong apply SDK, chi verify bug Reviewing: %s %s", tin["ma"], tin["version"])
        # Van BAO QA moi build (user chot 05/11/2026): dev hay quen ghi SDK, QA tu kiem roi go /check kem SDK.
        # Forum bat: bao vao bai cua build (tao bai moi neu chua co) thay vi qa-auto (user hoi 30/11/2026: build
        # AIP929 1.0.1 (3) nhan xong ma khong thay trong Forum). Nho tin kem kenh_id -> luot verify gui cung bai.
        bao = await bot_forum.gui_goc(
            bot, {**tin, "loai_job": "verify"},
            f"🔔 **{tin['ma']}** `{tin['version']}` — tin build không ghi SDK nên bot chưa hỏi Check, "
            f"chỉ verify bug Reviewing.\nBuild có apply SDK thì gõ `/check {tin['ma']} {tin['version']} "
            f"<sdk>` (vd `3.6.1`, `3.7.0`, `next-gen`){goc}", kenh.send)
        if bot_forum.kenh_cua(bao):
            bot.q.nho_tin({**tin, "loai_job": "verify", "link_tin": link_tin, "msg_id": bao.id,
                           **({"package": pkg} if pkg else {}),
                           **bot_forum.kenh_cua(bao)})
        if not pkg:
            return f"Sheet Check thông số KT không có package của **{tin['ma']}**."
        await bot._xep_verify({**tin, "package": pkg, "loai_ban": build_ma_app.loai_ban(tin),
                               "link_tin": link_tin}, kenh)
        return f"Build không apply SDK → không hỏi Check, chỉ xếp verify bug Reviewing của **{tin['ma']}**."
    if not pkg:
        await kenh.send(f"Sheet Check thông số KT không có package của **{tin['ma']}**{goc}")
        return f"Sheet Check thông số KT không có package của **{tin['ma']}**."
    qa = await bot_forum.gui_goc(bot, tin, f"**{tin['ma']}** `{tin['version']}`…", kenh.send)
    c = {**tin, "package": pkg, "loai_ban": build_ma_app.loai_ban(tin), "link_tin": link_tin, "msg_id": qa.id,
         **bot_forum.kenh_cua(qa)}
    bot.q.nho_tin(c)
    await qa.edit(content=bot_cong_viec.tin_hoi(c), view=nut(*NUT_HOI, msg_id=qa.id))
    await bot._xep_verify(c, kenh)
    return f"Đã gửi tin hỏi Check: {qa.jump_url}"


async def hoi_lai(bot, m: discord.Message, tin: dict) -> None:
    """Build da hoi roi, QA gui lai tin build o kenh QA -> tin hoi MOI (nut Check) tra loi ngay duoi tin
    QA vua gui, bo phien cu. Truoc day bot bat lai nut o tin cu va gui link -> QA bi day len tin cu
    (user phan nan 29/10/2026). Tin cu giu nguyen (con menu log bug / ket qua). Dang cho/chay thi chi
    bao trang thai ngay duoi, khong tao luot trung. Dev bao trung o kenh khac thi van im (o noi goi)."""
    kq = await hoi_lai_build(bot, tin, m.jump_url, lambda chu: m.reply(chu, mention_author=False))
    # dang cho / dang chay: bao ngay duoi tin QA gui. Forum bat: tin hoi moi nam trong bai cua build -> tra link.
    if kq.startswith("Build") or bot_forum.bat(bot):
        await m.reply(kq, mention_author=False)


async def hoi_lai_build(bot, tin: dict, link_tin: str, gui, doi: dict | None = None) -> str:
    """Tao tin hoi MOI cho build da hoi (giu thong tin build cua lan hoi gan nhat). `gui(chu)` gui tin
    (tra loi duoi tin QA, hoac gui vao kenh QA khi go /check). Dang cho / dang chay thi khong tao luot trung.
    `doi`: truong build thay cho lan hoi cu (QA go /check kem SDK khac). Tra cau tom tat; cau bat dau bang
    "Build" la bao trang thai (chua tao tin nao)."""
    cung = [t for t in tin_da_hoi(bot, tin) if t.get("loai_job") in (None, "check")]   # bo verify / sub
    if any(bot.q.vi_tri(t["msg_id"]) is not None for t in cung):
        return f"Build **{tin['ma']}** `{tin['version']}` đang chờ / đang chạy — xong bot báo kết quả."
    c_cu = max(cung, key=lambda t: int(t["msg_id"]))   # snowflake tang dan -> lan hoi gan nhat
    qa = await bot_forum.gui_goc(bot, c_cu, f"**{c_cu['ma']}** `{c_cu['version']}`…", gui)
    c = {**{k: c_cu[k] for k in GIU_KHI_HOI_LAI if k in c_cu}, **(doi or {})}
    # Tin luu tu truoc 31/10/2026 con ghi "debug" -> tinh lai: gio moi build deu cai ban release.
    c.update(link_tin=link_tin, msg_id=qa.id, loai_ban=build_ma_app.loai_ban(c), **bot_forum.kenh_cua(qa))
    bot.q.nho_tin(c)
    await qa.edit(content=bot_cong_viec.tin_hoi(c), view=nut(*NUT_HOI, msg_id=qa.id))
    return f"Đã gửi tin hỏi Check mới: {qa.jump_url}"


async def xep_verify(bot, c: dict, kenh) -> None:
    """Tim bug bot da log cua app dang Reviewing -> xep luot verify tren build `c`."""
    # Mang toi Jira chap chon vai phut (VPN) -> im lang doi roi thu lai, chi bao QA khi het luot van loi
    # (user phan nan 30/10/2026: bao loi ket noi tieng Anh ngay lan dau, ma app khong co bug Reviewing nao).
    # Ban fix (tin build co chu "fix"): verify nhu QA bam nut Verify - lay ca bug chua Done ngoai Reviewing
    # (dev hay chua keo bug sang Reviewing) - va LUON bao ket qua, ke ca khong co bug, de QA biet bot da nhan.
    ban_fix = bool(c.get("ban_fix"))
    for lan in range(SO_LAN_JIRA):
        try:                             # loi verify khong duoc lam hong tin Check vua gui
            # Bot tu tim bug khi co build -> chi dang tin + nut, QA bam moi tai build (user chot 09/12/2026).
            tom_tat = await bot_job_verify.xep(bot, c, kenh, cho_duyet=True, **({"bam_tay": True} if ban_fix else {}))
            log.info("verify %s: %s", c["ma"], tom_tat)
            # Dev day lai cung version: khong co bug thi im - moi version chi bao 1 lan (user chot 09/12/2026).
            if ban_fix and "không có bug nào" in tom_tat and not c.get("day_lai"):
                link = f" — {c['link_tin']}" if c.get("link_tin") else ""
                await bot_forum.gui_goc(bot, {**c, "loai_job": "verify"},
                                        f"🔁 Bản fix **{c['ma']}** `{c['version']}` — {tom_tat} "
                                        f"Bug log tay thì QA verify tay.{link}", kenh.send)
            return
        except bot_jira_rest.JiraMatKetNoi as exc:
            log.warning("verify %s: Jira chua ket noi duoc (lan %d): %s", c["ma"], lan + 1, exc)
            if lan < SO_LAN_JIRA - 1:
                await asyncio.sleep(CHO_JIRA)
        except Exception as exc:         # noqa: BLE001
            log.exception("xep verify loi")
            await _canh_bao(bot, c, kenh, f"⚠️ Không kiểm được bug Reviewing của **{c['ma']}**: {exc}")
            return
    await _canh_bao(bot, c, kenh, f"⚠️ Chưa kiểm được bug Reviewing của **{c['ma']}** `{c['version']}`: Jira không "
                    f"kết nối được suốt {SO_LAN_JIRA * CHO_JIRA // 60} phút (VPN?). Kết nối lại thì bấm **Verify bug "
                    f"Jira** ở tin Check, build không có tin Check thì gửi lại tin build để bot kiểm lại.")


async def _canh_bao(bot, c: dict, kenh, dong: str) -> None:
    """Build da co tin goc (tin hoi Check) -> them dong canh bao vao tin do; chua co tin goc moi gui tin moi."""
    if c.get("msg_id"):
        try:
            qa = await bot._tin_qa(int(c["msg_id"]))
            await qa.edit(content=tin_goc.noi(qa.content, dong))
            return
        except discord.HTTPException as exc:
            log.warning("khong sua duoc tin goc de canh bao: %s", exc)
    await kenh.send(dong[:2000])
