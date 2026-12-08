"""Thoi gian chay tren report: tung case (`thoi_gian_s` run_batch ghi), tong ca luot va thoi gian thuc ca luot.

User theo doi toc do luot (03/11/2026: "note them thoi gian chay vao report"). Record cua luot cu (--gop,
truoc khi co do thoi gian) khong co `thoi_gian_s` -> khong tinh vao tong, ghi so case chua do.

Tong `thoi_gian_s` chi la thoi gian LAI tung case: khong gom cai app, check ID ads, tai sheet, cho giua cac lenh
(user 08/12/2026: "23:54 dieu the, no chay lau hon"). Nen moi record con mang moc gio that (epoch):
`bat_dau_luc` / `xong_luc`, va `bat_dau_bot` = luc bot nhan job (truoc khi cai app, env RCR_BAT_DAU_LUOT).
Ca luot = moc xong muon nhat - moc bat dau som nhat; moc nam trong record nen di theo --tiep / --gop / cham tay.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

ENV_BAT_DAU = "RCR_BAT_DAU_LUOT"     # bot dat = gio nhan job (truoc cai app) cho phien Claude + lenh con
MOC = ("bat_dau_luc", "xong_luc", "bat_dau_bot")   # khung luot dung tu record mau phai bo cac moc cu nay


def ngan(giay) -> str:
    """75 -> '1:15', 3725 -> '1:02:05'. Khong co so -> ''."""
    if not isinstance(giay, (int, float)) or giay < 0:
        return ""
    g = int(round(giay))
    h, m, s = g // 3600, g % 3600 // 60, g % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _bat_dau_bot() -> float | None:
    try:
        return float(os.environ.get(ENV_BAT_DAU) or 0) or None
    except ValueError:
        return None


def dong_dau(records: list[dict]) -> None:
    """Gan moc gio that cho record vua chay xong (chua co `xong_luc`): xong = bay gio, bat dau = xong - thoi_gian_s."""
    bay_gio, bot = time.time(), _bat_dau_bot()
    for r in records:
        if r.get("xong_luc"):
            continue
        r["xong_luc"] = round(bay_gio)
        r["bat_dau_luc"] = round(bay_gio - float(r.get("thoi_gian_s") or 0))
        if bot:
            r["bat_dau_bot"] = round(bot)


def chia_nhom(records: list[dict], giay: float) -> None:
    """Bo lai theo nhom (IAA / gen ngam): case trong khung ghi 0s, ca nhom lai mot mach `giay` giay.
    Chia deu cho cac case cua file luot nhom va day moc xong toi bay gio - khong thi TB/case bi keo ve 0."""
    if not records or giay <= 0:
        return
    phan, bay_gio, bot = giay / len(records), time.time(), _bat_dau_bot()
    for r in records:
        r["thoi_gian_s"] = round(float(r.get("thoi_gian_s") or 0) + phan)
        r["xong_luc"] = round(bay_gio)
        r["bat_dau_luc"] = round(min(float(r.get("bat_dau_luc") or bay_gio), bay_gio - giay))
        if bot and not r.get("bat_dau_bot"):
            r["bat_dau_bot"] = round(bot)


def chia_nhom_vao_file(luot: str, package: str, giay: float) -> None:
    """`chia_nhom` tren file luot (lenh rcr-iaa / rcr-gen-ngam) - goi TRUOC buoc cham de report dung lai co so moi."""
    from . import luot_file
    data = luot_file.doc(luot, package)
    chia_nhom(data["records"], giay)
    meta = {k: v for k, v in data.items() if k not in ("records", "phien_ban", "xong")}
    luot_file.ghi(Path(luot), meta, data["records"], bool(data.get("xong")))


def ca_luot(records: list[dict]) -> float | None:
    """Thoi gian thuc ca luot (giay): som nhat cua bat_dau_bot / bat_dau_luc -> muon nhat cua xong_luc."""
    dau = [float(r[k]) for r in records for k in ("bat_dau_bot", "bat_dau_luc") if r.get(k)]
    cuoi = [float(r["xong_luc"]) for r in records if r.get("xong_luc")]
    if not dau or not cuoi or max(cuoi) < min(dau):
        return None
    return max(cuoi) - min(dau)


def the_tong(records: list[dict]) -> dict | None:
    """The "thoi gian" canh the PASS/FAIL tren report: {tong, tb, so, thieu, ca_luot}; khong co so -> None."""
    co = [r["thoi_gian_s"] for r in records if isinstance(r.get("thoi_gian_s"), (int, float))]
    if not co:
        return None
    return {"tong": ngan(sum(co)), "tb": ngan(sum(co) / len(co)), "so": len(co), "thieu": len(records) - len(co),
            "ca_luot": ngan(ca_luot(records))}


def tong_luot(records: list[dict]) -> str:
    """'1:02:05 · TB 4:10/case (15 case) · cả lượt 1:40:00' ; case chua do thi ghi them; khong co so -> '—'."""
    co = [r["thoi_gian_s"] for r in records if isinstance(r.get("thoi_gian_s"), (int, float))]
    if not co:
        return "—"
    tong = sum(co)
    ra = f"{ngan(tong)} · TB {ngan(tong / len(co))}/case ({len(co)} case)"
    thieu = len(records) - len(co)
    ca = ngan(ca_luot(records))
    return ra + (f" · cả lượt {ca}" if ca else "") + (f" · {thieu} case từ lượt cũ chưa đo" if thieu else "")
