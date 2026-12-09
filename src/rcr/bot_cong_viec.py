"""Phan viec cua bot build-watch khong dinh toi Discord: tra package, goi rcr-cai-build, soan tin.

Tach khoi `discord_bot` de test khong can Discord / may.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

from . import ad_units_sheet, bot_tien_trinh, build_ma_app, tc_source
from . import bot_jira_rest as jira_rest
from .models import RcError

log = logging.getLogger("rcr-bot")

TIMEOUT_CAI = 1500   # > app_tester_ui.TIMEOUT_CAI + mo App Tester
SO_LAN_CAI = 3       # cai hong (mang / App Tester chua len) -> tu thu lai truoc khi doi QA bam
CHO_THU_LAI_CAI = 60
# Gioi han file dinh kem cua bot o server khong boost.
MAX_DINH_KEM = 10 * 1024 * 1024
TRANG_THAI = {"XONG": ("✅", "Xong"), "DUNG": ("⚠️", "Dừng — cần người xem"),
              "LOI": ("⛔", "Lỗi"), "HET_GIO": ("⏱️", "Hết giờ"),
              "HET_HAN_MUC": ("⏸️", "Hết hạn mức Claude — chờ reset rồi chạy tiếp")}


def package_cua(ma: str, out_dir: Path) -> str:
    """Ma app -> package qua sheet "Check thong so KT" (tai ban moi, hong thi dung ban cu)."""
    link = os.environ.get("RC_AD_UNITS_SHEET") or ad_units_sheet.LINK
    try:
        path = tc_source.tai_ve(link, out_dir)
    except RcError:
        path = Path(out_dir) / f"tc-{tc_source.SHEET_RE.search(link).group(1)}.xlsx"
        if not path.exists():
            return ""
    return build_ma_app.package_cua(path, ma)


def _cli(args: list[str], timeout: int, khoa: str) -> dict:
    """Chay `rcr-cai-build` -> JSON, hoac {"loi": "..."} (dong LOI cua stderr). QA bam Dung (theo `khoa` =
    serial) -> giet ca cay, nem `bot_tien_trinh.BiDung`."""
    cmd = [sys.executable, "-m", "rcr.cli_cai_build", *args]
    try:
        p = bot_tien_trinh.chay(cmd, khoa, timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"loi": f"rcr-cai-build quá {timeout // 60} phút"}
    if p.returncode == 0:
        return json.loads(p.stdout.strip().splitlines()[-1])
    dong = [d for d in p.stderr.splitlines() if d.startswith("LOI:")]
    loi = dong[-1][4:].strip() if dong else (p.stderr or p.stdout)[-300:]
    # Tin Discord bi ghi de khi QA bam Thu lai -> ghi lai o log bot de con tra duoc nguyen nhan.
    log.warning("rcr-cai-build %s loi: %s", " ".join(args), loi)
    return {"loi": loi}


def cai(package: str, version: str, loai: str, serial: str,
        so_lan: int = SO_LAN_CAI, cho: float = CHO_THU_LAI_CAI) -> dict:
    """Tai build tu App Tester roi cai. Cai hong thi tu thu lai (`so_lan` lan, cach `cho` giay) roi moi tra loi ve cho QA: ngay sau khi may tinh
    khoi dong lai mang / App Tester chua san sang -> hong mot lan roi job nam cho nut "Thu lai", may dung im
    (AIP936 1.9.0 (11), 02/11/2026: Pixel 4 bo trong 30 phut toi tat man)."""
    args = ["--package", package, "--version", version, "--loai", loai, "--serial", serial]
    kq: dict = {}
    for lan in range(1, so_lan + 1):
        kq = _cli(args, TIMEOUT_CAI, serial)
        if "loi" not in kq or lan == so_lan:
            return kq
        log.info("cai %s %s lan %d hong, thu lai sau %ds", package, version, lan, cho)
        time.sleep(cho)
    return kq


def ten_may(serial: str, model: str) -> str:
    return f"{model} ({serial[-4:]})" if model else serial


def dau_tin(c: dict) -> str:
    return f"**{c['ma']}** {c['ten']} `{c['version']}` — `{c['package']}`"


def tin_hoi(c: dict) -> str:
    """Tin o kenh QA khi thay build moi: hoi co chay khong."""
    goc = f"\n[Tin build]({c['link_tin']})" if c.get("link_tin") else ""
    tn = ", ".join(build_ma_app.tabs_tinh_nang(c)).replace("gen-ngam", "gen ngầm")
    chi_tn = build_ma_app.chi_tinh_nang(c)
    if chi_tn:
        ghi = f"chỉ tính năng ({tn}) → tải bản release, đổi RC qua điều kiện `testvsl` trên Firebase"
    elif build_ma_app.la_next_gen(c):
        ghi = "next-gen → tải bản release, chấm checklist Next-Gen"
    else:
        ghi = "tải bản release, đổi RC qua điều kiện `testvsl` trên Firebase"
    # Tin build ghi ca SDK lan tinh nang: QA thay truoc bot se chay nhung gi (user chot 14/11/2026).
    them = f"\nSDK xong thì chạy lần lượt tính năng: {tn} — gộp một report." if tn and not chi_tn else ""
    # Viec cua build lay theo plan tuan (user chot 09/12/2026) -> ghi ro nguon de QA doi chieu.
    if c.get("theo_plan"):
        nguon = f"\n🗓️ Theo plan tuần: {c['theo_plan']}"
    elif c.get("plan_thieu"):
        nguon = f"\n⚠️ {c['plan_thieu']} → tạm theo chữ trong tin build"
    else:
        nguon = ""
    return f"{dau_tin(c)}\n{ghi} từ App Tester rồi chạy /rc-check. Chạy không?{them}{nguon}{goc}"


def file_report(kq: dict, out_dir: Path) -> Path | None:
    """File HTML cua luot (khong phai link artifact) -> bot dinh kem vao tin goc ket qua.

    Workflow khong tu publish artifact nua (user chot 01/12/2026: phien publish `/loop` ton token); can link thi
    user tu goi `/publish-report`.

    `link` do Claude ghi -> chi nhan file .html nam trong `out_dir`, khong dinh kem file bat ky.
    """
    link = kq.get("link") or ""
    if not link or link.startswith("https://"):
        return None
    # Claude hay ghi duong dan TUONG DOI tinh tu repo ("out/sdk-.../report.html", luot AIP920
    # 28/10/2026) du prompt doi tuyet doi -> noi vao thu muc repo (cha cua out_dir), khong vao CWD.
    f = Path(link)
    if not f.is_absolute():
        f = Path(out_dir).parent / f
    try:
        f = f.resolve()
        f.relative_to(Path(out_dir).resolve())
    except (OSError, ValueError):
        return None
    if f.suffix.lower() != ".html" or not f.is_file() or f.stat().st_size > MAX_DINH_KEM:
        return None
    return f


def tin_ket_qua(c: dict, kq: dict, dinh_kem: Path | None = None) -> str:
    dau, chu = TRANG_THAI.get(kq["trang_thai"], ("•", kq["trang_thai"]))
    dong = [f"{dau} {dau_tin(c)} — {chu}", kq.get("tom_tat", "")[:300]]
    if kq.get("link", "").startswith("https://"):
        dong.append(f"Report: {kq['link']}")
    elif dinh_kem:
        # Report HTML dinh kem ngay tin nay; workflow khong tu publish artifact (user chot 01/12/2026).
        dong.append(f"📄 Report: file `{Path(dinh_kem).name}` đính kèm")
    elif kq.get("link"):
        dong.append(f"Report trên máy chạy bot: `{kq['link']}`")
    if kq.get("phut") is not None:
        dong.append(f"{kq['phut']} phút · ${kq.get('chi_phi') or 0:.2f}")
    return "\n".join(d for d in dong if d)


def lua_chon_bug(bugs: list[dict]) -> list[tuple[str, str, str]]:
    """(value, label, description) cho menu chon cua Discord - label/description toi da 100 ky tu."""
    return [(str(i), f"{b['case']} · {b['tieu_de']}"[:100], f"{b['muc_do']} · {b['thuc_te']}"[:100])
            for i, b in enumerate(bugs)]


def tin_bug(bugs: list[dict], chon: list[int] | None = None, c: dict | None = None) -> str:
    """Tin hoi QA review: dau tin co app + link report (user chot 28/10/2026: phai mo duoc report de
    xem), moi bug mot khoi tach dong trong de doc nhanh roi tick ngay tren Discord."""
    c = c or {}
    dong = [f"🐞 **{len(bugs)} bug cần review**" + (f" — {dau_tin(c)}" if c.get("ma") else ""),
            "Tick bug thật trong menu rồi bấm **Log Jira**."]
    link = str(c.get("link_report") or "")
    if link.startswith("https://"):              # duong dan file tren may thi QA khong mo duoc
        dong.append(f"📄 [Mở report]({link})")
    elif link.lower().endswith(".html"):         # publish hong -> bot dinh kem file report vao tin nay
        dong.append(f"📄 Report: file `{link.replace(chr(92), '/').rsplit('/', 1)[-1]}` đính kèm ở tin gốc")
    for i, b in enumerate(bugs):
        dau = "☑" if chon and i in chon else "☐"
        muc = f" · {b['muc_do']}" if b.get("muc_do") else ""
        dong += ["", f"{dau} **{i + 1}. {b['tieu_de'][:150]}**{muc}", f"> Case: `{b['case']}`",
                 f"> Expected: {b['expected'][:150]}", f"> Thực tế: {b['thuc_te'][:200]}"]
    # Tin Discord toi da 2000 ky tu; danh sach dai thi cat (link report o dau tin van con).
    t = "\n".join(dong)
    return t if len(t) <= 1900 else t[:1880] + "\n… (xem report)"


def tin_jira(kq: dict, so_bug: int) -> str:
    so = len([i for i in kq.get("issues") or [] if i.get("key")])
    dau = "✅" if so == so_bug and not kq.get("loi") else "⚠️"
    dong = [f"{dau} Đã log {so}/{so_bug} bug lên Jira"]
    for i in kq.get("issues") or []:
        ghi = f" ({i['ghi_chu']})" if i.get("ghi_chu") else ""
        dong.append(f"• {i['case']} → {i['key'] or 'không tạo'} {i['link']}{ghi}".rstrip())
    if kq.get("sprint"):
        dong.append(kq["sprint"][:300])
    if kq.get("dinh_kem"):
        dong.append(kq["dinh_kem"][:300])
    # Bot da keo vao sprint active ngay sau khi log -> bo luu y "khong co sprint active" cua phien log (da sai).
    if kq.get("luu_y") and not (kq.get("sprint") and "sprint" in kq["luu_y"].lower()):
        dong.append(f"Lưu ý: {kq['luu_y'][:300]}")
    if kq.get("loi"):
        dong.append(f"⛔ Lỗi: {kq['loi'][:300]}")
    if kq.get("chi_phi") is not None:
        dong.append(f"Chi phí: ${kq['chi_phi'] or 0:.2f}")
    return "\n".join(dong)


def tom_tat_dinh_kem(gan: dict[str, int]) -> str:
    """{key: so anh (0 = case khong co anh, -1 = Jira tu choi)} -> mot dong cho tin Discord."""
    if not gan:
        return ""
    co = sum(1 for n in gan.values() if n > 0)
    dong = f"📎 Đính kèm ảnh bug: {co}/{len(gan)} issue"
    khong = [k for k, n in gan.items() if n == 0]
    loi = [k for k, n in gan.items() if n < 0]
    if khong:
        dong += f" · không có ảnh (case chấm bằng log): {', '.join(khong)}"
    if loi:
        dong += f" · Jira từ chối: {', '.join(loi)}"
    return dong


def tin_bao_dev(c: dict, kq: dict, bugs: list[dict]) -> str | None:
    """Tin bao dev cuoi luot log Jira: so bug + link Jira cua project, khong liet ke
    tung bug (dai). None khi khong co issue nao tao duoc -> khong lam phien dev bang tin rong.
    """
    issues = [i for i in kq.get("issues") or []
              if i.get("key") and not i.get("ghi_chu", "").startswith("bỏ qua")]
    if not issues:
        return None
    # Ghi dung nhu dong dau tin build cua dev ("AIP882---AI-Video v4.3.0 (40)") cho dev khoi nham ban.
    ban = f"{c['ma']}---{c['ten']}" if c.get("ten") else c["ma"]
    link = jira_rest.link_project([i.get("link", "") for i in issues])
    return "\n".join([f"🐞 **Nhờ dev check bug** — bản build **{ban} v{c['version']}**",
                      f"Đã log {len(issues)} bug lên Jira: "
                      + (f"<{link}>" if link else ", ".join(i["key"] for i in issues))])
