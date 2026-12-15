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


def _so_sanh(a, b, dang) -> str:
    """' (tuần trước 12%)' - chi khi ca hai tuan deu co so; khong co thi bo, khong in "chua co du lieu"."""
    return f" (tuần trước {dang(b)})" if a is not None and b is not None else ""


def _pt(v) -> str:
    return f"{v * 100:.0f}%"


def _cat(chu: str, toi_da: int = 220) -> str:
    """Mot dong gon cho embed Discord (gioi han 4096 ky tu / embed, toi da 8 de xuat)."""
    chu = " ".join(str(chu).split())
    return chu if len(chu) <= toi_da else chu[: toi_da - 1] + "…"


def tom_tat(tuan_nay: list[dict], tuan_truoc: list[dict], menu_qua_han: int, so_gio: float, de_xuat: list[dict],
            loi_claude: str = "") -> str | None:
    """Tin tong ket tuan doc hieu ngay (user 15/12/2026: bang so do cu "kho nhin, ai ma hieu no lam gi").
    Moi dong noi ro dang do cai gi + so tuyet doi. Tuan khong co luot, khong menu qua han, khong de xuat, khong loi
    -> None: bot khong gui tin."""
    a, b = so_do(tuan_nay), so_do(tuan_truoc)
    if not a["so_luot"] and not menu_qua_han and not de_xuat and not loi_claude:
        return None
    ra = ["Mỗi thứ 2 bot xem lại các lượt test tuần qua để tìm lỗi lặp lại của bot và đề xuất cách sửa."]
    if a["so_luot"]:
        ra.append(f"**Tuần qua:** {a['so_luot']} lượt, {a['so_case']} case.")
        if a["bug_de_xuat"]:
            ra.append(f"• Bug bot đề xuất mà QA bấm *không phải bug*: {a['bug_gia']}/{a['bug_de_xuat']} "
                      f"({_pt(a['ti_le_bug_gia'])}){_so_sanh(a['ti_le_bug_gia'], b['ti_le_bug_gia'], _pt)}")
        if a["ti_le_cham_tay"] is not None:
            ra.append(f"• Case bot không tự chấm được, phải chấm tay: {_pt(a['ti_le_cham_tay'])}"
                      f"{_so_sanh(a['ti_le_cham_tay'], b['ti_le_cham_tay'], _pt)}")
        if a["loi_tool_moi_luot"]:
            ra.append(f"• Tool lỗi giữa lượt: trung bình {a['loi_tool_moi_luot']:.1f} lần mỗi lượt"
                      f"{_so_sanh(a['loi_tool_moi_luot'], b['loi_tool_moi_luot'], lambda v: f'{v:.1f}')}")
        if a["giay_tb_moi_case"] is not None:
            ra.append(f"• Thời gian chạy: trung bình {a['giay_tb_moi_case']:.0f} giây mỗi case"
                      f"{_so_sanh(a['giay_tb_moi_case'], b['giay_tb_moi_case'], lambda v: f'{v:.0f} giây')}")
    else:
        ra.append("**Tuần qua:** bot chưa chạy lượt nào.")
    if menu_qua_han:
        ra.append(f"• Menu bug chờ QA chọn quá {so_gio:g} giờ: **{menu_qua_han}**")
    if de_xuat:
        # Ghi ro tung de xuat ngay trong tin (user 15/12/2026: "de xuat sua 2 la cai gi, sua gi phai noi chu")
        ra.append(f"**Đề xuất sửa ({len(de_xuat)}):**")
        for i, d in enumerate(de_xuat, 1):
            ra.append(f"{i}. {_cat(d.get('van_de', ''))}\n   → Sửa: {_cat(d.get('de_xuat_sua', ''))}")
        ra.append("Bấm *Đồng ý* / *Bỏ* cho từng đề xuất trong thread bên dưới.")
    else:
        ra.append("**Đề xuất sửa:** không có.")
    if loi_claude:
        ra.append(f"⚠️ Bước Claude soát lỗi bị lỗi: {loi_claude}")
    return "\n".join(ra)
