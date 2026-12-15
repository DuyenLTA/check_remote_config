"""Don rac thu muc `out/` de workflow rc-check khong ngon dan o dia.

Ba lop don:
1. `don_thu_muc_luot(d)` - luot bot XONG: xoa file nang chi dung luc dang cham (logcat dump, PNG goc, APK chep lai,
   video, venv ffmpeg tao rieng tung luot). Giu `.luot.json` / `.html` (report da nhung san anh base64, `--tiep`
   `--gop` doc lai) va moi file nho.
2. `xoa_ban_gop_cu(gop_tu)` - ghi xong file `--gop` moi: file gop cu nam trong `gop_tu` da duoc gop tron vao file
   moi -> xoa (chuoi gop1..gop8 cua mot app tung chiem ~200 MB). File luot goc (khong phai ban gop) de lop 3 lo.
3. `don_qua_han(out)` - bot khoi dong + moi ngay: xoa moi muc o goc `out/` (va tung luot trong `scratch-*`) cu hon
   `NGAY_GIU` ngay, TRU file trang thai cua bot (hang doi, khoa may, cache app id, kinh nghiem...).

Do 15/12/2026: out/ may laptop 12 GB / 20.004 file, khong co buoc don nao.
"""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
import time
from pathlib import Path

log = logging.getLogger("rcr-bot")

NGAY_GIU = 7                      # user chot 15/12/2026: du mot vong build -> fix -> verify trong tuan
CHU_KY = 24 * 3600
NGUONG_FILE_NANG = 1024 * 1024    # file > 1 MB trong thu muc luot da xong: log/anh/video tho, report da nhung ban nen
LOG_BOT_TOI_DA = 20 * 1024 * 1024
LOG_BOT_GIU_DUOI = 5 * 1024 * 1024

# Trang thai bot doc lai lau dai -> khong bao gio xoa theo tuoi.
GIU_TEN = frozenset({
    "bot-hang-doi.json", "bot-hang-doi-may-phu.json", "cho-publish.json", "artifact.json",
    "app-tester-app-id.json", "firebase-app-theo-ban.json", "bot-don-forum.json", "usage-log-bot.md",
    "do-thoi-gian.json", "bot-run.log", "log-khoi-dong.txt",
    "kinh-nghiem", "chia-luot", "bot-hop-thu-bug", "media", "gen-ngam-video",
})
GIU_MAU = ("artifact-*.json", "gen-ngam-*-so.json", "bot-env-*.txt", "bot-hang-doi*.json")
# Duoi file giu lai trong thu muc luot du nang: day la ket qua luot, khong phai rac trung gian.
GIU_DUOI_LUOT = (".luot.json", ".html", ".xlsx", ".yaml", ".yml", ".md")


def _la_trang_thai(p: Path) -> bool:
    return p.name.startswith(".") or p.name in GIU_TEN or any(p.match(m) for m in GIU_MAU)


def _mtime_moi_nhat(p: Path) -> float:
    """Thu muc: mtime FILE moi nhat ben trong (mtime cua thu muc chi doi khi them/xoa con, khong doi khi sua file;
    tinh ca no thi thu muc vua bi don bot file se trong nhu moi). Thu muc rong -> mtime chinh no."""
    if not p.is_dir():
        return p.stat().st_mtime
    moi = None
    for f in p.rglob("*"):
        try:
            if f.is_file():
                t = f.stat().st_mtime
                moi = t if moi is None else max(moi, t)
        except OSError:
            continue
    return p.stat().st_mtime if moi is None else moi


def _xoa(p: Path) -> int:
    """Xoa file / thu muc, tra so byte giai phong. Loi (file dang mo tren Windows...) -> bo qua, lan sau don tiep."""
    try:
        if p.is_dir() and not p.is_symlink():
            n = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
            shutil.rmtree(p, ignore_errors=True)
            return n if not p.exists() else 0
        n = p.stat().st_size
        p.unlink()
        return n
    except OSError:
        return 0


def don_thu_muc_luot(d: Path) -> int:
    """Luot da xong: xoa venv, APK va file > 1 MB khong phai ket qua luot. Tra so byte giai phong."""
    d = Path(d)
    if not d.is_dir():
        return 0
    da = 0
    for cfg in list(d.rglob("pyvenv.cfg")):
        da += _xoa(cfg.parent)
    for f in list(d.rglob("*")):
        if not f.is_file() or f.name.endswith(GIU_DUOI_LUOT):
            continue
        try:
            nang = f.stat().st_size > NGUONG_FILE_NANG
        except OSError:
            continue
        if f.suffix.lower() == ".apk" or nang:
            da += _xoa(f)
    return da


def xoa_ban_gop_cu(gop_tu: list[str], luot_moi: Path, report_moi: str) -> int:
    """File trong `gop_tu` ma chinh no la ban gop (co khoa `gop_tu`) -> xoa cung report .html cua no.
    Khong dung file vua ghi / report vua dung (gop de len chinh ten cu)."""
    giu = {Path(luot_moi).resolve(), Path(report_moi).resolve()}
    da = 0
    for s in gop_tu or []:
        f = Path(s)
        try:
            if not f.is_file() or f.resolve() in giu:
                continue
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or not data.get("gop_tu"):
            continue
        html = data.get("report")
        da += _xoa(f)
        if html and Path(html).is_file() and Path(html).resolve() not in giu:
            da += _xoa(Path(html))
    return da


def _cat_log_bot(f: Path) -> int:
    """bot-run.log ghi noi vo han -> qua 20 MB thi chi giu 5 MB cuoi."""
    try:
        n = f.stat().st_size
        if n <= LOG_BOT_TOI_DA:
            return 0
        with f.open("rb") as h:
            h.seek(-LOG_BOT_GIU_DUOI, 2)
            duoi = h.read()
        f.write_bytes(duoi)
        return n - len(duoi)
    except OSError:
        return 0


def don_qua_han(out: Path, ngay: int = NGAY_GIU, bay_gio: float | None = None) -> tuple[int, int]:
    """Xoa muc cu hon `ngay` ngay o goc `out/` va tung luot trong `scratch-*`. Tra (so muc, so byte)."""
    out = Path(out)
    if not out.is_dir():
        return 0, 0
    han = (bay_gio or time.time()) - ngay * 86400
    so = da = 0
    for p in list(out.iterdir()):
        if _la_trang_thai(p):
            continue
        try:
            if p.is_dir() and p.name.startswith("scratch"):
                for con in list(p.iterdir()):
                    if _mtime_moi_nhat(con) < han:
                        da += _xoa(con)
                        so += 1
                if not any(p.iterdir()):
                    p.rmdir()
            elif _mtime_moi_nhat(p) < han:
                da += _xoa(p)
                so += 1
        except OSError:
            continue
    da += _cat_log_bot(out / "bot-run.log")
    return so, da


async def vong_lap(out: Path) -> None:
    """Bot khoi dong don ngay, sau do moi ngay mot lan. Chay o thread rieng: rglob 20k file khong chan event loop."""
    while True:
        try:
            so, da = await asyncio.to_thread(don_qua_han, out)
            if so or da:
                log.info("don rac out/: xoa %d muc qua %d ngay, giai phong %.0f MB", so, NGAY_GIU, da / 1048576)
        except Exception as exc:  # noqa: BLE001 - don rac hong khong duoc giet bot
            log.warning("don rac out/ loi: %s", exc)
        await asyncio.sleep(CHU_KY)
