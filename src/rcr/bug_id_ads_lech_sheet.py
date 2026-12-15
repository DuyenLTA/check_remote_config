"""ID ads lech sheet "Check thong so KT" -> nhap bug cho menu bug cua luot (user chot 15/12/2026: "check id ma khong
khop trong sheet thi cung coi la bug").

Doc ket qua audit ID ads (android-ad-audit) bang code, khong qua Claude:
  - `<package>-triage.json`: dong sheet lech da phan loai. Chi lay loai CHAC CHAN lech (ID sheet khong co trong
    APK, sheet trong ma build co, loai "khac"). Loai "co trong build, chua thay app dung" / "chua thay trong log" /
    "APK khong kiem duoc" la luot capture chua toi man - chua chung minh sai, khong thanh bug.
  - `<package>-artifact.html` muc `#leftover`: ID build co ma sheet khong ghi (checklist la chuan, build thua la sai).
Gom theo MUC cua sheet (user 15/12/2026: "khong phai moi dong lech thanh bug, gom theo muc"): moi muc x loai lech
ra 1 nhap bug, ID thua gom 1 bug. QA van tick chon trong menu truoc khi log Jira.
Muc ads IN-APP (user 15/12/2026):
  - Khong ID in-app nao cua sheet co trong build = ban nay khong lam ads in-app -> khong bug (AIP931 1.3.0).
  - Ban da co in-app: sheet ghi ad nao app phai co ad do -> thieu ID la bug "Thieu"; build co ID ma app khong load
    la bug "Thua".
Luong FO / resume: ID co ma chua load la binh thuong (load theo thu tu high -> thuong) -> khong thanh bug.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import audit_tom_tat

LOAI_LECH = ("không có trong build", "sheet trống", "khác")
CO_MA_KHONG_DUNG = "có trong build, chưa thấy app dùng"
LOAI_CHUA_CHUNG_MINH = (CO_MA_KHONG_DUNG, "chưa thấy trong log", "APK không kiểm được (ID nạp lúc chạy)")
_LEFTOVER = re.compile(r'<section id="leftover">(.*?)</section>', re.S)
_CODE = re.compile(r"<code>(ca-app-pub-[0-9]+/[0-9]+)</code>")
# Chip tong ket tung muc tren trang audit: <span class="statchip-name">3. ID ads inapp</span><span class="statchip-frac">0/12</span>
_CHIP = re.compile(r'<span class="statchip-name">([^<]+)</span><span class="statchip-frac">(\d+)/(\d+)</span>')
CASE = "ID-ADS"
TEN_LOAI = {"không có trong build": "Thiếu", "sheet trống": "Sheet trống nhưng build có", "khác": "Lệch"}
TOI_DA_DONG = 30


def la_inapp(muc: str) -> bool:
    return bool(re.search(r"in\s*-?\s*app", muc or "", re.I))


def _file_moi(f: Path, tu_luc: float | None) -> bool:
    try:
        return f.is_file() and (tu_luc is None or f.stat().st_mtime >= tu_luc)
    except OSError:
        return False


def doc(package: str, tu_luc: float | None = None, out: Path | None = None, da_thay: set[str] | None = None) -> dict:
    """-> {"lech": [{loai, section, label, value, note}], "thua": [ID...]} cua audit package (rong khi chua co /
    cu hon `tu_luc`)."""
    trang = audit_tom_tat.trang_audit(package, out)
    ra: dict = {"lech": [], "thua": [], "tong_muc": {}}
    if not trang or not _file_moi(trang, tu_luc):
        return ra
    tri = trang.with_name(f"{package}-triage.json")
    if _file_moi(tri, tu_luc):
        try:
            nhom = (json.loads(tri.read_text("utf-8")).get("triage") or {})
        except (OSError, ValueError):
            nhom = {}
        for loai in (*LOAI_LECH, CO_MA_KHONG_DUNG):
            for d in nhom.get(loai) or []:
                # "co ma chua dung" chi tinh o muc in-app (thua); FO/resume con tuy thu tu load high -> thuong
                if not isinstance(d, dict) or not d.get("label"):
                    continue
                # `da_thay`: ID luot checklist / do tay cung ngay da load (audit_id_thay_o_luot_do) - luot quet chua
                # toi man nhung app co dung that (rewarded man Chat AIP931 15/12/2026) -> khong phai thua.
                if loai == CO_MA_KHONG_DUNG and str(d.get("value") or "") in (da_thay or set()):
                    continue
                if loai != CO_MA_KHONG_DUNG or la_inapp(d.get("section")):
                    ra["lech"].append({"loai": loai, **{k: str(d.get(k) or "") for k in ("section", "label", "value", "note")}})
    try:
        m = _LEFTOVER.search(trang.read_text("utf-8", errors="replace"))
    except OSError:
        m = None
    if m:
        ra["thua"] = sorted(set(_CODE.findall(m.group(1))))
    try:
        ra["tong_muc"] = {ten.strip(): int(tong) for ten, _, tong in _CHIP.findall(trang.read_text("utf-8", errors="replace"))}
    except OSError:
        pass
    return ra


def nhap_bug(package: str, version: str, d: dict) -> list[dict]:
    """Ket qua `doc` -> nhap bug (khuon bot_chay_claude.TRUONG_BUG), MOT bug cho moi muc sheet x loai lech + mot bug
    cho ID thua."""
    pre = f"Bản {version or '?'} ({package}), đối chiếu sheet Check thông số KT với APK + log lượt chạy"
    buoc = "Lấy ID ads trong tab của app ở sheet Check thông số KT → quét ID trong APK đang cài + log lượt chạy"
    nhom: dict[tuple[str, str], list[dict]] = {}
    for x in d.get("lech") or []:
        muc = x["section"] or "khác"
        nhom.setdefault((muc, "thừa" if x["loai"] == CO_MA_KHONG_DUNG else x["loai"]), []).append(x)
    ra = []
    for (muc, loai), ds in nhom.items():
        tong = (d.get("tong_muc") or {}).get(muc)
        if la_inapp(muc) and loai == "không có trong build" and tong and len(ds) >= tong:
            # Khong ID in-app nao cua sheet co trong build = ban nay khong lam ads in-app -> app khong co la dung
            # (AIP931 1.3.0). Ban da co in-app (con ID nao do co trong build) thi sheet ghi ad nao app phai co ad do.
            continue
        ten_muc = re.sub(r"^\d+\.\s*", "", muc)
        bao_nhieu = "toàn bộ" if tong and len(ds) >= tong else f"{len(ds)}"
        dem = f" ({len(ds)}/{tong})" if tong else ""
        if loai == "thừa":
            ra.append({"case": f"{CASE}-{len(ra) + 1:02d}", "muc_do": "Medium",
                       "tieu_de": f"Thừa {bao_nhieu} {ten_muc}: build có ID nhưng app không dùng{dem}",
                       "precondition": pre, "buoc": buoc + " → đi các màn in-app sheet ghi",
                       "expected": f"ID ads mục «{muc}» có trong build thì app phải dùng; không dùng thì bỏ khỏi build",
                       "thuc_te": "Có trong APK nhưng app không load: " + ", ".join(sorted({x["label"] for x in ds}))})
            continue
        ra.append({"case": f"{CASE}-{len(ra) + 1:02d}", "muc_do": "High",
                   "tieu_de": f"{TEN_LOAI.get(loai, 'Lệch')} {bao_nhieu} {ten_muc} so với sheet thông số KT{dem}",
                   "precondition": pre, "buoc": buoc,
                   "expected": f"Mọi ID mục «{muc}» trong sheet có trong build, đúng vị trí",
                   "thuc_te": "Vị trí: " + ", ".join(sorted({x["label"] for x in ds}))})
    if d.get("thua"):
        ra.append({"case": f"{CASE}-{len(ra) + 1:02d}", "muc_do": "Medium",
                   "tieu_de": f"{len(d['thua'])} ID ads trong build không có trong sheet thông số KT",
                   "precondition": pre, "buoc": buoc,
                   "expected": "Build chỉ dùng ID ads có trong sheet (sheet là chuẩn)",
                   "thuc_te": "ID không có trong sheet:\n" + "\n".join(d["thua"][:TOI_DA_DONG])})
    return ra


def gop(bugs: list[dict], them: list[dict], toi_da: int) -> list[dict]:
    """Them nhap bug ID ads vao danh sach bug cua luot, khong trung case, khong vuot `toi_da`."""
    co = {b.get("case") for b in bugs}
    bugs = [b for b in bugs if not str(b.get("case") or "").startswith(CASE)]   # chay lai: thay ban cu
    co = {b.get("case") for b in bugs}
    return (list(bugs) + [b for b in them if b["case"] not in co])[:toi_da]
