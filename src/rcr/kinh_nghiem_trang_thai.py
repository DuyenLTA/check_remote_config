"""Trang thai de xuat rut kinh nghiem: `out/kinh-nghiem/de-xuat.json` (ben qua restart, ghi nguyen tu).

{"lan_cuoi": "2026-12-21", "tom_tat": {"ngay", "msg_id", "thread_id"},
 "de_xuat": {id: {...de_xuat, trang_thai: cho|duyet|bo|da_lam, luc, kenh_id, msg_id, ai_bam, luc_bam, ghi_chu_chu}}}

Chong dang lai cung mot van de: dang cho chu bot -> khong dang them; bo -> chan 4 tuan; duyet -> chan 2 tuan
(thoi gian de phien Claude lam xong). da_lam khong chan: neu mau con lap thi de xuat moi, kem ghi chu lan lam truoc.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

log = logging.getLogger("rcr-bot")

THU_MUC = "kinh-nghiem"
FILE = "de-xuat.json"
NGAY = 86400
CHAN_BO = 28 * NGAY
CHAN_DUYET = 14 * NGAY


def duong_dan(out: Path) -> Path:
    return Path(out) / THU_MUC / FILE


def doc(out: Path) -> dict:
    """File thieu / hong -> trang thai rong (bot van chay, chi mat chong lap)."""
    ra = {"lan_cuoi": "", "tom_tat": {}, "de_xuat": {}}
    try:
        d = json.loads(duong_dan(out).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return ra
    except (OSError, ValueError) as e:
        log.warning("doc %s loi: %s", FILE, e)
        return ra
    if isinstance(d, dict):
        ra.update({k: d[k] for k in ra if isinstance(d.get(k), type(ra[k]))})
    return ra


def luu(out: Path, data: dict) -> None:
    """Ghi .tmp roi replace: mat dien giua chung khong de lai file cut."""
    f = duong_dan(out)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)


def cap_nhat(out: Path, de_xuat_id: str, **truong) -> dict | None:
    """Sua mot de xuat, tra ban ghi moi (None neu id khong co). Dong bo, khong await: bam 2 lan khong chen nhau."""
    data = doc(out)
    d = data["de_xuat"].get(de_xuat_id)
    if d is None:
        return None
    d.update(truong)
    luu(out, data)
    return d


def gan(out: Path, de_xuat_id: str | None = None, ban_ghi: dict | None = None, **goc) -> None:
    """Doc lai file ngay truoc khi ghi roi chi dat cac khoa cua minh (khoa cap tren `goc` + 1 de xuat moi).
    Dong bo, khong await giua doc va ghi: nut chu bot bam trong luc job tuan dang cho Discord khong bi ghi de."""
    data = doc(out)
    data.update(goc)
    if de_xuat_id is not None and ban_ghi is not None:
        data["de_xuat"][de_xuat_id] = ban_ghi
    luu(out, data)


def bi_chan(data: dict, dau_van_tay: str, bay_gio: float) -> bool:
    """Cung dau van tay dang cho / moi bo / moi duyet -> khong dang lai."""
    for d in data.get("de_xuat", {}).values():
        if d.get("dau_van_tay") != dau_van_tay:
            continue
        tuoi = bay_gio - float(d.get("luc_bam") or d.get("luc") or 0)
        tt = d.get("trang_thai")
        if tt == "cho" or (tt == "bo" and tuoi < CHAN_BO) or (tt == "duyet" and tuoi < CHAN_DUYET):
            return True
    return False


def lan_da_lam_gan_nhat(data: dict, dau_van_tay: str) -> float | None:
    """Moc gio lan gan nhat de xuat nay duoc danh dau da lam (de ghi 'da lam ma van lap')."""
    moc = [float(d.get("luc_bam") or 0) for d in data.get("de_xuat", {}).values()
           if d.get("dau_van_tay") == dau_van_tay and d.get("trang_thai") == "da_lam"]
    return max(moc) if moc else None
