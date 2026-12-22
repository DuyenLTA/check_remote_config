"""Gom case FAIL cung mot loi thanh MOT muc bug (user chot 22/12/2026: "FAIL nao cung 1 loi thi gom vao 1 bug").

"Cung loi" xac dinh bang CHU KY tat dinh cua record FAIL trong file luot, khong qua model:
  - Record co dong checklist ghi `<ma> Sai` (vd `HT-01 Sai`, `EV-10 Sai`): chu ky = tung ma muc Sai (`muc:HT-01`).
  - Con lai: moi menh de cua dong FAIL (`lines[].r` tach theo `;`) chuan hoa - chu thuong, bo so do / thoi gian /
    id che (`*****968`, `trang 3`, `502`), giu ten ad unit va chu chi kieu sai (`clause:...`).
Hai record cung loi khi chung co it nhat mot chu ky. Khac man / khac unit / khac kieu sai (request khi khong duoc
request vs khong request) -> chu ky khac nen KHONG gom.
"""

from __future__ import annotations

import re

from .bot_verify_jira import loai_case

_MA_SAI = re.compile(r"([A-Za-z]{1,4}-\d{1,3})\s+Sai")
_ID_CHE = re.compile(r"\*{2,}\d+")
_SO_RIENG = re.compile(r"\b\d+(?:[.,:]\d+)*\b")
MIN_CLAUSE = 12          # menh de qua ngan (vd "khong crash") khong du de coi la cung loi


def muc_sai(r: dict) -> set[str]:
    """Ma muc checklist ghi `Sai` tren dong FAIL cua record."""
    return {m.upper() for ln in r.get("lines") or [] if ln.get("v") == "FAIL"
            for m in _MA_SAI.findall(str(ln.get("r") or ""))}


def _chuan_hoa(s: str) -> str:
    s = _ID_CHE.sub("", str(s or "").casefold())
    s = _SO_RIENG.sub("#", s)
    return " ".join(re.sub(r"[`'\"()]", " ", s).split())


def chu_ky(r: dict) -> set[str]:
    """Tap chu ky cua record FAIL (rong khi khong co dong FAIL nao co chu)."""
    ma = muc_sai(r)
    if ma:
        return {f"muc:{m}" for m in ma}
    ra = set()
    for ln in r.get("lines") or []:
        if ln.get("v") != "FAIL":
            continue
        for mdc in str(ln.get("r") or "").split(";"):
            c = _chuan_hoa(mdc)
            if len(c) >= MIN_CLAUSE:
                ra.add(f"clause:{c}")
    return ra


def loai_record(r: dict) -> str | None:
    """Loai case cua record (`bot_verify_jira.loai_case`): TC / checklist / IAA... chay lai bang lenh khac nhau nen
    khong bao gio gom khac loai (verify chi chay lai case cung loai voi case chinh cua bug)."""
    return loai_case(str(r.get("key") or r.get("label") or ""))


def gom(ban_ghi: list[dict]) -> list[list[dict]]:
    """Nhom record cung loi (chung chu ky VA cung loai case, bac cau); giu thu tu xuat hien. Record khong chu ky dung mot minh."""
    cha = list(range(len(ban_ghi)))

    def tim(i: int) -> int:
        while cha[i] != i:
            cha[i] = cha[cha[i]]
            i = cha[i]
        return i

    gap: dict[tuple, int] = {}
    for i, r in enumerate(ban_ghi):
        for k in chu_ky(r):
            j = gap.setdefault((loai_record(r), k), i)
            cha[tim(i)] = tim(j)
    nhom: dict[int, list[dict]] = {}
    for i, r in enumerate(ban_ghi):
        nhom.setdefault(tim(i), []).append(r)
    return list(nhom.values())


def tieu_de_loi_chung(nhom: list[dict]) -> str:
    """Mo ta loi chung cua nhom: ma muc Sai, hoac menh de FAIL (nguyen van) cua record dau ma record khac cung co."""
    if all(muc_sai(r) for r in nhom):
        chung = set.intersection(*(muc_sai(r) for r in nhom))
        return "Checklist " + ", ".join(sorted(chung or muc_sai(nhom[0]))) + " Sai"
    cac = [chu_ky(r) for r in nhom]
    chung = set.intersection(*cac) if cac else set()
    for ln in nhom[0].get("lines") or []:
        if ln.get("v") != "FAIL":
            continue
        for mdc in str(ln.get("r") or "").split(";"):
            if f"clause:{_chuan_hoa(mdc)}" in chung:
                return " ".join(mdc.split())[:200]
    return ""
