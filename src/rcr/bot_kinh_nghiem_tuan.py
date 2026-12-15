"""Thu Hai 08:00 (gio may bot chinh): gom tin hieu 7 ngay -> Claude soat -> tin tong ket + thread de xuat o qa-auto.

Moi tuan chay dung 1 lan, ke ca khi bot restart: `lan_cuoi` ghi sau khi dang xong. Loi Discord -> khong ghi `lan_cuoi`,
10 phut sau thu lai; ket qua Claude cache theo tuan nen lan thu lai khong goi Claude lan 2, va de xuat da dang
(co trong so) khong dang trung. Loi cua job tuan khong bao gio giet bot.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, time as gio_trong_ngay, timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import discord

from . import bot_nhac_menu_bug, bot_nut_kinh_nghiem, bot_tin_goc, kinh_nghiem_claude, kinh_nghiem_trang_thai as tt
from .cau_hinh_bot import env
from .tin_hieu_so_do_tuan import NGAY_GIAY, chia_tuan, tom_tat
from .tin_hieu_tong_hop import doc_co_hong, gom_mau

log = logging.getLogger("rcr-bot")
THU_HAI = 0
GIO_CHAY = 8
CHAY_BU_DEN = 2          # bot tat dung Thu Hai -> chay bu den het Thu Tu
CHU_KY = 600
REPO = Path(__file__).resolve().parents[2]


def _mui_gio() -> tzinfo:
    """Lich tuan tinh theo gio Viet Nam, khong theo mui gio may (may Ubuntu co the de UTC). May thieu tzdata
    (Windows khong cai goi tzdata) thi dung +7 co dinh: Viet Nam khong co gio mua he nen hai cach nhu nhau."""
    try:
        return ZoneInfo("Asia/Ho_Chi_Minh")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=7))


MUI_GIO = _mui_gio()


def bay_gio_vn() -> datetime:
    return datetime.now(MUI_GIO)


def _vn(bay_gio: datetime) -> datetime:
    """Gio chua co mui gio duoc hieu la gio Viet Nam; gio co mui gio thi doi sang VN."""
    return bay_gio.replace(tzinfo=MUI_GIO) if bay_gio.tzinfo is None else bay_gio.astimezone(MUI_GIO)


def moc_chay_tuan(bay_gio: datetime) -> datetime:
    """Thu Hai 08:00 cua tuan chua `bay_gio`. Cua so so lieu neo vao moc nay de chay bu Thu Ba / Thu Tu khong
    truot cua so (luon la 7 ngay truoc Thu Hai 08:00 ma lich hen)."""
    return datetime.combine(thu_hai_cua(_vn(bay_gio).date()), gio_trong_ngay(GIO_CHAY), tzinfo=MUI_GIO)


def bat() -> bool:
    return (env("RCR_KINH_NGHIEM_TUAN") or "1").strip().lower() not in ("0", "false", "off", "no")


def thu_hai_cua(ngay: date) -> date:
    return ngay - timedelta(days=ngay.weekday())


def toi_luot(bay_gio: datetime, lan_cuoi: str) -> bool:
    """Tu Thu Hai 08:00 den het Thu Tu cua tuan nay, neu chua chay trong tuan (lan_cuoi truoc Thu Hai nay)."""
    bay_gio = _vn(bay_gio)
    if bay_gio.weekday() > CHAY_BU_DEN or (bay_gio.weekday() == THU_HAI and bay_gio.hour < GIO_CHAY):
        return False
    return lan_cuoi < thu_hai_cua(bay_gio.date()).isoformat()


def _gio_menu_mo() -> float:
    """Cung nguong voi tin nhac DM (RCR_NHAC_MENU_BUG_GIO); 0 = tat nhac thi so tuan van dung nguong mac dinh."""
    return bot_nhac_menu_bug.gio() or float(bot_nhac_menu_bug.GIO_MAC_DINH)


def _menu_mo(tin: dict, now: float, so_gio: float) -> int:
    return sum(1 for c in tin.values() if c.get("bugs") and c.get("jira") is None and c.get("luc_menu")
               and now - c["luc_menu"] >= so_gio * 3600)


def _ket_qua_claude(bot, ngay: str, mau: list[dict], now: float) -> dict:
    """Cache theo tuan: lan thu lai sau loi Discord khong goi Claude lan 2."""
    f = Path(bot.out) / tt.THU_MUC / f"tuan-{ngay}.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    kq = kinh_nghiem_claude.soat(mau, REPO, Path(bot.out), bot.bi_mat(), now) if mau \
        else {"de_xuat": [], "loi": ""}
    if kq.get("loi"):                  # quota / dang nhap / timeout la loi tam thoi: thu lai nhip sau, khong cache
        return kq
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(kq, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return kq


# Ten loai de nguoi doc hieu (ma noi bo luat_cham / M01... khong co nghia voi QA - user 15/12/2026)
TEN_LOAI = {"luat_cham": "Luật chấm PASS/FAIL", "trinh_lai": "Cách bot lái app", "nguong": "Ngưỡng thời gian / số lần",
            "khac": "Khác"}


def _embed_de_xuat(d: dict, da_lam: float | None, so_lan: int, stt: int = 0) -> discord.Embed:
    dong = [f"**Vấn đề:** {d['van_de']}", f"**Sửa gì:** {d['de_xuat_sua']}",
            f"**Phần bị ảnh hưởng:** {TEN_LOAI.get(d['loai'], d['loai'])} · **Lặp lại:** {so_lan} lần trong tuần"]
    vi_du = [f"{v.get('ma', '')} {v.get('version', '')} {v.get('case', '')}".strip() for v in d.get("vi_du", [])[:3]]
    if vi_du:
        dong.append("**Gặp ở:** " + "; ".join(v for v in vi_du if v))
    if d.get("file_lien_quan"):
        dong.append("**File code:** " + ", ".join(f"`{f}`" for f in d["file_lien_quan"]))
    if da_lam:
        dong.append(f"⚠️ Đã sửa ngày {datetime.fromtimestamp(da_lam, MUI_GIO):%d/%m} mà vẫn lặp {so_lan} lần.")
    dong.append("*Đồng ý* = cho phiên Claude trên laptop sửa code theo đề xuất này · *Bỏ* = không làm.")
    tieu_de = f"Đề xuất {stt}" if stt else "Đề xuất"
    return bot_tin_goc.embed(f"{tieu_de} · mã {d['id']}", "\n".join(dong))


async def _kenh_de_xuat(bot, kenh, tt_data: dict, ngay: str, mo_ta: str, so_de_xuat: int):
    """Tin tong ket (1 lan / tuan) + thread. Da dang roi (lan thu lai) thi lay lai thread cu."""
    cu = tt_data["tom_tat"]
    if cu.get("ngay") == ngay and cu.get("thread_id"):
        return bot.get_channel(cu["thread_id"]) or await bot.fetch_channel(cu["thread_id"])
    # Chi tag chu bot khi co de xuat can bam. Tieu de giu chu "Rút kinh nghiệm tuần": phien laptop tim tin theo chu do.
    chu = " ".join(f"<@{u}>" for u in sorted(bot.duyet)) if so_de_xuat else ""
    moc = date.fromisoformat(ngay)
    tuan = f"{moc - timedelta(days=7):%d/%m}–{moc - timedelta(days=1):%d/%m}"
    msg = await kenh.send(f"🧠 {chu} Rút kinh nghiệm tuần".strip(),
                          embed=bot_tin_goc.embed(f"Bot rc-check tự rút kinh nghiệm tuần {tuan}", mo_ta),
                          allowed_mentions=discord.AllowedMentions(users=True))
    kenh_dich = kenh
    if so_de_xuat:
        try:
            kenh_dich = await msg.create_thread(name=f"🧠 Rút kinh nghiệm tuần {date.fromisoformat(ngay):%d/%m}",
                                                auto_archive_duration=10080)
        except discord.HTTPException as e:
            log.warning("khong tao duoc thread rut kinh nghiem (%s), dang thang qa-auto", e)
    tom_tat = {"ngay": ngay, "msg_id": msg.id, "thread_id": kenh_dich.id}
    tt_data["tom_tat"] = tom_tat
    tt.gan(Path(bot.out), tom_tat=tom_tat)             # chi khoa cua job nay, doc lai ngay truoc khi ghi
    return kenh_dich


async def chay_tuan(bot, bay_gio: datetime | None = None) -> int:
    """Mot lan chay tron ven. Tra so de xuat da dang. Loi Discord thi nem ra (vong lap bat, thu lai sau)."""
    bay_gio = _vn(bay_gio or bay_gio_vn())
    moc = moc_chay_tuan(bay_gio)
    now, out = moc.timestamp(), Path(bot.out)      # cua so neo Thu Hai 08:00 du chay bu hom nao
    ngay = moc.date().isoformat()
    dong, _ = doc_co_hong(out, now - 2 * 7 * NGAY_GIAY, now)
    nay, truoc = chia_tuan(dong, now)
    so_gio = _gio_menu_mo()
    menu = _menu_mo(bot.q.tin, bay_gio.timestamp(), so_gio)
    mau = gom_mau(nay)
    kq = await asyncio.to_thread(_ket_qua_claude, bot, ngay, mau, now)
    du_lieu = tt.doc(out)
    theo_id = {m["id"]: m for m in mau}
    moi, thay = [], set()
    for d in kq.get("de_xuat", []):                   # cung dau van tay trong 1 lo chi dang 1 lan
        da_dang = d["id"] in du_lieu["de_xuat"]
        if da_dang or (d["dau_van_tay"] not in thay and not tt.bi_chan(du_lieu, d["dau_van_tay"], now)):
            moi.append(d)
            thay.add(d["dau_van_tay"])
    mo_ta = tom_tat(nay, truoc, menu, so_gio, moi, kq.get("loi", ""))
    if mo_ta is None:                                 # tuan khong co gi de bao -> khong gui tin (user 15/12/2026)
        tt.gan(out, lan_cuoi=bay_gio.date().isoformat())
        return 0
    kenh = await bot._kenh_qa()
    dich = await _kenh_de_xuat(bot, kenh, du_lieu, ngay, mo_ta, len(moi))
    for stt, d in enumerate(moi, 1):                      # stt khop so thu tu trong tin tong ket
        if d["id"] in du_lieu["de_xuat"]:                 # da dang o lan chay dang do
            continue
        so_lan = sum(theo_id[i]["so_lan"] for i in d["bang_chung"] if i in theo_id)
        msg = await dich.send(embed=_embed_de_xuat(d, tt.lan_da_lam_gan_nhat(du_lieu, d["dau_van_tay"]), so_lan, stt),
                              view=bot_nut_kinh_nghiem.view(d["id"]))
        ban_ghi = {**d, "trang_thai": "cho", "luc": bay_gio.timestamp(), "kenh_id": dich.id, "msg_id": msg.id}
        du_lieu["de_xuat"][d["id"]] = ban_ghi
        tt.gan(out, d["id"], ban_ghi)                     # khong ghi de nut chu bot vua bam trong luc cho Discord
    tt.gan(out, lan_cuoi=bay_gio.date().isoformat())
    return len(moi)


async def vong_lap(bot) -> None:
    await bot.wait_until_ready()
    while not bot.is_closed():
        try:
            bay_gio = bay_gio_vn()
            if bat() and toi_luot(bay_gio, tt.doc(Path(bot.out))["lan_cuoi"]):
                log.info("rut kinh nghiem tuan: dang %d de xuat", await chay_tuan(bot, bay_gio))
        except Exception as exc:              # noqa: BLE001 - loi Discord / Claude / file khong giet vong lap, 10 phut thu lai
            log.warning("rut kinh nghiem tuan loi: %s", exc)
        await asyncio.sleep(CHU_KY)
