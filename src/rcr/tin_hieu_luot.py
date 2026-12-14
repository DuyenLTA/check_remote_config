"""So tin hieu moi luot cua bot: moi su kien mot dong JSON trong `out/tin-hieu-luot.jsonl` (chi them cuoi file).

Khong goi AI, khong mang. Day la du lieu tho de ve sau gom mau lap: luot nao nhieu loi tool, bao nhieu case phai
cham tay, menu bug nao bi bo quen. Moi loi ghi chi log canh bao, KHONG duoc chan bao ket qua / menu bug / ping - so
tin hieu la phu, luot cua QA moi la chinh.
"""

from __future__ import annotations

import asyncio
import json
import logging
import socket
import time
from pathlib import Path

from .bot_bug_tu_file_luot import file_luot
from .verdict_levels import NEEDS_HUMAN, NOT_VERIFIABLE

log = logging.getLogger("rcr-bot")

FILE = "tin-hieu-luot.jsonl"
CAT_CHU = 200            # ly do / loi dai cat gon: dong jsonl khong phinh
TOI_DA_CAN_NGUOI = TOI_DA_CHAM_TAY = 60
TOI_DA_LOI = TOI_DA_BLOCKED = 30
TOI_DA_CHAM_NHAT = 5


def _cat(s, n: int = CAT_CHU) -> str:
    return " ".join(str(s or "").split())[:n]


def ghi(out: Path, dong: dict) -> None:
    """Them 1 dong vao cuoi file. Mot lan write duy nhat (O_APPEND) de 2 tien trinh ghi cung luc khong tron dong."""
    path = Path(out) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(dong, ensure_ascii=False) + "\n")


def ghi_an_toan(out: Path, ham, *a) -> bool:
    """Dung dong bang `ham(*a)` roi ghi. Moi loi (doc file luot, ghi dia, dong khong serialize duoc) chi log."""
    try:
        ghi(out, ham(*a))
        return True
    except Exception:                    # noqa: BLE001 - so tin hieu hong khong duoc lam hong luot cua QA
        log.warning("ghi tin hieu luot loi", exc_info=True)
        return False


def _ban_ghi_cuoi(out: Path, package: str, tu_luc: float) -> list[dict]:
    """Ban ghi moi nhat cua moi case trong cac file luot cua package ghi tu `tu_luc` (ban sau de len ban truoc)."""
    cuoi: dict[str, dict] = {}
    for f in file_luot(out, package, tu_luc):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            log.warning("tin hieu luot: khong doc duoc file luot %s", f)
            continue
        if not isinstance(d, dict) or d.get("package") not in (None, package):
            continue
        for r in d.get("records") or []:
            khoa = str(r.get("key") or r.get("label") or "") if isinstance(r, dict) else ""
            if khoa:
                cuoi[khoa] = r
    return list(cuoi.values())


def _meta(c: dict) -> dict:
    return {"ma": c.get("ma", ""), "version": c.get("version", ""), "package": c.get("package", ""),
            "sdk": c.get("sdk", ""), "msg_id": c.get("msg_id")}


def _tu_ban_ghi(rs: list[dict]) -> dict:
    """Cac so do / danh sach chi lay duoc tu file luot."""
    dem: dict[str, int] = {}
    giay, can_nguoi, cham_tay, loi, blocked = [], [], [], [], []
    for r in rs:
        case, tab = str(r.get("key") or r.get("label") or ""), r.get("tab", "")
        vd = str(r.get("verdict") or "")
        dem[vd] = dem.get(vd, 0) + 1
        if isinstance(r.get("thoi_gian_s"), (int, float)):
            giay.append((case, r["thoi_gian_s"]))
        for i, ln in enumerate(r.get("lines") or [], 1):
            if ln.get("v") in (NEEDS_HUMAN, NOT_VERIFIABLE):
                can_nguoi.append({"case": case, "tab": tab, "dong": i, "v": ln["v"], "ly_do": _cat(ln.get("r"))})
        for c in r.get("cham_tay") if isinstance(r.get("cham_tay"), list) else []:
            cham_tay.append({"case": case, "dong": c.get("dong"), "v_truoc": c.get("v_truoc"),
                             "v": c.get("v"), "ai": c.get("ai")})
        if r.get("loi_chay"):
            loi.append({"case": case, "loi": _cat(r.get("actual"))})
        if vd == "BLOCKED":
            blocked.append({"case": case, "ly_do": _cat("; ".join(map(str, r.get("precondition_thieu") or [])))})
    giay.sort(key=lambda x: -x[1])
    return {"so_case": len(rs), "dem": dem,
            "giay_tb": round(sum(s for _, s in giay) / len(giay), 1) if giay else 0,
            "giay_cham_nhat": [[c, s] for c, s in giay[:TOI_DA_CHAM_NHAT]],
            "can_nguoi": can_nguoi[:TOI_DA_CAN_NGUOI], "cham_tay": cham_tay[:TOI_DA_CHAM_TAY],
            "loi_chay": loi[:TOI_DA_LOI], "blocked": blocked[:TOI_DA_BLOCKED],
            "ad_click": [str(r.get("key") or "") for r in rs if r.get("ad_click")],
            "khong_on_dinh": [str(r.get("key") or "") for r in rs if r.get("khong_on_dinh")]}


def dong_luot(job: dict, kq: dict, out: Path) -> dict:
    """Dong `luot`. Khong thay file luot (hoac job khong co gio bat dau) -> chi co meta, so_case=0."""
    tu = job.get("bat_dau")
    rs = _ban_ghi_cuoi(Path(out), job.get("package", ""), tu) if tu else []
    return {"loai": "luot", "luc": time.time(), "may_bot": socket.gethostname(), "ten_may": job.get("ten_may") or "",
            "job": job.get("loai_job") or "check", **_meta(job), "trang_thai": kq.get("trang_thai", ""),
            "phut": kq.get("phut"), "so_bug": len(kq.get("bugs") or []), **_tu_ban_ghi(rs)}


def dong_menu(c: dict, chon: list[int], ket: str) -> dict:
    """Dong `menu_bug`. `chon` la index trong c["bugs"] (tick); index ngoai danh sach bi bo."""
    bugs = c.get("bugs") or []
    ra = {"loai": "menu_bug", "luc": time.time(), **_meta(c), "ket": ket,
          "de_xuat": [{"case": b.get("case", ""), "tab": b.get("tab", ""), "expected": _cat(b.get("expected"))}
                      for b in bugs],
          "chon": [] if ket == "khong_bug" else [bugs[i].get("case", "") for i in chon if 0 <= i < len(bugs)]}
    if c.get("luc_menu"):                # menu mo bao lau moi duoc duyet: so do chinh cua nhac menu quen
        ra["sau_giay"] = round(time.time() - c["luc_menu"])
    return ra


def dong_verify(job: dict, dong: list) -> dict:
    """Dong `verify`. `dong` = [(loai, issue, ly_do)] cua luot verify (done/todo/giu/bo/vanloi)."""
    return {"loai": "verify", "luc": time.time(), **{k: v for k, v in _meta(job).items() if k != "sdk"},
            "dong": [{"key": u.get("key", ""), "case": u.get("case", ""), "ket": loai, "ly_do": _cat(ly)}
                     for loai, u, ly in (tuple(d) for d in dong)]}


async def ghi_xong_luot(bot, job: dict, out: Path, verify: bool = False) -> None:
    """Ghi dong `luot` (them dong `verify` neu la luot verify) dung 1 lan: co `da_tin_hieu` thi gui lai tin sau
    mat mang khong tao dong trung. Doc file luot chay thread rieng de khong nghen event loop cua bot."""
    if job.get("da_tin_hieu"):
        return
    try:
        await asyncio.to_thread(ghi_an_toan, out, dong_luot, job, job["kq"], out)
        if verify:
            ghi_an_toan(out, dong_verify, job, job.get("dong") or [])
        bot.q.cap_nhat(job, da_tin_hieu=True)
    except Exception:                    # noqa: BLE001 - ke ca cap_nhat hong cung khong duoc chan luot
        log.warning("danh dau da_tin_hieu loi", exc_info=True)
