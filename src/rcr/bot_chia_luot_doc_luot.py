"""Doc cac luot chia con song do bot chay (file tro cua leader + hang don vi), cho bot_chia_luot."""

from __future__ import annotations

import json
from pathlib import Path

from . import chia_luot_hang, chia_luot_leader


def _dem_case(thu_muc: Path) -> tuple[int, int, int]:
    """(case xong, tong case, case dang cho): tien do va nguong moi helper tinh theo CASE, don vi (chuoi) khong co
    nghia voi nguoi xem."""
    don_vi = chia_luot_hang._doc(thu_muc)["don_vi"]
    dem = lambda tt: sum(len(u["keys"]) for u in don_vi if u["trang_thai"] == tt)  # noqa: E731
    return dem("xong"), sum(len(u["keys"]) for u in don_vi), dem("cho")


def luot_dang_chay(bot) -> list[dict]:
    """Luot chia con song do bot chay: [{dir, package, serial, msg_id, tien_do, case_xong, case_tong, case_cho}]. Doc file tro
    cua leader; bo qua luot cua may khong thuoc bot (chay tay: khong co version / loai ban de cai cho helper)."""
    ra = []
    for p in sorted(chia_luot_leader._thu_muc_goc().glob("dang-chay-*.json")):
        try:
            tro = json.loads(p.read_text(encoding="utf-8"))
            thu_muc, serial = Path(tro["dir"]), str(tro["serial"])
            msg_id = bot.ban.get(serial)
            if msg_id is None or not chia_luot_hang.con_song(thu_muc):
                continue
            xong, tong, cho = _dem_case(thu_muc)
            ra.append({"dir": thu_muc, "package": str(tro["package"]), "serial": serial, "msg_id": msg_id,
                       "tien_do": chia_luot_hang.tien_do(thu_muc), "case_xong": xong, "case_tong": tong, "case_cho": cho})
        except (OSError, ValueError, KeyError, TypeError):
            continue          # file dang ghi do / luot vua ket thuc: nhip sau doc lai
    return ra
