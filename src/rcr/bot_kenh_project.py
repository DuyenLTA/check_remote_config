"""Bao dev o kenh rieng cua project (tin bug vua log Jira, bug verify van FAIL).

Kenh project nam cung server voi kenh build cua dev, ten bat dau bang ma app viet thuong
(`aip920-ai-english-official-group`). Tag dev theo NGUOI DUOC GIAO (assignee Jira) cua cac bug trong tin
(user chot 29/10/2026: tag ca 2 dev khong on): bang `DISCORD_DEV_THEO_ASSIGNEE` = `ten:discord_id;...`
(ten hien thi hoac login Jira, khong phan biet dau / hoa thuong) - nam o cau hinh may vi repo public.
Bug chua giao cho dev trong bang (round dau, Jira tu gan nguoi mac dinh) -> tag dev da gui tin build, tim
theo ten Discord nguoi gui ('TrungHD', 'DungNT2' co trong bang - user chot 30/10/2026). Webhook / QA gui lai
tin build / Jira loi -> tag `DISCORD_DEV_IDS` nhu truoc.
Khong tim duoc kenh / bot khong co quyen gui (kenh Publishing) -> dang o kenh QA kem noi dung de QA chuyen tay.
"""

from __future__ import annotations

import asyncio
import logging
import re
import unicodedata

import discord

from . import bot_jira_rest as jira
from . import build_ma_app
from . import bot_tin_goc as tin_goc
from .cau_hinh_bot import env

log = logging.getLogger("rcr-bot")
LINK_RE = re.compile(r"/channels/(\d+)/(\d+)(?:/(\d+))?")


def dev_ids(gia_tri: str) -> list[int]:
    return [int(x) for x in (gia_tri or "").split(",") if x.strip().isdigit()]


def _chuan(ten: str) -> str:
    """'Nguyễn Tấn Dũng' -> 'nguyen tan dung' de so khop ten assignee."""
    s = unicodedata.normalize("NFD", ten or "").replace("đ", "d").replace("Đ", "D")
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").casefold().split())


def bang_dev(gia_tri: str) -> dict[str, int]:
    """`DISCORD_DEV_THEO_ASSIGNEE` ('Nguyễn Tấn Dũng:7847...;dungnt2:7847...') -> {ten chuan: discord id}."""
    ra = {}
    for phan in (gia_tri or "").split(";"):
        ten, _, i = phan.rpartition(":")
        if ten.strip() and i.strip().isdigit():
            ra[_chuan(ten)] = int(i)
    return ra


def la_bot_dev(i: int) -> bool:
    """Bot Assistant cua dev (id co trong bang tag dev) - tin build no gui van phai doc."""
    return i in bang_dev(env("DISCORD_DEV_THEO_ASSIGNEE")).values()


def ten_dev_theo_ten(ten: str, bang: dict[str, int]) -> str | None:
    """Ten nguoi gui tin build ('trrung3894 TrungHD', 'DungNT2-Assistant') chua ten dev trong bang
    ('trunghd', 'dungnt2') -> ten do (cung la login Jira cua dev)."""
    s = _chuan(ten)
    return next((t for t in bang if t in s), None)


def dev_theo_ten(ten: str, bang: dict[str, int]) -> int | None:
    t = ten_dev_theo_ten(ten, bang)
    return bang[t] if t else None


def dev_theo_assignee(assignee: dict[str, list[str]], keys: list[str], bang: dict[str, int],
                      mac_dinh: list[int], gui_build: int | None = None) -> list[int]:
    """Discord id can tag cho cac bug `keys`. Biet dev gui build -> CHI tag Assistant cua dev do (user chot
    18/11/2026: tag ca 2 bot thi ca 2 cung vao fix mot bug). Khong biet ai gui (webhook / QA gui lai) -> tag dev
    duoc giao bug; khong bug nao giao dev trong bang moi tag `mac_dinh`."""
    if gui_build:
        return [gui_build]
    ra = []
    for k in keys:
        i = next((bang[_chuan(t)] for t in assignee.get(k, []) if _chuan(t) in bang), None)
        if i is not None and i not in ra:
            ra.append(i)
    return ra or list(mac_dinh)


def link_tin_cung_build(bot, c: dict, cung_version: bool = True) -> str:
    """Tin do QA tao bang /check (ke ca /check tinh_nang) khong co `link_tin` -> lay link tin build cua dev moi nhat
    CUNG ma app + version trong hang doi. Thieu buoc nay bot tag ca `DISCORD_DEV_IDS` thay vi nguoi gui build
    (AIP918-147 12/11/2026: tin /check rong link, bug log xong tag 2 dev mac dinh)."""
    tin = getattr(getattr(bot, "q", None), "tin", None) or {}
    cung = [t for t in tin.values() if t.get("link_tin") and t.get("ma") == c.get("ma")
            and (not cung_version or str(t.get("version") or "").strip() == str(c.get("version") or "").strip())]
    return max(cung, key=lambda t: int(t.get("msg_id") or 0))["link_tin"] if cung else ""


async def _ten_gui_build(bot, c: dict, bang: dict[str, int], cung_version: bool = True) -> str | None:
    """Dev (hoac bot Assistant cua dev) gui tin build -> ten dev trong bang ('trunghd'); webhook
    'Build Notification' hay QA gui lai tin -> None. Doc tin loi cung None (van bao dev, tag nhu cu).
    `cung_version=False`: chap nhan tin build cua version khac cung app (dev phu trach app it khi doi)."""
    m = LINK_RE.search(c.get("link_tin") or link_tin_cung_build(bot, c, cung_version))
    if not bang:
        return None
    if not m or not m.group(3):          # /check khong co link tin build -> tim tin build trong kenh project
        return await _ten_gui_trong_kenh_project(bot, c, bang, cung_version=cung_version)
    try:
        kenh = bot.get_channel(int(m.group(2))) or await bot.fetch_channel(int(m.group(2)))
        tin = await kenh.fetch_message(int(m.group(3)))
    except Exception as exc:                 # noqa: BLE001 - khong doc duoc tin build khong duoc chan bao dev
        log.warning("khong doc duoc tin build %s: %s", c.get("link_tin"), exc)
        return None
    a = tin.author
    return ten_dev_theo_ten(" ".join(filter(None, (a.name, getattr(a, "global_name", None),
                                                   getattr(a, "nick", None)))), bang)


async def _ten_gui_trong_kenh_project(bot, c: dict, bang: dict[str, int], so_tin: int = 200,
                                      cung_version: bool = True) -> str | None:
    """Tin build moi nhat cung ma app + version trong kenh project, do dev trong bang gui -> ten dev do.
    Luot tao bang /check (khong link tin build) truoc day tag ca 2 dev du DungNT2-Assistant da gui tin build
    AIP919 2.1.0 (18) o `aip919-geniai` (18/11, bao dev 23/11/2026)."""
    ma, ver = str(c.get("ma") or "").upper(), str(c.get("version") or "").strip()
    if not ma or (cung_version and not ver):
        return None
    try:
        kenh = await _kenh_project(bot, c)
        if kenh is None:
            return None
        async for tin in kenh.history(limit=so_tin):
            a = tin.author
            ten = ten_dev_theo_ten(" ".join(filter(None, (a.name, getattr(a, "global_name", None),
                                                          getattr(a, "nick", None)))), bang)
            b = build_ma_app.tach(tin.content or "") if ten else None
            if b and str(b.get("ma") or "").upper() == ma and (
                    not cung_version or str(b.get("version") or "").strip() == ver):
                return ten
    except Exception as exc:                 # noqa: BLE001 - khong doc duoc kenh khong duoc chan bao dev
        log.warning("khong tim duoc tin build %s %s trong kenh project: %s", ma, ver, exc)
    return None


async def login_jira_gui_build(bot, c: dict) -> str | None:
    """Login Jira cua dev gui build ('dungnt2') de gan assignee khi log bug (user chot 30/10/2026: khong de
    Jira tu gan nguoi mac dinh cua project). Ten trong bang co dau cach la ho ten, khong phai login -> bo qua.
    Khong ra nguoi gui dung version -> nguoi gui build gan nhat cua CUNG app -> `JIRA_ASSIGNEE_MAC_DINH`; khong de
    rong vi Jira se tu gan nguoi mac dinh cua project (Bui Dinh Quan: AIP919-81, AIP916, AIP927, AIP935 - user
    chot 07/12/2026)."""
    bang = bang_dev(env("DISCORD_DEV_THEO_ASSIGNEE"))
    for cung_version in (True, False):
        t = await _ten_gui_build(bot, c, bang, cung_version)
        if t and " " not in t:
            return t
    return (env("JIRA_ASSIGNEE_MAC_DINH") or "").strip() or None


async def ids_can_tag(bot, keys: list[str], c: dict | None = None) -> list[int]:
    mac_dinh = dev_ids(getattr(bot, "dev_ids", ""))
    bang = bang_dev(env("DISCORD_DEV_THEO_ASSIGNEE"))
    t = await _ten_gui_build(bot, c or {}, bang)
    gui_build = bang[t] if t else None
    du_phong = [gui_build] if gui_build else mac_dinh
    if gui_build or not keys or not bang or not jira.bat(getattr(bot, "jira_url", ""), getattr(bot, "jira_token", "")):
        return du_phong
    try:
        a = await asyncio.to_thread(jira.assignee, bot.jira_url, bot.jira_token, keys)
    except jira.JiraLoi as exc:               # Jira loi: van bao dev, tag nhu cu
        log.warning("khong doc duoc assignee %s: %s", keys, exc)
        return du_phong
    return dev_theo_assignee(a, keys, bang, mac_dinh, gui_build)


def chon_kenh(kenh: list, ma: str, co_quyen) -> object | None:
    """Kenh text dau tien ten `<ma>-...` ma bot gui duoc (ma khop nguyen, `aip92` khong an `aip920-`)."""
    dau = f"{ma.lower()}-"
    return next((k for k in kenh if k.name.startswith(dau) and co_quyen(k)), None)


async def _kenh_project(bot, c: dict):
    """Uu tien server chua tin build; khong co thi tim o cac server khac bot dang o. QA hay gui lai
    tin build o kenh QA (server test, khong co kenh project) - luot AIP922 28/10/2026 hong vi vay."""
    m = LINK_RE.search(c.get("link_tin") or "")
    g_tin = bot.get_guild(int(m.group(1))) if m else None
    cac_server = [g_tin] if g_tin is not None else []
    cac_server += [g for g in getattr(bot, "guilds", None) or [] if g is not g_tin]
    for g in cac_server:
        def co_quyen(k, g=g) -> bool:
            p = k.permissions_for(g.me)
            return p.view_channel and p.send_messages

        kenh = chon_kenh(sorted(g.text_channels, key=lambda k: k.position), c.get("ma", ""), co_quyen)
        if kenh is not None:
            return kenh
    return None


async def bao(bot, c: dict, tin: str, tin_qa, keys: list[str] = ()):
    """Gui `tin` o kenh project cua `c['ma']`, tag dev theo assignee cua bug `keys`; that bai thi tra loi duoi
    `tin_qa` (embed tren tin goc). Tra kenh da gui (None khi phai bao o kenh QA)."""
    try:
        ids = await ids_can_tag(bot, list(keys), c)
        tag = " ".join(f"<@{i}>" for i in ids)
        noi_dung = f"{tag}\n{tin}" if tag else tin
        kenh = await _kenh_project(bot, c)
        if kenh is not None:
            await kenh.send(noi_dung[:2000], allowed_mentions=discord.AllowedMentions(
                users=[discord.Object(i) for i in ids], roles=False, everyone=False))
            return kenh
        ly_do = f"không thấy kênh `{c.get('ma', '').lower()}-…` bot gửi được"
    except Exception as exc:             # noqa: BLE001 - bao dev hong khong duoc lam mat ket qua Jira
        log.warning("khong bao duoc dev o kenh project: %s", exc)
        ly_do = str(exc)
    # Dat len tin goc (embed "Tin cho dev"), khong tra loi tin moi (bot_tin_goc).
    await tin_qa.edit(embeds=tin_goc.thay(tin_qa, tin_goc.embed(
        tin_goc.TIN_DEV, f"⚠️ Không báo được dev ({ly_do}) — gửi tin này cho dev:\n{tin}", 0xED4245)))
