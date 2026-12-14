"""4 so do tuan tinh thang tu dong tin hieu (khong AI): ti le bug gia, % case cham tay, loi tool / luot, giay TB / case.

Mau so = 0 -> None (hien "chua co du lieu"), khong bao gio chia cho 0 va khong bao 0% gia khi that ra chua do gi.
"""

from __future__ import annotations

TRONG = "chưa có dữ liệu"
NGAY_GIAY = 86400


def _ti(tu, mau):
    return tu / mau if mau else None


def so_do(dong: list[dict]) -> dict:
    de_xuat = chon = so_luot = so_case = loi = case_tay = 0
    giay_x_case = case_co_giay = 0.0
    for d in dong:
        kieu = d.get("loai")
        if kieu == "menu_bug":
            ds = d.get("de_xuat") or []
            de_xuat += len(ds)
            chon += min(len(d.get("chon") or []), len(ds))
        elif kieu == "luot":
            so_luot += 1
            n = d.get("so_case") or 0
            so_case += n
            loi += len(d.get("loi_chay") or [])
            tay = {c.get("case") for k in ("cham_tay", "can_nguoi") for c in (d.get(k) or []) if isinstance(c, dict)}
            case_tay += min(len(tay), n) if n else 0
            if n and (d.get("giay_tb") or 0) > 0:
                giay_x_case += d["giay_tb"] * n
                case_co_giay += n
    return {"so_luot": so_luot, "so_case": so_case, "bug_de_xuat": de_xuat, "bug_gia": de_xuat - chon,
            "ti_le_bug_gia": _ti(de_xuat - chon, de_xuat), "ti_le_cham_tay": _ti(case_tay, so_case),
            "loi_tool_moi_luot": _ti(loi, so_luot), "giay_tb_moi_case": _ti(giay_x_case, case_co_giay)}


def chia_tuan(dong: list[dict], now: float, ngay: int = 7) -> tuple[list[dict], list[dict]]:
    """(tuan nay, tuan truoc) tu cung 1 danh sach: [now-ngay, now) va [now-2*ngay, now-ngay). Khong luu trang thai."""
    moc, dau = now - ngay * NGAY_GIAY, now - 2 * ngay * NGAY_GIAY
    return ([d for d in dong if moc <= d.get("luc", 0) < now],
            [d for d in dong if dau <= d.get("luc", 0) < moc])


def _fmt(v, kieu: str) -> str:
    if v is None:
        return TRONG
    return {"%": f"{v * 100:.1f}%", "s": f"{v:.1f}s"}.get(kieu, f"{v:.2f}")


def _delta(a, b, kieu: str) -> str:
    if a is None or b is None:
        return "—"
    d = a - b
    if kieu == "%":
        return f"{d * 100:+.1f} điểm %"
    return f"{d:+.1f}s" if kieu == "s" else f"{d:+.2f}"


_DONG = (("Tỉ lệ bug giả", "ti_le_bug_gia", "%"), ("% case cần chấm tay", "ti_le_cham_tay", "%"),
         ("Lỗi tool / lượt", "loi_tool_moi_luot", "n"), ("Giây TB / case", "giay_tb_moi_case", "s"))


def bang(tuan_nay: list[dict], tuan_truoc: list[dict], menu_chua_duyet: int | None = None) -> str:
    """Bang chu 4 so do (+ menu chua duyet neu bot truyen vao - lay tu hang cho, khong tu jsonl)."""
    a, b = so_do(tuan_nay), so_do(tuan_truoc)
    ra = ["Số đo | Tuần này | Tuần trước | Chênh"]
    for ten, k, kieu in _DONG:
        ra.append(f"{ten} | {_fmt(a[k], kieu)} | {_fmt(b[k], kieu)} | {_delta(a[k], b[k], kieu)}")
    if menu_chua_duyet is not None:
        ra.append(f"Menu bug chưa duyệt | {menu_chua_duyet} | — | —")
    ra.append(f"({a['so_luot']} lượt / {a['so_case']} case tuần này, {b['so_luot']} lượt / {b['so_case']} case tuần trước)")
    return "\n".join(ra)
