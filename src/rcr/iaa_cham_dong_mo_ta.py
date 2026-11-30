"""Cham cac dong MO TA cua case IAA `-01` doc duoc tu log FA-SVC (truoc day Claude cham tay theo 5b).

Dem tu 231 file luot (30/11/2026): 64% dong IAA la Claude cham tay, nhieu nhat la cac dong lap lai o moi vi tri:
- "Thu tu load ads: load ads high den thuong"        -> `iaa_cham_log.cham_thu_tu` tren log bien the `bat`
- "Dung preload va hien thi ads khi remote disable"  -> `iaa_cham_log.cham_tat` tren log bien the `tat`
- "Reload moi N s / giay"                             -> chu ky ad_load -> request ke tiep trong log `bat`
- "Khoang cach giua cac ads inter: N s"               -> chi ket luan FAIL khi hai lan show cach < N s

Chi cham dong ma CA dong la mot y tren (dong ghep "Preload tai man X, reload moi 10s" can nhin man -> de Claude).
Khong du bang chung thi tra None, dong van de Claude do tay - khong doan PASS.
"""

from __future__ import annotations

import re

from . import iaa_cham_log, iaa_nhom

# Tien to dong TC: "- ", "* ", "↳ " (dong tach y). Dong "↳ Du tung ve..." la dong ghep -> khong khop vi co chu khac.
_DAU = r"^[\s\-*•↳]*"
THU_TU_RE = re.compile(_DAU + r"th[ứu]\s*t[ựu]\s*(?:load|ưu tiên|uu tien)[^\n]*high[^\n]*th[ưu][ờo]ng\W*$", re.I)
TAT_RE = re.compile(_DAU + r"d[ừu]ng\s+preload\s+v[àa]\s+hi[ểe]n\s*th[ịi][^\n]*disable[^\n]*$", re.I)
RELOAD_RE = re.compile(_DAU + r"reload\s+m[ỗo]i\s+(\d+)\s*(?:s|gi[âa]y)\b[^,;\n]*$", re.I)
KHOANG_CACH_RE = re.compile(_DAU + r"kho[ảa]ng\s+c[áa]ch\s+gi[ữu]a\s+c[áa]c\s+ads?\s+\w+\s*:\s*(\d+)\s*(?:s|gi[âa]y)\W*$",
                            re.I)

LECH_RELOAD = 1.5      # giay: chu ky do duoc 9.9-11.6s voi reload 10s (log that AIP924 27/11/2026)
CHU_KY_TOI_THIEU = 3   # it nhat 3 chu ky dung lien tiep moi PASS (cung muc Claude do tay)


def cham_reload(ev: list[dict], i: int, giay: int) -> tuple[str, str] | None:
    """Reload moi `giay` s: khoang tu ad_load (ok/fail) toi request KE TIEP cua vi tri. Du 3 chu ky lien tiep dung
    -> PASS. Khong ket luan FAIL: roi man / inter che lam gian doan chu ky la binh thuong, khong doc duoc tu log."""
    ds = [e for e in ev if e["vi_tri"] == i]
    chu_ky, cho_load = [], None
    for e in ds:
        if e["ten"] == "ad_load":
            cho_load = e
        elif e["ten"] == "track_ad_request" and cho_load is not None:
            chu_ky.append(e["t"] - cho_load["t"])
            cho_load = None
    dai = cur = 0
    dung: list[float] = []
    for k in chu_ky:
        if abs(k - giay) <= LECH_RELOAD:
            cur += 1
            dung.append(k)
            dai = max(dai, cur)
        else:
            cur = 0
    if dai < CHU_KY_TOI_THIEU:
        return None
    mau = ", ".join(f"{k:.1f}" for k in dung[:6])
    return ("PASS", f"load xong → request kế tiếp sau {mau}s ({len(dung)} chu kỳ khớp {giay}s, dài nhất {dai} "
                    "chu kỳ liên tiếp)")


def cham_khoang_cach_show(ev: list[dict], i: int, giay: int) -> tuple[str, str] | None:
    """Khoang cach toi thieu giua 2 lan show cua vi tri: hai lan show cach < `giay` -> FAIL. Show du xa nhau KHONG
    chung minh app chan dung (log khong ghi lan bam bi chan) -> None, de Claude do tay."""
    show = [e["t"] for e in ev if e["vi_tri"] == i and e["ten"] == "ad_show" and e["ok"]]
    gan = [(a, b) for a, b in zip(show, show[1:]) if b - a < giay - 1]
    if not gan:
        return None
    a, b = gan[0]
    gio = lambda t: f"{t:.3f}"[-7:]   # noqa: E731 - cung cach ghi gio voi iaa_cham_log._gio
    return ("FAIL", f"hai lần show cách {b - a:.1f}s < {giay}s (lúc {gio(a)} → {gio(b)}); "
                    f"{len(show)} lần show trong lượt")


def _vi_tri(ma: str) -> int | None:
    m = re.fullmatch(r"IAA-(\d+)-01", ma or "")
    return int(m.group(1)) if m else None


def ket_qua(ds, logs: dict[str, str], records: list[dict]) -> list[tuple[str, int, str, str]]:
    """[(ma case, so dong, PASS|FAIL, ly do)] cho cac dong mo ta cua case `-01` (dong cuoi da co `cham_thu_tu`)."""
    units = iaa_nhom.ban_do_unit(ds)
    ev = {b: iaa_cham_log.su_kien(t, units) for b, t in logs.items()}
    da_toi = {e["vi_tri"] for e in ev.get("bat", []) if e["ten"] == "track_ad_request"}
    ra = []
    for r in records:
        i = _vi_tri(str(r.get("key") or ""))
        if i is None or i > len(ds):
            continue
        v = ds[i - 1]
        hid, tid = (v.high.id if v.high else ""), (v.thuong.id if v.thuong else "")
        lines = r.get("lines") or []
        for n, l in enumerate(lines[:-1], 1):          # dong cuoi: cli_iaa.ket_qua da cham bang cham_thu_tu
            e = re.sub(r"\s+", " ", str(l.get("e") or "")).strip()
            kq = None
            if THU_TU_RE.match(e) and "bat" in ev:
                kq = iaa_cham_log.cham_thu_tu(ev["bat"], i, hid, tid)
            elif TAT_RE.match(e) and "tat" in ev:
                tat = iaa_cham_log.cham_tat(ev["tat"], i, [hid, tid], i in da_toi)
                kq = (tat[0][1], f"lượt biến thể 'tat': {tat[0][2]}") if tat else None
            elif (m := RELOAD_RE.match(e)) and "bat" in ev:
                kq = cham_reload(ev["bat"], i, int(m.group(1)))
            elif (m := KHOANG_CACH_RE.match(e)) and "bat" in ev:
                kq = cham_khoang_cach_show(ev["bat"], i, int(m.group(1)))
            if kq:
                ra.append((r["key"], n, *kq))
    return ra
