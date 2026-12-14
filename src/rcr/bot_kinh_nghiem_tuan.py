"""Thu Hai 08:00 (gio may bot chinh): gom tin hieu 7 ngay -> Claude soat -> tin tong ket + thread de xuat o qa-auto.

Moi tuan chay dung 1 lan, ke ca khi bot restart: `lan_cuoi` ghi sau khi dang xong. Loi Discord -> khong ghi `lan_cuoi`,
10 phut sau thu lai; ket qua Claude cache theo tuan nen lan thu lai khong goi Claude lan 2, va de xuat da dang
(co trong so) khong dang trung. Loi cua job tuan khong bao gio giet bot.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import discord

from . import bot_nut_kinh_nghiem, bot_tin_goc, kinh_nghiem_claude, kinh_nghiem_trang_thai as tt
from .cau_hinh_bot import env
from .tin_hieu_so_do_tuan import NGAY_GIAY, bang, chia_tuan
from .tin_hieu_tong_hop import doc_co_hong, gom_mau

log = logging.getLogger("rcr-bot")
THU_HAI = 0
GIO_CHAY = 8
CHAY_BU_DEN = 2          # bot tat dung Thu Hai -> chay bu den het Thu Tu
CHU_KY = 600
MENU_MO_GIO = 24
REPO = Path(__file__).resolve().parents[2]


def bat() -> bool:
    return (env("RCR_KINH_NGHIEM_TUAN") or "1").strip().lower() not in ("0", "false", "off", "no")


def thu_hai_cua(ngay: date) -> date:
    return ngay - timedelta(days=ngay.weekday())


def toi_luot(bay_gio: datetime, lan_cuoi: str) -> bool:
    """Tu Thu Hai 08:00 den het Thu Tu cua tuan nay, neu chua chay trong tuan (lan_cuoi truoc Thu Hai nay)."""
    if bay_gio.weekday() > CHAY_BU_DEN or (bay_gio.weekday() == THU_HAI and bay_gio.hour < GIO_CHAY):
        return False
    return lan_cuoi < thu_hai_cua(bay_gio.date()).isoformat()


def _menu_mo(tin: dict, now: float) -> int:
    return sum(1 for c in tin.values() if c.get("bugs") and c.get("jira") is None and c.get("luc_menu")
               and now - c["luc_menu"] >= MENU_MO_GIO * 3600)


def _ket_qua_claude(bot, ngay: str, mau: list[dict], now: float) -> dict:
    """Cache theo tuan: lan thu lai sau loi Discord khong goi Claude lan 2."""
    f = Path(bot.out) / tt.THU_MUC / f"tuan-{ngay}.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    kq = kinh_nghiem_claude.soat(mau, REPO, Path(bot.out), bot.bi_mat(), now) if mau \
        else {"de_xuat": [], "loi": ""}
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(kq, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return kq


def _embed_de_xuat(d: dict, da_lam: float | None, so_lan: int) -> discord.Embed:
    dong = [f"**Vấn đề:** {d['van_de']}", f"**Đề xuất sửa:** {d['de_xuat_sua']}",
            f"**Loại:** {d['loai']} · **Bằng chứng:** {', '.join(d['bang_chung'])}"]
    if d.get("file_lien_quan"):
        dong.append("**File:** " + ", ".join(f"`{f}`" for f in d["file_lien_quan"]))
    for v in d.get("vi_du", [])[:3]:
        dong.append(f"- {v.get('ma', '')} {v.get('version', '')} {v.get('case', '')}".rstrip())
    if da_lam:
        dong.append(f"⚠️ Đã làm ngày {time.strftime('%d/%m', time.localtime(da_lam))} mà vẫn lặp {so_lan} lần.")
    return bot_tin_goc.embed(d["id"], "\n".join(dong))


async def _kenh_de_xuat(bot, kenh, tt_data: dict, ngay: str, so_do_bang: str, loi: str, so_de_xuat: int, menu: int):
    """Tin tong ket (1 lan / tuan) + thread. Da dang roi (lan thu lai) thi lay lai thread cu."""
    cu = tt_data["tom_tat"]
    if cu.get("ngay") == ngay and cu.get("thread_id"):
        return bot.get_channel(cu["thread_id"]) or await bot.fetch_channel(cu["thread_id"])
    chu = " ".join(f"<@{u}>" for u in sorted(bot.duyet))
    mo_ta = f"```\n{so_do_bang}\n```\nMenu bug mở > {MENU_MO_GIO}h chưa duyệt: **{menu}** · Đề xuất mới: **{so_de_xuat}**"
    if loi:
        mo_ta += f"\n⚠️ Phần Claude soát lỗi: {loi}"
    msg = await kenh.send(f"🧠 {chu} Rút kinh nghiệm tuần".strip(), embed=bot_tin_goc.embed("Số đo tuần", mo_ta),
                          allowed_mentions=discord.AllowedMentions(users=True))
    kenh_dich = kenh
    if so_de_xuat:
        try:
            kenh_dich = await msg.create_thread(name=f"🧠 Rút kinh nghiệm tuần {date.fromisoformat(ngay):%d/%m}",
                                                auto_archive_duration=10080)
        except discord.HTTPException as e:
            log.warning("khong tao duoc thread rut kinh nghiem (%s), dang thang qa-auto", e)
    tt_data["tom_tat"] = {"ngay": ngay, "msg_id": msg.id, "thread_id": kenh_dich.id}
    tt.luu(Path(bot.out), tt_data)
    return kenh_dich


async def chay_tuan(bot, bay_gio: datetime | None = None) -> int:
    """Mot lan chay tron ven. Tra so de xuat da dang. Loi Discord thi nem ra (vong lap bat, thu lai sau)."""
    bay_gio = bay_gio or datetime.now()
    now, out = bay_gio.timestamp(), Path(bot.out)
    ngay = thu_hai_cua(bay_gio.date()).isoformat()
    dong, _ = doc_co_hong(out, now - 2 * 7 * NGAY_GIAY, now)
    nay, truoc = chia_tuan(dong, now)
    menu = _menu_mo(bot.q.tin, now)
    mau = gom_mau(nay)
    kq = await asyncio.to_thread(_ket_qua_claude, bot, ngay, mau, now)
    du_lieu = tt.doc(out)
    theo_id = {m["id"]: m for m in mau}
    moi = [d for d in kq.get("de_xuat", []) if d["id"] in du_lieu["de_xuat"]
           or not tt.bi_chan(du_lieu, d["dau_van_tay"], now)]
    kenh = await bot._kenh_qa()
    dich = await _kenh_de_xuat(bot, kenh, du_lieu, ngay, bang(nay, truoc, menu), kq.get("loi", ""), len(moi), menu)
    for d in moi:
        if d["id"] in du_lieu["de_xuat"]:                 # da dang o lan chay dang do
            continue
        so_lan = sum(theo_id[i]["so_lan"] for i in d["bang_chung"] if i in theo_id)
        msg = await dich.send(embed=_embed_de_xuat(d, tt.lan_da_lam_gan_nhat(du_lieu, d["dau_van_tay"]), so_lan),
                              view=bot_nut_kinh_nghiem.view(d["id"]))
        du_lieu["de_xuat"][d["id"]] = {**d, "trang_thai": "cho", "luc": now, "kenh_id": dich.id, "msg_id": msg.id}
        tt.luu(out, du_lieu)
    du_lieu["lan_cuoi"] = bay_gio.date().isoformat()
    tt.luu(out, du_lieu)
    return len(moi)


async def vong_lap(bot) -> None:
    await bot.wait_until_ready()
    while not bot.is_closed():
        try:
            bay_gio = datetime.now()
            if bat() and toi_luot(bay_gio, tt.doc(Path(bot.out))["lan_cuoi"]):
                log.info("rut kinh nghiem tuan: dang %d de xuat", await chay_tuan(bot, bay_gio))
        except Exception as exc:              # noqa: BLE001 - loi Discord / Claude / file khong giet vong lap, 10 phut thu lai
            log.warning("rut kinh nghiem tuan loi: %s", exc)
        await asyncio.sleep(CHU_KY)
