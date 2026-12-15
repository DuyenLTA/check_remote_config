"""Cham lai cac dong checklist Next-Gen ma luong tutorial khong toi (banner / rewarded / native danh sach...).

Bo cham luong chinh gan cung "Khong ap dung - chi co trong app" cho cac dong nay. Sai khi app CO loai do trong
app (AIP805 1.5.0: banner Home, report van ghi "khong co luot hien banner nao", 15/12/2026). Nen chi sua dong
KHONG_AP_DUNG do code cham, theo thu tu:
  1. Log bat ky log-*.txt cua luot co ad_show loai do -> cham bang code nhu luong chinh.
  2. Sheet thong so KT co loai do -> DO_TAY (phai do tay sau Home).
  3. Sheet khong co -> KHONG_AP_DUNG voi ly do cu the; sheet khong doc duoc -> giu ly do cu, ghi ro chua doc sheet.
"""

from __future__ import annotations

from pathlib import Path

from . import sdk_nextgen_cham_ev_3b
from .sdk_nextgen_cham_muc4 import co_collapsible
from .sdk_nextgen_events import doc_events, loc
from .sdk_nextgen_ket import DO_TAY, KHONG_AP_DUNG, KHOP, SAI, kq
from .sdk_nextgen_loai_ad_inapp_tu_sheet import (BANNER, COLLAPSIBLE, NATIVE, NATIVE_LIST, REWARDED, REWARDED_INTER,
                                                 TEN_LOAI, co)

_BANNER = (BANNER, COLLAPSIBLE)            # collapsible cung la banner
_THUONG = (REWARDED, REWARDED_INTER)
# Dong -> (loai sheet can co, ten loai tren report, dinh dang ad_show trong log de cham bang code).
# Native danh sach khong nhan ra duoc tu log (ad_format chi ghi "native") -> chi theo sheet.
DONG = {
    "EV-13": ((NATIVE_LIST,), TEN_LOAI[NATIVE_LIST], ()),
    "HT-08": ((NATIVE_LIST,), TEN_LOAI[NATIVE_LIST], ()),
    "HT-10": ((NATIVE, NATIVE_LIST), TEN_LOAI[NATIVE], ()),
    "EV-20": (_BANNER, TEN_LOAI[BANNER], ("banner",)),
    "EV-21": (_BANNER, TEN_LOAI[BANNER], ("banner",)),
    "HT-01": (_BANNER, TEN_LOAI[BANNER], ("banner",)),
    "HT-02": (_BANNER, TEN_LOAI[BANNER], ("banner",)),
    "HV-09": ((COLLAPSIBLE,), TEN_LOAI[COLLAPSIBLE], ()),
    "EV-23": ((REWARDED,), TEN_LOAI[REWARDED], ("rewarded",)),
    "HV-03": (_THUONG, TEN_LOAI[REWARDED], ("rewarded", "rewarded_interstitial")),
    "HV-04": (_THUONG, TEN_LOAI[REWARDED], ("rewarded", "rewarded_interstitial")),
    "HV-05": ((REWARDED_INTER,), TEN_LOAI[REWARDED_INTER], ("rewarded", "rewarded_interstitial")),
}
CHUA_DOC_SHEET = "chưa đọc được sheet thông số KT"


def doc_log_luot(d: Path) -> dict[str, str]:
    """{ten file: noi dung} moi log-*.txt cua thu muc luot (ca log do tay ghi them vao thu muc)."""
    return {f.name: f.read_text("utf-8", "replace") for f in sorted(Path(d).glob("log-*.txt"))}


def _chuoi_nhieu_log(r: dict, ev_theo_log: dict[str, list], dinh_dang: str) -> dict | None:
    """EV-20 / EV-23: cham chuoi 5 event tren TUNG log rieng (moi file mot phien, gio khong noi nhau)."""
    kq_log = [(ten, sdk_nextgen_cham_ev_3b.chuoi(r["ma"], r["ten"], ev, dinh_dang, "ngoai"))
              for ten, ev in ev_theo_log.items() if loc(ev, "ad_show", thanh_cong=True, dinh_dang=dinh_dang)]
    if not kq_log:
        return None
    sai = [(t, x) for t, x in kq_log if x["ket"] == SAI]
    chon = sai or kq_log
    bang_chung = [f"{t}: {b}" for t, x in chon for b in x["bang_chung"]]
    return kq(r["ma"], r["ten"], SAI if sai else KHOP, " · ".join(f"{t}: {x['ly_do']}" for t, x in chon), bang_chung)


def _theo_log(r: dict, ev_theo_log: dict[str, list], logs: dict[str, str], package: str) -> dict | None:
    """Ket qua cham bang code khi log luot da co loai do; None = log khong co."""
    ma = r["ma"]
    if ma == "HV-09":
        thay = [t for t, text in logs.items() if co_collapsible(text, package)]
        return kq(ma, r["ten"], DO_TAY, f"Có collapsible banner trong {', '.join(thay)} — đo tay") if thay else None
    dd = DONG[ma][2]
    thay = [t for t, ev in ev_theo_log.items() if any(loc(ev, "ad_show", thanh_cong=True, dinh_dang=f) for f in dd)]
    if not thay:
        return None
    if ma in ("EV-20", "EV-23"):
        return _chuoi_nhieu_log(r, ev_theo_log, dd[0])
    if ma == "EV-21":
        # Luot mat mang chi chay o splash, khong toi man co banner -> nhu luong chinh: do tay o man co banner.
        return kq(ma, r["ten"], DO_TAY, f"Có banner hiện trong {', '.join(thay)}; lượt mất mạng chưa tới chỗ xin banner — đo tay ở màn có banner")
    if ma.startswith("HV-0"):
        return kq(ma, r["ten"], DO_TAY, f"Có rewarded hiện trong {', '.join(thay)} — đo tay phần thưởng")
    return kq(ma, r["ten"], DO_TAY, f"Có banner hiện trong {', '.join(thay)} — cần nhìn màn hình, đo tay")


def _theo_sheet(r: dict, loai: dict | None) -> dict:
    can, ten_loai, _ = DONG[r["ma"]]
    if loai is None:
        return {**r, "ly_do": f"{r['ly_do']} — {CHUA_DOC_SHEET}"}
    vi_tri = co(loai, can)
    if not vi_tri:
        return kq(r["ma"], r["ten"], KHONG_AP_DUNG, f"Sheet thông số KT mục ID ads inapp không có {ten_loai}")
    ten, ma_id = vi_tri[0]
    return kq(r["ma"], r["ten"], DO_TAY, f"Sheet thông số KT có {ten} ({ma_id}) — app có {ten_loai} trong app, phải đo tay sau Home",
              [f"{t} | {i}" for t, i in vi_tri])


def sua(ket: list[dict], loai: dict | None, logs: dict[str, str], package: str) -> list[dict]:
    """Chi doi dong trong DONG dang KHONG_AP_DUNG do code cham; dong khac giu nguyen."""
    can_sua = [r for r in ket if r["ma"] in DONG and r["ket"] == KHONG_AP_DUNG and r.get("cham_boi", "code") == "code"]
    if not can_sua:
        return ket
    ev_theo_log = {t: doc_events(text) for t, text in logs.items()}
    moi = {r["ma"]: _theo_log(r, ev_theo_log, logs, package) or _theo_sheet(r, loai) for r in can_sua}
    return [moi.get(r["ma"], r) for r in ket]
