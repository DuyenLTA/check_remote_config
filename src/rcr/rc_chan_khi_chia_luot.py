"""Chot chan: khong duoc `dat` / `tra_het` Remote Config khi mot luot chia nhieu may dang song cho project do.

Hai ham do go MOI key cua dieu kien `testvsl`, ke ca key may khac dang giu giua case. Khi chia, moi may chi gan / go
dung key cua minh duoi khoa RC (khoa_rc). Chot nay nam o ham cap thap nhat nen phu moi duong goi: tien trinh trong
luot chia (helper, leader), va ca lenh rcr-check khac cua cung app chay song song (Claude chay lai mot case).
"""

from __future__ import annotations

import json

from .models import RcError


def _luot_song_cua(project: str) -> str:
    """Ten thu muc luot chia con song ma project RC trung; "" neu khong co."""
    from . import chia_luot_hang, khoa_rc

    goc = khoa_rc.OUT / "chia-luot"
    if not goc.is_dir():
        return ""
    for d in sorted(p for p in goc.iterdir() if (p / "queue.json").is_file()):
        try:
            if not chia_luot_hang.con_song(d):
                continue
        except OSError:
            continue
        try:
            meta = json.loads((d / "queue.json").read_text(encoding="utf-8")).get("meta") or {}
        except (OSError, ValueError):
            return d.name          # luot song ma khong doc duoc meta: thua con hon go nham key dang dung
        if (meta.get("rc_project") or project) == project:
            return d.name
    return ""


def kiem_tra(project: str, ham: str) -> None:
    """Raise RcError neu tien trinh nay dang chia luot, hoac co luot chia song cung project RC."""
    from . import khoa_rc

    if khoa_rc.dang_chia():
        raise RcError(f"{ham} Remote Config {project} bị chặn: đang chia lượt nhiều máy, chỉ được gỡ key của chính máy "
                      "này (khoa_rc), gỡ hết sẽ làm hỏng case của máy khác")
    song = _luot_song_cua(project)
    if song:
        raise RcError(f"{ham} Remote Config {project} bị chặn: lượt chia nhiều máy `{song}` đang chạy cùng app, "
                      "gỡ hết điều kiện testvsl sẽ làm hỏng case của các máy đó. Chờ lượt đó xong rồi chạy lại")
