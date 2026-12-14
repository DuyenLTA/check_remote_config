"""Gom mau lap tu `out/tin-hieu-luot.jsonl` - thuan Python, khong AI, khong mang.

Mot mau chi duoc giu khi lap lai o >= NGUONG_LUOT luot khac nhau (msg_id khac nhau): mot lan don le la nhieu,
hai lan tro len moi la quy luat. Cat o TOI_DA_MAU de nguoi / Claude doc sau chi nhan phan dang chu y, kem `vi_du`
goc de thay duoc mau co gom nham hay khong.
"""

from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

from .tin_hieu_luot import FILE

NGUONG_LUOT = 2
TOI_DA_MAU = 20
TOI_DA_VI_DU = 5
CAT_KHOA = 80
CHUA_RO = {"NEEDS_HUMAN", "NOT_VERIFIABLE"}
# Case "cham": khoa theo ma+case (cung case o app khac nhau thi khong phai mot quy luat; case nao cung nam top cham
# moi tuan thi ten case chi la noi dung ban chat) va chi dem khi vuot HE_SO_CHAM lan trung vi cua luot do VA
# > GIAY_CHAM_TOI_THIEU. Khong co nguong thi top-N cham nhat cua luot nao cung vao mau, tuan nao cung lap lai.
HE_SO_CHAM = 2
GIAY_CHAM_TOI_THIEU = 180

_TRONG_NGOAC = re.compile(r"\"[^\"]*\"|'[^']*'")
_HEX_DAI = re.compile(r"\b0x[0-9a-f]+\b|\b[0-9a-f]{8,}\b")
_CO_SO = re.compile(r"\b\w*\d\w*\b")           # so, serial, version, ten co chu so: khac may thi khac gia tri
_KHOANG = re.compile(r"\s+")


def chuan_ly_do(s) -> str:
    """Khoa nhom: bo phan thay doi moi lan (chuoi trong ngoac kep, hex, so / serial) de 2 loi cung loai trung khoa."""
    t = _TRONG_NGOAC.sub(" ", str(s or "").lower())
    t = _HEX_DAI.sub(" ", t)
    t = _CO_SO.sub(" ", t)
    return _KHOANG.sub(" ", t).strip()[:CAT_KHOA].strip()


def doc_co_hong(out: Path, tu: float = 0, den: float | None = None) -> tuple[list[dict], int]:
    """Doc cac dong co `luc` trong [tu, den). Dong JSON hong / khong phai object bi bo va duoc dem lai."""
    path = Path(out) / FILE
    if not path.exists():
        return [], 0
    ra, hong = [], 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            if not ln.strip():
                continue
            try:
                d = json.loads(ln)
            except ValueError:
                hong += 1
                continue
            luc = d.get("luc") if isinstance(d, dict) else None
            if not isinstance(luc, (int, float)):
                hong += 1
                continue
            if luc >= tu and (den is None or luc < den):
                ra.append(d)
    return ra, hong


def doc(out: Path, tu: float = 0, den: float | None = None) -> list[dict]:
    return doc_co_hong(out, tu, den)[0]


def luot_cua(d: dict) -> str:
    """Dinh danh 1 luot. Dong khong co msg_id (job tay) lay ma+version+luc de khong bi gop nham vao nhau."""
    if d.get("msg_id") is not None:
        return str(d["msg_id"])
    return f"{d.get('ma', '')}|{d.get('version', '')}|{d.get('luc', '')}"


def _danh_sach(v) -> list[dict]:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _case_cham(ds) -> list[tuple[str, float]]:
    """(case, giay) cua cac case vuot ca hai nguong trong danh sach cham nhat cua 1 luot."""
    ok = [(str(c[0]), float(c[1])) for c in ds if isinstance(c, list) and len(c) > 1 and c[0]
          and isinstance(c[1], (int, float))] if isinstance(ds, list) else []
    if not ok:
        return []
    trung_vi = statistics.median(g for _, g in ok)
    return [(c, g) for c, g in ok if g > HE_SO_CHAM * trung_vi and g > GIAY_CHAM_TOI_THIEU]


def _su_kien(d: dict):
    """Sinh (loai, khoa, case, tab, trich) cho tung dong tin hieu."""
    kieu = d.get("loai")
    if kieu == "menu_bug":
        chon = set(d.get("chon") or [])
        for b in _danh_sach(d.get("de_xuat")):
            if b.get("case") in chon:
                continue
            yield "bug_gia_case", b.get("case"), b.get("case"), b.get("tab"), b.get("expected")
            yield "bug_gia_expected", chuan_ly_do(b.get("expected")), b.get("case"), b.get("tab"), b.get("expected")
    elif kieu == "luot":
        may = d.get("ten_may") or ""
        for c in _danh_sach(d.get("can_nguoi")):
            yield "can_nguoi", chuan_ly_do(c.get("ly_do")), c.get("case"), c.get("tab"), c.get("ly_do")
        for c in _danh_sach(d.get("cham_tay")):
            vt, v = c.get("v_truoc"), c.get("v")
            if {vt, v} == {"PASS", "FAIL"}:
                yield "cham_tay_lech", f"{vt}->{v}", c.get("case"), "", f"tool {vt}, nguoi {v}"
            elif vt in CHUA_RO:       # app luot cham tay khong ghi ly do: gom theo case de van thay case hay phai nhin
                yield "can_nguoi", f"cham tay {vt.lower()}: {c.get('case')}", c.get("case"), "", vt
        for c in _danh_sach(d.get("loi_chay")):
            yield "loi_tool", f"{chuan_ly_do(c.get('loi'))} | {may}", c.get("case"), "", c.get("loi")
        for k in d.get("ad_click") or []:
            yield "loi_tool", f"ad_click | {may}", k, "", "ad_click"
        for c in _danh_sach(d.get("blocked")):
            yield "blocked", chuan_ly_do(c.get("ly_do")), c.get("case"), "", c.get("ly_do")
        for case, giay in _case_cham(d.get("giay_cham_nhat")):
            yield "cham_nhat", f"{d.get('ma', '')}|{case}", case, "", f"{giay:g}s"
    elif kieu == "verify":
        for u in _danh_sach(d.get("dong")):
            if u.get("ket") == "giu":
                yield "verify_giu", chuan_ly_do(u.get("ly_do")), u.get("case"), "", u.get("ly_do")


def gom_mau(dong: list[dict]) -> list[dict]:
    """Mau = {id, loai, khoa, so_lan, so_luot, vi_du}. Chi mau co so_luot >= NGUONG_LUOT, toi da TOI_DA_MAU."""
    nhom: dict[tuple, dict] = {}
    for d in dong:
        if not isinstance(d, dict):
            continue
        for loai, khoa, case, tab, trich in _su_kien(d):
            if not khoa:
                continue
            n = nhom.setdefault((loai, khoa), {"so_lan": 0, "luot": set(), "vi_du": [], "thay": set()})
            n["so_lan"] += 1
            n["luot"].add(luot_cua(d))
            vd = {"ma": d.get("ma", ""), "version": d.get("version", ""), "case": case or "", "tab": tab or "",
                  "trich": " ".join(str(trich or "").split())[:120]}
            dau = tuple(vd.values())
            if len(n["vi_du"]) < TOI_DA_VI_DU and dau not in n["thay"]:
                n["thay"].add(dau)
                n["vi_du"].append(vd)
    mau = [{"loai": loai, "khoa": khoa, "so_lan": n["so_lan"], "so_luot": len(n["luot"]), "vi_du": n["vi_du"]}
           for (loai, khoa), n in nhom.items() if len(n["luot"]) >= NGUONG_LUOT]
    # thu tu co dinh (so_lan giam, roi loai / khoa) de id M01.. on dinh giua cac lan chay cung du lieu
    mau.sort(key=lambda m: (-m["so_lan"], -m["so_luot"], m["loai"], m["khoa"]))
    return [{"id": f"M{i:02d}", **m} for i, m in enumerate(mau[:TOI_DA_MAU], 1)]
