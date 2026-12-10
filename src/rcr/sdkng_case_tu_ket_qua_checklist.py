"""Case SDKNG-* cua tab TC 3.7.2 lay ket qua tu checklist Next-Gen (`rcr-sdk-check`) cung build.

Tab "TC SDK 3.7.2" co 46 case SDKNG la chinh checklist Next-Gen viet lai thanh TC. Tool bo TC khong tu chay duoc
(khong co cap key=value RC) nen chung len report NEEDS_HUMAN, con ket qua that nam o report checklist rieng
(user 10/12/2026: "trong tab sdk 3.7.2 cung co next gen roi ma no lai bo qua"). Lenh nay dien ket qua checklist
vao dung cac case SDKNG cua report tab, theo bang `MAP` (noi dung tung case -> muc checklist tool cham).

Cot "Map:" QA ghi trong tab dung so KT cua ban checklist khac (KT-09..13 khong co trong `ket-qua.json`), nen bang
duoi doi theo NOI DUNG Expected cua tung case. Case khong co muc checklist tuong ung (version lib / SDK / adapter do
Dev bao, Ad Inspector, log tester) khong co trong `MAP` -> giu NEEDS_HUMAN de do tay.
"""

from __future__ import annotations

from .verdict_levels import FAIL, KHONG_AP_DUNG, PASS

MAP: dict[str, tuple[str, ...]] = {
    "SDKNG-S06-01": ("1.6",),
    "SDKNG-R01-02": ("1.3",),
    "SDKNG-R01-03": ("1.5",),
    "SDKNG-R01-07": ("1.1",),
    "SDKNG-R01-08": ("1.2",),
    "SDKNG-R02-01": ("HT-01", "HT-02"),
    "SDKNG-R02-02": ("EV-01", "EV-02", "EV-03"),
    "SDKNG-R02-03": ("EV-05", "EV-08", "EV-09"),
    "SDKNG-R02-04": ("EV-20",),
    "SDKNG-R02-05": ("HT-02",),
    "SDKNG-R03-01": ("EV-22",),
    "SDKNG-R03-02": ("EV-22", "EV-05", "EV-08"),
    "SDKNG-R03-03": ("HT-03", "EV-07"),
    "SDKNG-R03-04": ("HT-03",),
    "SDKNG-R03-05": ("EV-05", "EV-10"),
    "SDKNG-R04-01": ("EV-23",),
    "SDKNG-R04-02": ("HV-04",),
    "SDKNG-R04-03": ("EV-07",),
    "SDKNG-R05-01": ("HT-04",),
    "SDKNG-R05-02": ("EV-25",),
    "SDKNG-R05-03": ("HT-05",),
    "SDKNG-R06-01": ("HT-06", "EV-26"),
    "SDKNG-R06-02": ("HT-07",),
    "SDKNG-R06-03": ("EV-26", "EV-27"),
    "SDKNG-R06-04": ("EV-27",),
    "SDKNG-R06-05": ("HT-09",),
    "SDKNG-R07-01": ("HT-08",),
    "SDKNG-R07-02": ("EV-13",),
    "SDKNG-R08-01": ("EV-10",),
    "SDKNG-R08-02": ("EV-11",),
    "SDKNG-R08-03": ("EV-01", "EV-02"),
    "SDKNG-S07-01": ("1.7",),
    "SDKNG-S08-01": ("1.8",),
    "SDKNG-S01-01": ("EV-06",),
    "SDKNG-S02-01": ("EV-12",),
    "SDKNG-R09-01": ("HT-01", "EV-21"),
    "SDKNG-R09-02": ("EV-24",),
    "SDKNG-R09-03": ("EV-04",),
    "SDKNG-S04-01": ("1.4",),
    "SDKNG-S05-01": ("HT-10",),
    "SDKNG-S09-01": ("HT-11",),
}

# Dau vet tren dong da dien tu checklist: nap lai (sau khi do tay xong dong DO_TAY cua checklist) duoc ghi de.
DAU = "theo checklist Next-Gen"
_CHU = {"KHOP": "Khớp", "SAI": "Sai", "KHONG_AP_DUNG": "ngoài phạm vi", "DO_TAY": "chưa đo tay"}


def ket_case(theo_ma: dict[str, dict], mas: tuple[str, ...]) -> tuple[str, str] | None:
    """-> (verdict, ly do) cho case tu cac muc checklist `mas`; None khi chua du ket qua (thieu muc / con DO_TAY)."""
    muc = [theo_ma.get(m) for m in mas]
    if any(m is None for m in muc):
        return None
    ket = [m.get("ket") for m in muc]
    if "SAI" in ket:
        v = FAIL
    elif "DO_TAY" in ket or any(k not in ("KHOP", "KHONG_AP_DUNG") for k in ket):
        return None
    elif all(k == "KHONG_AP_DUNG" for k in ket):
        v = KHONG_AP_DUNG
    else:
        v = PASS
    ly = "; ".join(f"{m['ma']} {_CHU.get(m['ket'], m['ket'])}: {' '.join(str(m.get('ly_do') or '').split())[:160]}"
                   for m in muc)
    return v, f"{DAU} ({ly})"


def _dien_duoc(line: dict) -> bool:
    """Dong chua co ket qua, hoac da dien tu checklist lan truoc (nap lai thi cap nhat). Dong nguoi cham tay giu."""
    return line.get("v") == "NEEDS_HUMAN" or DAU in (line.get("r") or "")


def ap(records: list[dict], ket_qua: dict, cham) -> tuple[list[dict], list[str], list[str]]:
    """Dien ket qua checklist vao case SDKNG. `cham` = `cham_tay.cham`.
    -> (records moi, case da dien, case SDKNG con cho do tay)."""
    theo_ma = {m.get("ma"): m for m in ket_qua.get("ket_qua") or []}
    ra, da, con = [], [], []
    for r in records:
        ma_case = str(r.get("key") or "").split("#")[-1]
        if not ma_case.startswith("SDKNG-"):
            ra.append(r)
            continue
        dong = [i for i, l in enumerate(r.get("lines") or [], 1) if _dien_duoc(l)]
        kq = ket_case(theo_ma, MAP[ma_case]) if ma_case in MAP else None
        if dong and kq:
            r = cham(r, dong, kq[0], kq[1], ai="Tool")
            da.append(ma_case)
        elif dong:
            con.append(ma_case)
        ra.append(r)
    return ra, da, con
