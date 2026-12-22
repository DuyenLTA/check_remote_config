"""Dev bao lai CUNG ma app + version (build lai ma khong tang so version) -> bot coi la build moi.

User chot 09/12/2026 (AIP886 dev build lien tuc): moi version chi BAO 1 LAN. Dev day lai cung version thi khong gui
tin moi, khong ping - chi them dong "🔁 Dev đẩy lại lần N" vao tin goc. Chi ping lai khi QA phai lam gi do: luot dang
cho / chay tren ban cu, hoac luot da chay xong (can quyet chay lai ban moi). Ban fix co bug can verify thi tin verify
(co nut) van gui nhu cu; khong co bug nao thi im.

Tach khoi `bot_nhan_build` (nhan tin build). Ham cua `bot_nhan_build` goi qua `nb.` luc chay (import vong).
"""

from __future__ import annotations

import datetime as dt
import logging
import re
from pathlib import Path

import discord

from . import bot_kenh_project, build_ma_app
from . import bot_tin_goc as tin_goc
from .bot_giao_dien import noi_dung

log = logging.getLogger("rcr-bot")
TRUONG_BUILD = ("next_gen", "tutorial", "sdk", "tinh_nang", "theo_plan", "plan_thieu")


def _nb():
    from . import bot_nhan_build
    return bot_nhan_build


# Dev dang CUNG mot tin build sang nhieu kenh gan nhu cung luc -> khong phai ban moi. Truoc 09/12/2026 nhan biet
# bang moc 15 phut sau lan hoi gan nhat, nen dev build lai THAT trong 15 phut bi lo (user chot: khong bao gio lo
# build) -> gio so NOI DUNG tin (bo tag nguoi / kenh, khoang trang) voi cac tin build da xu ly cua build nay.
LINK_TIN_RE = re.compile(r"/channels/\d+/(\d+)/(\d+)")
TAG_RE = re.compile(r"<(?:@[!&]?|#)\d+>")


def _ms(snowflake) -> int:
    """Moc thoi gian (ms, lech goc co dinh) cua snowflake Discord - chi dung de so hai tin voi nhau."""
    return int(snowflake) >> 22


def chuan_noi_dung(chu: str) -> str:
    """Noi dung tin build de so trung: bo tag nguoi / role / kenh (moi kenh tag nguoi khac nhau), gop khoang trang."""
    return " ".join(TAG_RE.sub(" ", chu or "").split()).lower()


def la_dev_day_lai(bot, m: discord.Message, cu: list[dict]) -> bool:
    """Tin bao build MOI cua dev (webhook / bot Assistant cua dev) trung ma + version voi build da hoi: dev build
    lai ma khong tang so version. Khong tinh: tin da xu ly (link trung `link_tin`), tin cu hon lan hoi gan nhat
    (quet lai tin lo moi lan reconnect phat lai tin cu; build hoi qua /check luu link rong), tin khong phai bao build
    (dev Assistant tra loi "da fix tren v3.9.0 (32)"). Tin dang cheo kenh (cung noi dung) loc o `dang_cheo_kenh`."""
    if not (m.webhook_id or bot_kenh_project.la_bot_dev(m.author.id)):
        return False
    if "build" not in noi_dung(m).lower() or m.jump_url in {t.get("link_tin") for t in cu}:
        return False
    return _ms(m.id) > _ms(max(int(t["msg_id"]) for t in cu))


async def _noi_dung_link(bot, link: str) -> str | None:
    """Noi dung tin Discord theo link; khong doc duoc (tin xoa, mat quyen) -> None."""
    k = LINK_TIN_RE.search(link or "")
    if not k:
        return None
    try:
        kenh = bot.get_channel(int(k.group(1))) or await bot.fetch_channel(int(k.group(1)))
        return noi_dung(await kenh.fetch_message(int(k.group(2))))
    except Exception:                    # noqa: BLE001 - khong doc duoc thi coi nhu khong trung (khong lo build)
        return None


async def dang_cheo_kenh(bot, m: discord.Message, cu: list[dict]) -> bool:
    """True khi tin `m` cung noi dung voi mot tin build da xu ly cua build nay (dev dang cheo kenh). Khong doc duoc
    tin cu thi tra False: thua mot tin hoi Check con hon lo build."""
    moi = chuan_noi_dung(noi_dung(m))
    for link in {t.get("link_tin") for t in cu if t.get("link_tin")}:
        cu_chu = await _noi_dung_link(bot, link)
        if cu_chu is not None and chuan_noi_dung(cu_chu) == moi:
            return True
    return False


async def _ping(bot, c: dict, chu: str) -> None:
    """Reply 1 dong tag QA duoi tin goc `c` (sua tin khong ping ai). Loi chi log."""
    try:
        await tin_goc.ping_xong(bot, await bot._tin_qa(int(c["msg_id"])), chu)
    except (AttributeError, discord.HTTPException) as exc:
        log.warning("khong ping duoc tin goc %s: %s", c.get("msg_id"), exc)


def _lan_day(c: dict) -> int:
    """Dem so lan dev day lai vao tin goc `c` (luu trong tin cua hang doi)."""
    c["so_lan_day"] = int(c.get("so_lan_day") or 0) + 1
    return c["so_lan_day"]


async def dev_day_lai(bot, tin: dict, link_tin: str, kenh, out: Path) -> None:
    """Dev day lai CUNG version (build moi that, vd AIP922 3.9.0 (32) ngay 11/11/2026 them TikTok config + ads-core
    2.0.1). Moi tin dev chi xu ly mot lan (`bao_lan_dau`): reconnect khong bao lap.
    - Chua co tin Check (lan dau khong ghi SDK) ma lan nay co -> hoi Check nhu build moi.
    - Tin Check CHUA bam: sua tin do (link + SDK theo tin moi), them dong "Dev đẩy lại lần N", khong ping.
    - Luot dang cho / chay: hoi Check ban moi ngay (xep sau luot cu) + ping; khong chi ghi dong vao tin cu.
    - Luot da chay xong: tin hoi Check moi trong bai cua build + ping.
    Lan nao cung xep verify bug (ban fix); khong co bug thi im (`day_lai`)."""
    nb = _nb()
    if not bot.q.bao_lan_dau(f"day_lai|{link_tin}"):
        return
    check = [t for t in nb.tin_da_hoi(bot, tin) if t.get("loai_job") in (None, "check")]
    gio = dt.datetime.now().strftime("%H:%M %d/%m")
    if not check:
        if build_ma_app.co_viec(tin):
            await nb.hoi_build_moi(bot, tin, link_tin, kenh, out)    # hoi Check + xep verify
            return
    else:
        doi = {k: tin[k] for k in TRUONG_BUILD if k in tin} if build_ma_app.co_viec(tin) else {}
        dang = next((t for t in check if bot.q.vi_tri(t["msg_id"]) is not None), None)
        cuoi = max(check, key=lambda t: int(t["msg_id"]))
        if dang is not None:
            # Luot ban truoc dang cho / chay van hoi Check ban moi ngay (user chot 09/12/2026: khong bao gio lo build).
            # Chi ghi dong vao tin goc cua luot cu thi bi ghi de khi luot xong / bam Dung -> ban moi bi lo (AIP882 11:22).
            await nb.hoi_lai_build(bot, tin, link_tin, kenh.send, doi or None, ban_moi=True)
            moi = max(nb.tin_da_hoi(bot, tin), key=lambda t: int(t["msg_id"]))
            await _ping(bot, moi, f"🔁 **{tin['ma']}** `{tin['version']}` dev đẩy lại lúc lượt trước đang chờ / chạy "
                                  "— bấm Check ở tin này thì lượt bản mới xếp ngay sau.")
        elif not cuoi.get("da_bam"):
            # Chua ai bam Check: bam la cai ban moi nhat tu App Tester -> chi can doi link / SDK cua tin goc.
            cuoi.update(link_tin=link_tin, **doi)
            n = _lan_day(cuoi)
            bot.q.nho_tin(cuoi)
            await nb._canh_bao(bot, cuoi, kenh, f"🔁 Dev đẩy lại `{tin['version']}` lần {n} lúc {gio} — bấm Check "
                                                f"là cài bản mới nhất: {link_tin}")
        else:
            kq = await nb.hoi_lai_build(bot, tin, link_tin, kenh.send, doi or None)
            moi = max(nb.tin_da_hoi(bot, tin), key=lambda t: int(t["msg_id"]))
            if not kq.startswith("Build"):
                await _ping(bot, moi, f"🔁 **{tin['ma']}** `{tin['version']}` dev đẩy lại sau khi lượt trước đã "
                                      "chạy xong — bấm Check nếu cần chạy lại bản mới.")
    moi = max(nb.tin_da_hoi(bot, tin), key=lambda t: int(t["msg_id"]))
    # Dev day lai cung version da co ban truoc = ban fix bug, ke ca tin khong ghi chu "fix" (user chot 30/11/2026).
    await bot._xep_verify({**moi, "link_tin": link_tin, "ban_fix": True, "day_lai": True}, kenh)
