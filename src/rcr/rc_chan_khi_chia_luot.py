"""Chot chan: khong duoc `dat` / `tra_het` Remote Config khi mot luot chia nhieu may dang song cho project do.

Hai ham do go MOI key cua dieu kien `testvsl`, ke ca key may khac dang giu giua case. Khi chia, moi may chi gan / go
dung key cua minh duoi khoa RC (khoa_rc). Chot nay nam o ham cap thap nhat nen phu moi duong goi: tien trinh trong
luot chia (helper, leader), va ca lenh rcr-check khac cua cung app chay song song (Claude chay lai mot case).
"""

from __future__ import annotations

import json
import time

from .models import RcError

LAN_DOC = 5
NGHI_DOC_S = 0.1


def _doc_meta(d) -> dict | None:
    """Meta cua luot; None neu van khong doc duoc sau vai lan thu. queue.json duoc thay bang os.replace nen tren
    Windows doc trung luc thay co the bi PermissionError thoang qua: thu lai truoc khi ket luan."""
    for lan in range(LAN_DOC):
        try:
            return json.loads((d / "queue.json").read_text(encoding="utf-8")).get("meta") or {}
        except (OSError, ValueError):
            if lan < LAN_DOC - 1:
                time.sleep(NGHI_DOC_S)
    return None


def _luot_song_cua(project: str) -> str:
    """Ten thu muc luot chia con song ma project RC trung; "" neu khong co."""
    from . import chia_luot_hang, khoa_rc

    goc = khoa_rc.OUT / "chia-luot"
    if not goc.is_dir():
        return ""
    for d in sorted(p for p in goc.iterdir() if (p / "queue.json").is_file()):
        try:
            # Leader chet / bo cuoc ma helper van chay don vi cua no: van la luot song (helper dang giu key RC).
            if not (chia_luot_hang.con_song(d) or chia_luot_hang.co_don_vi_dang_giu(d)):
                continue
        except OSError:
            continue
        meta = _doc_meta(d)
        if meta is None:
            return d.name          # luot song ma khong doc duoc meta: thua con hon go nham key dang dung
        if "rc_project" not in meta:
            return d.name          # meta cu khong ghi project: khong biet thuoc project nao -> chan cho an toan
        if meta["rc_project"] == "":
            continue               # luot ban debug (khong qua Firebase): khong dung toi project release nao
        if meta["rc_project"] == project:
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
