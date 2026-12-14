"""Bot moi may ranh vao giup luot rc-check dang chay tren cung PC (chia luot nhieu may).

Bat bang RCR_CHIA_LUOT=1; tat thi moi ham o day khong duoc goi (discord_bot kiem `bat()` truoc).
May giup KHONG nam trong `bot.ban`: `bam_dung` / canh may tim may cua luot theo `bot.ban`, lan helper vao do se bat
nham serial helper thay vi leader. Nen helper o `bot.tro_giup` (serial -> msg_id tin goc cua luot leader).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path

from . import bot_chay_claude, bot_cong_viec, bot_tien_trinh, chia_luot_hang, chia_luot_leader
from .adb_parsers import PACKAGE_RE, SERIAL_RE

log = logging.getLogger("rcr-bot")
TOI_THIEU = chia_luot_leader.TOI_THIEU_MAC_DINH   # chi moi helper khi con >= nguong nay case cho tren moi may
NHIP_TIEN_DO_S = 60.0
DONG_TIEN_DO = "🔀"


def bat() -> bool:
    return os.environ.get("RCR_CHIA_LUOT", "").strip() == "1"


def _tro(bot) -> dict[str, int]:
    """bot.tro_giup, tao khi thieu (bot gia trong test)."""
    if not hasattr(bot, "tro_giup"):
        bot.tro_giup = {}
    return bot.tro_giup


def _dem_case(thu_muc: Path) -> tuple[int, int, int]:
    """(case xong, tong case, case dang cho): tien do va nguong moi helper tinh theo CASE, don vi (chuoi) khong co
    nghia voi nguoi xem."""
    don_vi = chia_luot_hang._doc(thu_muc)["don_vi"]
    dem = lambda tt: sum(len(u["keys"]) for u in don_vi if u["trang_thai"] == tt)  # noqa: E731
    return dem("xong"), sum(len(u["keys"]) for u in don_vi), dem("cho")


def luot_dang_chay(bot) -> list[dict]:
    """Luot chia con song do bot chay: [{dir, package, serial, msg_id, tien_do, case_xong, case_tong, case_cho}]. Doc file tro
    cua leader; bo qua luot cua may khong thuoc bot (chay tay: khong co version / loai ban de cai cho helper)."""
    ra = []
    for p in sorted(chia_luot_leader._thu_muc_goc().glob("dang-chay-*.json")):
        try:
            tro = json.loads(p.read_text(encoding="utf-8"))
            thu_muc, serial = Path(tro["dir"]), str(tro["serial"])
            msg_id = bot.ban.get(serial)
            if msg_id is None or not chia_luot_hang.con_song(thu_muc):
                continue
            xong, tong, cho = _dem_case(thu_muc)
            ra.append({"dir": thu_muc, "package": str(tro["package"]), "serial": serial, "msg_id": msg_id,
                       "tien_do": chia_luot_hang.tien_do(thu_muc), "case_xong": xong, "case_tong": tong, "case_cho": cho})
        except (OSError, ValueError, KeyError, TypeError):
            continue          # file dang ghi do / luot vua ket thuc: nhip sau doc lai
    return ra


def _da_thu(bot) -> set[tuple[str, str]]:
    """(serial, thu muc luot) da moi roi: may bi tu choi (khac version, hong), bi xin nha may hay da xong thi cung
    luot do khong moi lai. Neu khong: moi -> go app + cai lai -> helper thoat ngay -> may ranh -> moi lai, lap mai
    va lan nao cung go app cua may do."""
    if not hasattr(bot, "tro_da_thu"):
        bot.tro_da_thu = set()
    return bot.tro_da_thu


def _so_dang_cai(bot, luot: dict) -> int:
    """Helper da duoc moi cho luot nay nhung chua lay don vi nao (dang cai build): chua tru vao `cho` cua hang."""
    chay = luot["tien_do"]["chay"]
    return sum(1 for s, m in _tro(bot).items() if m == luot["msg_id"] and s not in chay)


def _chon_luot(bot, cac_luot: list[dict]) -> dict | None:
    """Luot nhieu case cho nhat ma sau khi tru phan cac helper dang cai van con >= TOI_THIEU CASE cho (dem case,
    khong dem don vi: mot chuoi nhieu case chi la mot don vi)."""
    tot = [x for x in cac_luot if x["case_cho"] - TOI_THIEU * _so_dang_cai(bot, x) >= TOI_THIEU]
    return max(tot, key=lambda x: x["case_cho"], default=None)


async def moi_tro_giup(bot, may_ranh: list[str]) -> None:
    """Goi moi nhip SAU vong `lay()`. Chi khi hang khong con job lay duoc: may ranh vao giup, khong tranh job."""
    if not may_ranh or bot.q.co_the_lay():
        return
    da_thu = _da_thu(bot)
    for serial in may_ranh:
        if serial in _tro(bot) or serial in bot.ban or not SERIAL_RE.fullmatch(serial or ""):
            continue
        # Doc lai moi may: helper vua nhan lam doi so dang cai.
        cac_luot = await asyncio.to_thread(luot_dang_chay, bot)
        con = {str(x["dir"]) for x in cac_luot}
        da_thu.difference_update({p for p in da_thu if p[1] not in con})     # luot da xong: khong nho nua
        luot = _chon_luot(bot, [x for x in cac_luot if (serial, str(x["dir"])) not in da_thu])
        job = None if luot is None else next((j for j in bot.q.jobs if j["msg_id"] == luot["msg_id"]), None)
        if job is None or not PACKAGE_RE.match(luot["package"]) or not job.get("version") or not job.get("loai_ban"):
            continue
        _tro(bot)[serial] = luot["msg_id"]
        da_thu.add((serial, str(luot["dir"])))      # moi may chi duoc moi MOT lan vao moi luot (xem _da_thu)
        log.info("may %s vao giup luot %s (%s case cho)", serial, luot["msg_id"], luot["case_cho"])
        asyncio.create_task(_chay_tro_giup(bot, job, serial, luot["dir"]))


async def _chay_tro_giup(bot, job: dict, serial: str, thu_muc: Path) -> None:
    """Cai build giong luot leader (go roi tai lai tu App Tester) roi chay helper. Moi loi chi ghi log: tin goc
    la cua luot leader, helper hong khong duoc de len no."""
    msg_id = job["msg_id"]
    bot_tien_trinh.bat_dau(serial, msg_id)
    try:
        cai = await asyncio.to_thread(bot_cong_viec.cai, job["package"], job["version"], job["loai_ban"], serial)
        if "loi" in cai:
            log.warning("helper %s cai build loi, bo: %s", serial, cai["loi"])
            return
        cmd = [sys.executable, "-m", "rcr.cli_check", "--package", job["package"], "--serial", serial,
               "--tro-giup", str(thu_muc)]
        p = await asyncio.to_thread(bot_tien_trinh.chay, cmd, serial, bot_chay_claude.TIMEOUT_BO_TC,
                                    env=bot_chay_claude.moi_truong(), encoding="utf-8", errors="replace")
        if p.returncode != 0:
            log.warning("helper %s thoat ma %s: %s", serial, p.returncode, (p.stderr or "")[-300:])
    except bot_tien_trinh.BiDung as exc:
        log.info("helper %s bi dung: %s", serial, exc)
    except Exception:            # noqa: BLE001 - helper hong khong duoc giet bot hay luot leader
        log.exception("helper %s loi", serial)
    finally:
        if _tro(bot).get(serial) == msg_id:
            _tro(bot).pop(serial)


async def nha_khi_co_job(bot) -> None:
    """Co job lay duoc: xin moi helper nha may sau don vi dang chay (don vi do van chay het, khong bo giua chung)."""
    tro = _tro(bot)
    if not tro or not bot.q.co_the_lay():
        return
    thu_muc = {x["msg_id"]: x["dir"] for x in await asyncio.to_thread(luot_dang_chay, bot)}
    for serial, msg_id in list(tro.items()):
        d = thu_muc.get(msg_id)
        if d is not None and not chia_luot_hang.bi_dung(d, serial):
            chia_luot_hang.dat_dung(d, serial)
            log.info("co job moi: xin helper %s nha may", serial)


def dong_tien_do(bot, luot: dict) -> str | None:
    """`🔀 Chia luot: N may (A, B) · X/Y case xong`, None khi luot chua co helper nao."""
    helper = sorted({*luot["tien_do"]["chay"], *(s for s, m in _tro(bot).items() if m == luot["msg_id"])}
                    - {luot["serial"]})
    if not helper:
        return None
    ten = ", ".join(s[-4:] for s in [luot["serial"], *helper])
    return f"{DONG_TIEN_DO} Chia lượt: {1 + len(helper)} máy ({ten}) · {luot['case_xong']}/{luot['case_tong']} case xong"


def _thay_dong(noi_dung: str, dong: str) -> str:
    giu = [d for d in noi_dung.split("\n") if not d.startswith(DONG_TIEN_DO)]
    return "\n".join([*giu, dong])


async def cap_nhat_tien_do(bot, bay_gio: float | None = None) -> None:
    """Sua dong tien do vao CHINH tin goc cua luot (khong gui tin moi): toi da 1 lan / 60 giay / luot, chi khi doi.
    Khong dung view / embed cua tin, khong sua khi luot da co ket qua."""
    bay_gio = time.time() if bay_gio is None else bay_gio
    da = bot.__dict__.setdefault("tien_do_da_gui", {})        # msg_id -> (dong, luc)
    for luot in await asyncio.to_thread(luot_dang_chay, bot):
        job = next((j for j in bot.q.jobs if j["msg_id"] == luot["msg_id"]), None)
        dong = dong_tien_do(bot, luot)
        cu, luc = da.get(luot["msg_id"], (None, 0.0))
        if dong is None or job is None or job.get("kq") is not None or dong == cu or bay_gio - luc < NHIP_TIEN_DO_S:
            continue
        da[luot["msg_id"]] = (dong, bay_gio)      # ghi truoc: sua loi cung cho du 60s, khong dap Discord moi nhip
        try:
            tin = await bot._tin_qa(luot["msg_id"])
            antes = (getattr(tin, "edited_at", None), tin.content)
            moi = _thay_dong(tin.content or "", dong)
            # Cac cho khac sua tin goc bang ghi de ca noi dung, khong co khoa de dung chung: doc lai ngay truoc khi
            # sua, thay tin doi giua hai lan doc (edited_at / noi dung) thi bo qua, nhip sau lam lai tu noi dung moi.
            lai = await bot._tin_qa(luot["msg_id"])
            if (getattr(lai, "edited_at", None), lai.content) != antes:
                da.pop(luot["msg_id"], None)
            elif len(moi) <= 2000:
                await lai.edit(content=moi)
        except Exception as exc:     # noqa: BLE001 - mat mang / tin da xoa: chi thieu dong tien do
            log.warning("khong sua duoc dong tien do luot %s: %s", luot["msg_id"], exc)


def dung_tro_giup(bot, msg_id: int, ly_do: str) -> int:
    """QA Dung luot: dung luon moi helper cua luot do. Tra so helper da bao dung."""
    n = 0
    for serial, m in list(_tro(bot).items()):
        if m == msg_id and bot_tien_trinh.dung(serial, ly_do, msg_id):
            n += 1
    return n
