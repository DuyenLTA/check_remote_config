"""Loc case theo cot "Phạm vi" cua bo TC: chay dien rong chi lay case happy path.

Hai gia tri trong sheet:
  - `Round 1`   : nghiem thu SDK o app dau tien len ban moi -> chay HET (khong loc).
  - `Diện rộng` : app sau, khi round 1 da pass -> chi phan tich hop cua app (happy path).

Chi co mot che do loc (`--dien-rong`), nen khong co tham so "round-1": khong bat gi = chay het.

Tab khong co cot "Phạm vi" (hoac chua ai dien) thi GIU NGUYEN va noi ro trong ghi chu, khong
im lang bo case: tab nhu vay chua duoc phan loai nen khong biet dong nao la happy path.
Case o tab da phan loai nhung de trong o Phạm vi cung duoc giu (chua phan loai != Round 1).
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

DIEN_RONG = "dien rong"
DS_DA_PASS = Path(__file__).parent / "data" / "sdk_da_pass_round1.yaml"


def da_pass_round_1(sdk: str, ds: list | None = None) -> bool:
    """Ban SDK cua app co nam trong danh sach da pass round 1 khong (so ban 3 so, bo hau to alpha)."""
    from .tc_catalog import parse_version
    ban = parse_version(sdk)
    if ban is None:
        return False
    if ds is None:
        import yaml
        ds = yaml.safe_load(DS_DA_PASS.read_text(encoding="utf-8")) or []
    return any(parse_version(str(x)) == ban for x in ds)


def chon_pham_vi(sdk: str, ep_dien_rong: bool, ep_round_1: bool, ds: list | None = None) -> tuple[bool, str]:
    """-> (chay_dien_rong, ghi chu). `--dien-rong` / `--round-1` ep tay; khong ep thi theo danh sach da pass.

    Khong biet ban SDK (de trong) -> Round 1: khong co gi chung to ban nay da nghiem thu.
    """
    if ep_dien_rong and ep_round_1:
        from .models import RcError
        raise RcError("Chọn một trong hai: --dien-rong hoặc --round-1, không bật cùng lúc.")
    if ep_round_1:
        return False, "Phạm vi Round 1 (ép bằng --round-1): chạy hết case"
    if ep_dien_rong:
        return True, "Phạm vi Diện rộng (ép bằng --dien-rong)"
    if da_pass_round_1(sdk, ds):
        return True, f"Phạm vi Diện rộng: SDK {sdk} đã pass round 1 (data/sdk_da_pass_round1.yaml)"
    return False, f"Phạm vi Round 1: SDK {sdk or '?'} chưa pass round 1 → chạy hết case"


def chuan_hoa(text: str) -> str:
    """'Diện rộng' / 'dien  rong' -> 'dien rong'. Bo dau, lower, gop khoang trang."""
    bo_dau = "".join(c for c in unicodedata.normalize("NFD", text or "") if not unicodedata.combining(c))
    return " ".join(bo_dau.replace("đ", "d").replace("Đ", "D").lower().split())


def loc_dien_rong(pairs: list[tuple]) -> tuple[list[tuple], list[str]]:
    """[(ten_tab, Case)] -> (chi case dien rong, ghi chu). Giu nguyen thu tu."""
    tab_co_cot = {tab for tab, c in pairs if chuan_hoa(c.scope)}
    giu: list[tuple] = []
    bo = chua_xep = 0
    for tab, c in pairs:
        phan_loai = chuan_hoa(c.scope)
        if tab not in tab_co_cot:
            giu.append((tab, c))          # tab chua phan loai: khong loc duoc
        elif not phan_loai:
            giu.append((tab, c))
            chua_xep += 1
        elif phan_loai == DIEN_RONG:
            giu.append((tab, c))
        else:
            bo += 1
    notes = [f"Phạm vi Diện rộng: giữ {len(giu)}/{len(pairs)} case (bỏ {bo} case Round 1)"]
    for tab in sorted({t for t, _ in pairs} - tab_co_cot):
        notes.append(f"Tab {tab or '(file một sheet)'} chưa có cột Phạm vi → chạy toàn bộ tab, không lọc được")
    if chua_xep:
        notes.append(f"{chua_xep} case để trống Phạm vi → vẫn chạy (chưa phân loại)")
    return giu, notes
