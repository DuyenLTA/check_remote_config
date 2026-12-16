"""Hang cho publish report thanh artifact claude.ai.

`claude -p` (bot chay lượt) khong co tool Artifact, nen bot KHONG dinh kem file HTML len Discord nua
(user chot 10/11/2026, nhac lai 11/11/2026: "dung gui html nua mat cong tai ve"). Thay vao do:

  1. Bot bao ket qua voi dong `CHO` ("đang publish"), ghi report vao `out/cho-publish.json` (`them`).
  2. Mot phien Claude Code THUONG (co tool Artifact) chay `/loop` tren may bot: `rcr-publish ds` lay danh sach,
     publish tung file, roi `rcr-publish xong <id> <url>` ghi link vao hang cho.
  3. Vong lap cua bot (`vong_lap`) thay link vao dung tin ket qua tren Discord; report cho qua `CANH_BAO_SAU`
     ma chua co link thi bao mot lan len kenh QA (phien publish chet / het dang nhap).
  4. Cung luc do bot tu mo lai service `rcr-publish` (toi da moi `MO_LAI_CACH` mot lan): phien Claude cham han muc
     thi dung han ma tien trinh van song, `Restart=always` cua systemd khong biet de mo lai (19/11/2026 dung 03:15-16:14).

File hang cho la JSON nho, ghi ca file moi lan (bot va CLI chay khac tien trinh, it ghi) qua file tam + rename.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

log = logging.getLogger(__name__)

TEN_FILE = "cho-publish.json"
CHO = "⏳ Report đang publish artifact…"
CANH_BAO_SAU = 15 * 60          # giay
CHU_KY = 30                     # giay giua hai lan bot quet hang cho
MO_LAI_CACH = 30 * 60           # giay toi thieu giua hai lan tu mo lai phien publish
SERVICE = "rcr-publish"
_mo_lai_luc = 0.0               # lan cuoi bot mo lai phien publish (trong tien trinh bot)
GOI_LAI_SAU = 4 * 60            # giay: report cho lau hon -> go lai lenh vao phien publish (/publish-report Discord)
_goi_luc = 0.0                  # lan cuoi vong hang cho go lai lenh
BO_SAU = 24 * 3600              # giay: muc cho lau hon ma chua co link thi bo khoi hang cho


def _duong(out_dir: Path) -> Path:
    return Path(out_dir) / TEN_FILE


def doc(out_dir: Path) -> list[dict]:
    p = _duong(out_dir)
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("hang cho publish hong (%s) - coi nhu rong", exc)
        return []


def _ghi(out_dir: Path, ds: list[dict]) -> None:
    p = _duong(out_dir)
    tam = p.with_suffix(".tmp")
    tam.write_text(json.dumps(ds, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tam, p)


def them(out_dir: Path, file: Path, kenh_id: int, msg_id: int, ten: str = "", nguoi_id: int | None = None) -> str:
    """Ghi mot report cho publish. Cung tin + cung file thi khong them lan hai (bao ket qua goi lai duoc).
    `nguoi_id`: nguoi goi /publish-report, duoc tag khi co link (de ho biet ma mo, khong phai tu soi lai tin)."""
    ds = doc(out_dir)
    for m in ds:
        if m["msg_id"] == int(msg_id) and m["file"] == str(file):
            return m["id"]
    m = {"id": uuid.uuid4().hex[:8], "file": str(Path(file).resolve()), "ten": ten, "kenh_id": int(kenh_id),
         "msg_id": int(msg_id), "luc": time.time(), "url": "", "da_sua": False, "da_canh_bao": False,
         "nguoi_id": int(nguoi_id) if nguoi_id else None}
    _ghi(out_dir, [*ds, m])
    return m["id"]


def chua_publish(out_dir: Path) -> list[dict]:
    return [m for m in doc(out_dir) if not m["url"]]


def xong(out_dir: Path, id_: str, url: str) -> dict:
    if not url.startswith("https://claude.ai/"):
        raise ValueError(f"link phai la artifact claude.ai: {url!r}")
    ds = doc(out_dir)
    for m in ds:
        if m["id"] == id_:
            m["url"] = url
            _ghi(out_dir, ds)
            return m
    raise KeyError(f"khong co report {id_!r} trong hang cho")


def thay_link(chu: str, url: str) -> str:
    """Doi dong CHO trong noi dung tin (embed/content) thanh link artifact."""
    return (chu or "").replace(CHO, f"Report: {url}")


async def _sua_tin(bot, m: dict):
    import discord   # chi can khi chay bot, de CLI `rcr-publish` khong phu thuoc discord.py

    kenh = bot.get_channel(m["kenh_id"]) or await bot.fetch_channel(m["kenh_id"])
    tin = await kenh.fetch_message(m["msg_id"])
    embeds = []
    for e in tin.embeds:
        if e.description and CHO in e.description:
            e = discord.Embed(title=e.title, description=thay_link(e.description, m["url"]), color=e.color)
        embeds.append(e)
    await tin.edit(content=thay_link(tin.content, m["url"]), embeds=embeds)
    return tin


def cau_bao_xong(m: dict) -> str:
    """Tin tra loi ngay duoi tin goc khi report co link: sua tin khong gui thong bao nen phai bao rieng."""
    ai = f"<@{m['nguoi_id']}> " if m.get("nguoi_id") else ""
    return f"{ai}✅ Report `{m.get('ten') or Path(m['file']).name}` đã publish: {m['url']}"


async def _bao_xong(tin, m: dict) -> None:
    import discord

    try:
        await tin.reply(cau_bao_xong(m), mention_author=False,
                        allowed_mentions=discord.AllowedMentions(users=True, roles=False, everyone=False))
    except Exception as exc:                  # noqa: BLE001 - link da nam trong tin goc, bao hong khong sao
        log.warning("khong bao duoc report da publish %s: %s", m["msg_id"], exc)


def mo_lai_phien_publish() -> bool:
    """`systemctl --user restart rcr-publish`. May khong cai service (Windows / may phu) -> False, khong loi."""
    try:
        if subprocess.run(["systemctl", "--user", "cat", SERVICE], capture_output=True, timeout=20).returncode:
            return False
        kq = subprocess.run(["systemctl", "--user", "restart", SERVICE], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("khong mo lai duoc phien publish: %s", exc)
        return False
    if kq.returncode:
        log.warning("restart %s loi: %s", SERVICE, kq.stderr.strip())
        return False
    log.info("da mo lai phien publish (%s) vi report cho qua lau", SERVICE)
    return True


async def _mo_lai_neu_ket(ds: list[dict], mo_lai) -> bool:
    """Co report cho qua `CANH_BAO_SAU` -> mo lai phien publish, cach nhau it nhat `MO_LAI_CACH`."""
    global _mo_lai_luc
    bay_gio = time.time()
    ket = any(not m["url"] and bay_gio - m["luc"] > CANH_BAO_SAU for m in ds)
    if not ket or bay_gio - _mo_lai_luc < MO_LAI_CACH:
        return False
    _mo_lai_luc = bay_gio
    return bool(await asyncio.to_thread(mo_lai))


async def _goi_lai_neu_cho(ds: list[dict], goi_lai) -> None:
    """Phien publish khong /loop (02/12/2026): chi chay khi duoc go lenh. Report cho qua `GOI_LAI_SAU` (phien vua
    mo lai / dang ban luc go) -> go lenh lai, cach nhau it nhat `GOI_LAI_SAU`."""
    global _goi_luc
    bay_gio = time.time()
    if goi_lai is None or bay_gio - _goi_luc < GOI_LAI_SAU:
        return
    if any(not m["url"] and bay_gio - m["luc"] > GOI_LAI_SAU for m in ds):
        _goi_luc = bay_gio
        await asyncio.to_thread(goi_lai)


async def mot_vong(bot, out_dir: Path, bao_kenh, mo_lai=mo_lai_phien_publish, goi_lai=None) -> None:
    """Mot lan quet: sua tin da co link; report cho lau thi go lenh lai vao phien publish, qua lau thi mo lai phien
    va canh bao mot lan. `bao_kenh(chu)` gui len kenh QA."""
    tat_ca = doc(out_dir)
    # Muc cho qua 1 ngay chua co link (vd con tu thoi vong /loop truoc 01/12/2026) -> bo, khong goi / mo lai phien mai.
    ds = [m for m in tat_ca if m["url"] or time.time() - m["luc"] < BO_SAU]
    doi = len(ds) != len(tat_ca)
    da_mo_lai = await _mo_lai_neu_ket(ds, mo_lai)
    await _goi_lai_neu_cho(ds, goi_lai)
    for m in ds:
        if m["url"] and not m["da_sua"]:
            try:
                tin = await _sua_tin(bot, m)
                m["da_sua"] = doi = True
                await _bao_xong(tin, m)
            except Exception as exc:          # noqa: BLE001 - tin bi xoa / mat mang: thu lai vong sau
                log.warning("chua sua duoc tin %s: %s", m["msg_id"], exc)
        elif not m["url"] and not m["da_canh_bao"] and time.time() - m["luc"] > CANH_BAO_SAU:
            viec = ("Bot đã tự mở lại phiên publish; nếu 10 phút nữa vẫn chưa có link thì kiểm"
                    if da_mo_lai else "Kiểm")
            await bao_kenh(f"⚠️ Report `{Path(m['file']).name}` ({m.get('ten') or '?'}) chờ publish artifact quá "
                           f"{CANH_BAO_SAU // 60} phút. {viec} phiên Claude Code publish trên máy bot "
                           "(`tmux attach -t rcr-publish`).")
            m["da_canh_bao"] = doi = True
    # Giu 7 ngay gan nhat cho de tra cuu, bo muc da xong cu hon.
    con = [m for m in ds if not (m["da_sua"] and time.time() - m["luc"] > 7 * 86400)]
    if doi or len(con) != len(ds):
        # /publish-report co the them muc trong luc vong dang cho sua tin -> giu muc moi, khong ghi de mat.
        cu = {m["id"] for m in tat_ca}
        _ghi(out_dir, con + [m for m in doc(out_dir) if m["id"] not in cu])


async def vong_lap(bot, out_dir: Path) -> None:
    async def bao(chu: str) -> None:
        kenh = await bot._kenh_qa()
        await kenh.send(chu)
    from .bot_lenh_publish import danh_thuc_phien
    while True:
        try:
            await mot_vong(bot, out_dir, bao, goi_lai=danh_thuc_phien)
        except Exception:                     # noqa: BLE001 - vong nen khong duoc chet
            log.exception("vong hang cho publish loi")
        await asyncio.sleep(CHU_KY)


def main(argv: list[str] | None = None) -> int:
    """CLI cho phien Claude Code publish: `rcr-publish ds` | `xong <id> <url>` | `tach <file> <thu_muc>`."""
    out_mac_dinh = Path(__file__).resolve().parents[2] / "out"   # = discord_bot.OUT, khong import ca bot

    ap = argparse.ArgumentParser(prog="rcr-publish", description="Hang cho publish report thanh artifact")
    sub = ap.add_subparsers(dest="lenh", required=True)
    sub.add_parser("ds", help="in JSON cac report chua publish")
    x = sub.add_parser("xong", help="ghi link artifact cho mot report")
    x.add_argument("id")
    x.add_argument("url")
    t = sub.add_parser("tach", help="tach tab Check ID ads thanh audit.html, in cac file can publish")
    t.add_argument("file")
    t.add_argument("thu_muc")
    ap.add_argument("--out-dir", default=str(out_mac_dinh))
    a = ap.parse_args(argv)
    out = Path(a.out_dir)
    if a.lenh == "ds":
        print(json.dumps([{"id": m["id"], "file": m["file"], "ten": m.get("ten", "")} for m in chua_publish(out)],
                         ensure_ascii=False))
        return 0
    if a.lenh == "tach":
        from . import report_tach_tab_audit
        for f in report_tach_tab_audit.tach(Path(a.file), Path(a.thu_muc)):
            print(f)
        return 0
    try:
        m = xong(out, a.id, a.url)
    except (KeyError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"OK {m['id']} -> {m['url']} (bot sua tin trong {CHU_KY}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
