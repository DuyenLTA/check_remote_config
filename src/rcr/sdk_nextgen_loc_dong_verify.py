"""Report checklist Next-Gen cua luot verify chi hien dong can xem.

`rcr-sdk-check` thu log mot lan roi cham ca checklist (32+ dong) tu log do, nen report luot verify co ca dong khong
lien quan toi bug dang verify -> QA tuong bot chay lai ca tab. Luot verify: report chi giu dong cua bug (env
`RCR_VERIFY_CASE_BUG` bot dat) + dong anh huong Claude khai bang `--dong`. `ket-qua.json` van giu du moi dong
(cham lai / gop luot can du), chi report bi loc. Danh sach dong luu trong meta `chi_dong` de `--cham-tay` /
`--cham-lai` dung lai report van giu bo loc.
"""

from __future__ import annotations

import os

from . import verify_anh_huong


def chot(data: dict, them: str = "") -> dict:
    """Ghi meta `chi_dong` = dong da luu + case bug (env) + `--dong`. Khong phai luot verify, khong co --dong: giu nguyen."""
    meta = data.setdefault("meta", {})
    ds = list(meta.get("chi_dong") or [])
    ds += [c for c in os.environ.get(verify_anh_huong.ENV_CASE_BUG, "").split(",")]
    ds += [c for c in (them or "").split(",")]
    sach = sorted({c.strip() for c in ds if c and c.strip()})
    if sach:
        meta["chi_dong"] = sach
    return data


def cho_report(data: dict) -> dict:
    """Ban sao data cho report: chi dong trong `chi_dong`. Khong khop dong nao (bug khong thuoc checklist) -> du dong."""
    can = {verify_anh_huong.khoa(c) for c in (data.get("meta") or {}).get("chi_dong") or []}
    if not can:
        return data
    giu = [r for r in data.get("ket_qua") or [] if verify_anh_huong.khoa(r.get("ma")) in can]
    if not giu:
        return data
    return {**data, "ket_qua": giu}
