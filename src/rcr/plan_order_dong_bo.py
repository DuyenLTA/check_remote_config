"""So ORDER voi PLAN tuan -> danh sach thao tac chinh xac (sua o, chen dong), roi cho `plan_order_ghi` ghi.

User chot 15/12/2026: chi duoc ghi 6 cot Loại dự án / OS / Tên dự án / App version / Detail / Ưu tiên cua dong Android;
khong dung vao STT, PIC, Trạng thái, Dev done, cot release, dong iOS / Web, phan Report. Khop theo (ma app, X.Y.Z).
Dong plan co ma + version khong co trong ORDER: KHONG xoa, chi bao "plan có, order không có".
"""

from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

from . import plan_order_doc, plan_order_doc_qua_claude, plan_order_ghi, plan_order_plan_doc, plan_tuan, plan_tuan_ghi, tc_source
from .cau_hinh_bot import env
from .models import RcError
from .plan_order_doc import gon, so_chuan

LOAI, OS = "VSL - Android", "Android"


SO_COT_PLAN = 13     # A..M: STT -> "Vấn đề phát sinh"; dong moi chep dinh dang ca hang nay tu dong ngay tren


def _cot_a1(i: int) -> str:
    from openpyxl.utils import get_column_letter
    return get_column_letter(i + 1)


def _gia_tri_uu(uu: str):
    return int(uu) if uu.isdigit() else uu


def _sua(d: dict, o: dict, cot: dict) -> list[dict]:
    """Cac o can ghi cua dong plan `d` khop dong order `o`: {o, cu, moi}. So sanh sau khi gon khoang trang / xuong dong."""
    ghi = []
    n = d["dong"]
    if not d["loai"]:
        ghi.append({"o": f"{_cot_a1(cot['loai'])}{n}", "cu": "", "moi": LOAI})
    if not d["os"]:
        ghi.append({"o": f"{_cot_a1(cot['os'])}{n}", "cu": "", "moi": OS})
    if o["detail"] and gon(d["detail"]) != gon(o["detail"]):
        ghi.append({"o": f"{_cot_a1(cot['detail'])}{n}", "cu": d["detail"], "moi": o["detail"]})
    # Order trong o Uu tien Test thi khong xoa uu tien QA da dien.
    if o["uu_tien"] and so_chuan(d["uu_tien"]) != o["uu_tien"]:
        ghi.append({"o": f"{_cot_a1(cot['uu'])}{n}", "cu": d["uu_tien"], "moi": _gia_tri_uu(o["uu_tien"])})
    return ghi


def _dong_moi(o: dict, hang: int, cot: dict) -> dict:
    """Dong plan moi o hang `hang`: 6 o -> cac doan cot lien tiep {khoang A1, values} (it lenh update_values nhat)."""
    gt = {cot["loai"]: LOAI, cot["os"]: OS, cot["ten"]: o["ma"], cot["ver"]: o["version"], cot["detail"]: o["detail"]}
    if o["uu_tien"]:
        gt[cot["uu"]] = _gia_tri_uu(o["uu_tien"])
    chi_so, doan = sorted(gt), []
    for i in chi_so:
        if doan and doan[-1][-1] == i - 1:
            doan[-1].append(i)
        else:
            doan.append([i])
    return {"ma": o["ma"], "version": o["version"], "hang": hang, "o": {i: gt[i] for i in chi_so},
            "ghi": [{"khoang": f"{_cot_a1(d[0])}{hang}:{_cot_a1(d[-1])}{hang}", "values": [[gt[i] for i in d]]} for d in doan]}


def tinh(order: dict, plan: dict) -> dict:
    """-> {sua: [{dong, ma, version, kiem, ghi}], them: {sau_dong, ma_sau, dong: [...]} | None, chi_plan: [str], co_viec}."""
    cot = plan["cot"]
    theo_khoa: dict[tuple[str, str], dict] = {}
    for d in plan["dong"]:
        if d["kieu"] in ("android", "trong") and d["ma"]:
            for v in d["versions"]:
                theo_khoa.setdefault((d["ma"], v), d)
    sua, them, thay = [], [], set()
    for o in order["dong"]:
        d = theo_khoa.get((o["ma"], o["version"]))
        if d is None:
            them.append(o)
            continue
        thay.add(d["dong"])
        ghi = _sua(d, o, cot)
        if ghi:
            ten_cot = {_cot_a1(cot[k]): t for k, t in (("loai", "Loại dự án"), ("os", "OS"), ("detail", "Detail"), ("uu", "Ưu tiên"))}
            sua.append({"dong": d["dong"], "ma": o["ma"], "version": o["version"],
                        "truong": [ten_cot[g["o"].rstrip("0123456789")] for g in ghi],
                        "kiem": {"ten": f"{_cot_a1(cot['ten'])}{d['dong']}", "ver": f"{_cot_a1(cot['ver'])}{d['dong']}"},
                        "ghi": ghi})
    khoa_order = {(o["ma"], o["version"]) for o in order["dong"]}
    chi_plan = [f"{d['ma']} {', '.join(d['versions']) or '?'}" for d in plan["dong"]
                if d["kieu"] == "android" and d["ma"] and not any((d["ma"], v) in khoa_order for v in d["versions"])]
    them_kh = None
    if them:
        sau = plan["cuoi_android"] or plan["cuoi_muc"]
        ma_sau = next((d["ma"] for d in plan["dong"] if d["dong"] == sau), "")
        them_kh = {"sau_dong": sau, "ma_sau": ma_sau,
                   "dong": [_dong_moi(o, sau + 1 + i, cot) for i, o in enumerate(them)]}
    return {"sua": sua, "them": them_kh, "chi_plan": chi_plan, "co_viec": bool(sua or them_kh)}


def ke_hoach(out_dir, ngay: dt.date | None = None, chay=subprocess.run) -> dict:
    """Tai ORDER + PLAN (xlsx), tinh thao tac. Khong goi Claude, khong ghi gi. Thieu tab o mot trong hai sheet ->
    `lydo` + khong co viec. Tra them `sheet_id` (plan) de ghi, `tab` (plan), `tab_order`."""
    link = env(plan_tuan.ENV)
    m = tc_source.SHEET_RE.search(link or "")
    if not m:
        raise RcError(f"chưa cấu hình {plan_tuan.ENV}")
    ngay = ngay or dt.date.today()
    link_o = plan_order_doc.link_order(env(plan_order_doc.ENV))
    try:
        order_xlsx = tc_source.tai_ve(link_o, out_dir)
    except RcError as exc:
        # Sheet order rieng tu (401): doc qua Claude (chi tool doc) thay vi tai xlsx an danh.
        try:
            order_xlsx = plan_order_doc_qua_claude.doc_qua_claude(tc_source.SHEET_RE.search(link_o).group(1), ngay, out_dir, chay)
        except (RcError, AttributeError) as exc2:
            raise RcError(f"không đọc được sheet order: {exc}; qua Claude: {exc2}") from None
    order = plan_order_doc.doc_order(order_xlsx, ngay)
    base = {"sheet_id": m.group(1), "tab_order": order["tab"], "tab": None, "sua": [], "them": None, "chi_plan": [],
            "co_viec": False, "lydo": order["lydo"], "bo_qua_0": order["bo_qua_0"], "so_dong_order": len(order["dong"])}
    if order["lydo"]:
        return base
    plan = plan_order_plan_doc.doc_plan(plan_tuan.tai(link, out_dir), ngay)
    if plan["tab"] is None:
        return {**base, "lydo": plan["lydo"]}
    return {**base, "tab": plan["tab"], **tinh(order, plan), "dong_tieu_de": plan["dong_tieu_de"],
            "cuoi_muc": plan["cuoi_muc"], "cot_ten": plan["cot"]["ten"], "cot_ver": plan["cot"]["ver"],
            "so_cot": max(SO_COT_PLAN, max(plan["cot"].values()) + 1)}


def dong_bo(out_dir: Path, ngay: dt.date | None = None, chay=subprocess.run) -> dict:
    """Dong bo that: ke hoach + (neu co viec) Claude ghi. Cong tat RC_PLAN_TUAN_GHI=0 / thieu plan -> RcError."""
    if not plan_tuan_ghi.bat():
        raise RcError(f"đồng bộ plan đang tắt ({plan_tuan_ghi.ENV_TAT}=0 hoặc chưa cấu hình {plan_tuan.ENV})")
    kh = ke_hoach(out_dir, ngay, chay)
    if kh["co_viec"]:
        plan_order_ghi.ghi(kh, chay)
    return kh


def tom_tat_viec(kh: dict) -> str:
    """'sửa 2 dòng, thêm 1 dòng' (rong khi khong co viec)."""
    p = []
    if kh["sua"]:
        p.append(f"sửa {len(kh['sua'])} dòng")
    if kh["them"]:
        p.append(f"thêm {len(kh['them']['dong'])} dòng")
    return ", ".join(p)
