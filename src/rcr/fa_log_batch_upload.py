"""Event Firebase trong batch upload dump cua FA-SVC, dung bu dong "Logging event" bi logcat lam rot.

Do that (AIP919 2.4.0, 21/12/2026, 17:45:50): app log ca `paid_ad_impression_value` lan `paid_ad_impression`
trong cung mot lan goi, batch upload dump co du ca hai, nhung logcat chi giu dong "Logging event" cua
`paid_ad_impression` -> cham FAIL gia "thieu paid_ad_impression_value". Dump la nguon thu hai, doc lap
voi dong "Logging event", nen co trong dump thi event da duoc Firebase ghi.
"""

from __future__ import annotations

import datetime
import re
from collections import Counter

from .fa_log import TAG, _THREADTIME, gio_threadtime

# Event nao duoc bu tu batch. Chi cap paid vi hai event nay luon di doi trong mot lan goi cua ads-core.
BU_TU_BATCH = ("paid_ad_impression", "paid_ad_impression_value")
# Lech giua dong ho "Logging event" va timestamp_millis cua event (gio in log tre vai chuc ms).
CUA_SO_KHOP = 1.0
_GIA_TRI = re.compile(r"^(string_value|int_value|double_value|float_value): ?(.*)$")


def doc_batch(text: str) -> list[dict]:
    """[{name, ms, params}] cac event trong moi batch upload dump (da bo ban trung theo ten + ms + ad unit)."""
    ra: list[dict] = []
    cur: dict | None = None
    sau = 0          # do sau ngoac cua event dang mo
    param = None     # ten param dang doc
    for dong in (text or "").splitlines():
        m = _THREADTIME.match(dong.rstrip("\r"))
        if not m or m.group(2) != TAG:
            continue
        s = m.group(3).strip()
        if cur is None:
            if s == "event {" and m.group(3).startswith("    event {"):
                cur, sau, param = {"t": m.group(1), "name": "", "ms": None, "params": {}}, 1, None
            continue
        if s.endswith("{"):
            sau += 1
            param = None
        elif s == "}":
            sau -= 1
            if sau == 0:
                if cur["name"] and cur["ms"] is not None:
                    ra.append(cur)
                cur = None
        elif sau == 1 and s.startswith("name: "):
            cur["name"] = s[6:].strip()
        elif sau == 1 and s.startswith("timestamp_millis: "):
            cur["ms"] = int(s.split(": ", 1)[1])
        elif sau == 2 and s.startswith("name: "):
            param = re.sub(r"\(.*\)$", "", s[6:].strip())
        elif sau == 2 and param and (g := _GIA_TRI.match(s)):
            cur["params"][param] = g.group(2).strip()
    gon, thay = [], set()
    for e in ra:
        k = (e["name"], e["ms"], e["params"].get("adunitid") or e["params"].get("ad_unit_id") or "")
        if k not in thay:
            thay.add(k)
            gon.append(e)
    return gon


def _unit(e: dict) -> str:
    p = e["params"]
    return (p.get("adunitid") or p.get("ad_unit_id") or "").split("/")[-1]


def _lech_dong_ho(events: list[dict], batch: list[dict]) -> float | None:
    """Lech (giay) giua ts cua parse_co_gio (nam co dinh, gio may tinh) va epoch cua batch.

    Hai dong ho chi khac nhau mot hang so (mui gio + nam), nen lay so lam tron 15 phut xuat hien nhieu nhat
    khi ghep event cung ten + unit giua dong "Logging event" va batch. Khong ghep duoc cai nao -> None.
    """
    dem: Counter = Counter()
    for b in batch:
        for e in events:
            if e["name"] == b["name"] and _unit(e) == _unit(b):
                d = e["ts"] - b["ms"] / 1000
                r = round(d / 900) * 900
                if abs(d - r) <= 5 * CUA_SO_KHOP:
                    dem[r] += 1
    return dem.most_common(1)[0][0] if dem else None


def _khoang_log(text: str) -> tuple[float | None, float]:
    """(gio dong dau, gio dong cuoi) cua file log, cung dong ho voi ts cua parse_co_gio."""
    gio = [m.group(1) for d in (text or "").splitlines() if (m := _THREADTIME.match(d.rstrip(chr(13))))]
    return (gio_threadtime(gio[0]), gio_threadtime(gio[-1])) if gio else (None, 0.0)


def bo_sung(events: list[dict], text: str) -> list[dict]:
    """`events` + event paid co trong batch upload dump nhung thieu dong "Logging event" (danh dau `tu_batch`)."""
    batch = doc_batch(text)
    paid = [b for b in batch if b["name"] in BU_TU_BATCH]
    if not paid:
        return events
    # Hieu chinh dong ho bang moi event co ca o log lan batch (ad_load, ad_show...), khong chi cap paid:
    # paid la event dang bi mat dong nen co the khong con event paid nao de doi chieu.
    lech = _lech_dong_ho(events, batch)
    if lech is None:
        return events
    dau, cuoi = _khoang_log(text)
    them = []
    for b in paid:
        ts = b["ms"] / 1000 + lech
        # Batch co the chua event tu truoc luc bat log (upload tre) -> khong tinh vao lan chay nay.
        if dau is None or not dau - CUA_SO_KHOP <= ts <= cuoi + CUA_SO_KHOP:
            continue
        if any(e["name"] == b["name"] and _unit(e) == _unit(b) and abs(e["ts"] - ts) <= CUA_SO_KHOP
               for e in events + them):
            continue
        t = datetime.datetime.fromtimestamp(ts).strftime("%m-%d %H:%M:%S.%f")[:-3]
        them.append({"t": t, "ts": ts, "name": b["name"], "origin": "app", "params": dict(b["params"]),
                     "tu_batch": True})
    return sorted(events + them, key=lambda e: e["ts"]) if them else events
