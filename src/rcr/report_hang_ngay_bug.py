"""Dem bug Jira cua app + version tao TRONG NGAY, cho o "con bug H/Hi/M/L" cua report cuoi ngay.

Cach hieu da chot (user 22/12/2026: "dem bug request dung ngay hom day, nhieu khi dev chua tao jira nen no o backlog"):
dem moi Bug tao (`created`, gio Viet Nam) dung ngay do, BAT KE trang thai hien tai. Workflow bug o jira.apero.vn bat dau
o "Request" (Request -> In Progress -> Resolved -> Reviewing -> Closed): bug moi tao luc 22:00 thuong con "Request"
hoac o backlog, nhung dev co the da keo sang Resolved / Closed truoc gio report - loc cung `status = Request` se
bo sot (do thuc 22/12/2026: AIP872-145 tao 14:53 da la Resolved). `chi_request=True` chi de so sanh.

Jira khong co truong version cho bug cua tool: version nam trong description ("Bản release 2.4.0 (25)"), tieu de
("[1.3.0 (11)][Shortcut] ...") hoac Affects Version. Bug khong ghi version nao thi chi tinh khi app co dung MOT ban
dang bao cao hom nay (`uv_mot_ban`).
"""

from __future__ import annotations

import datetime as dt
import re
import urllib.parse

from . import bot_jira_rest as jira_rest

MUI_GIO_VN = dt.timezone(dt.timedelta(hours=7))
MUC = ("highest", "high", "medium", "low")          # Lowest gop vao Low
MAX_BUG = 200
VER_RE = re.compile(r"(?<![\d.])(\d+\.\d+\.\d+)(?![\d.])")


def _ngay_vn(tao: str) -> dt.date | None:
    """'2026-12-22T11:37:36.000+0700' -> 22/12/2026 theo gio Viet Nam (mui gio nao cung duoc)."""
    try:
        return dt.datetime.strptime(tao, "%Y-%m-%dT%H:%M:%S.%f%z").astimezone(MUI_GIO_VN).date()
    except (TypeError, ValueError):
        return None


def _muc(uu_tien: str) -> int:
    ten = (uu_tien or "").casefold()
    return MUC.index(ten) if ten in MUC else 3 if ten == "lowest" else 2     # khong ro -> Medium


def dem_bug(bugs: list[dict], version: str, ngay: dt.date, uv_mot_ban: bool = False, chi_request: bool = False) -> dict:
    """{"so": [Highest, High, Medium, Low], "tong", "khong_ghi_version", "keys"} cua bug tao `ngay` thuoc `version`."""
    so, keys, khong_ver = [0, 0, 0, 0], [], 0
    for b in bugs:
        if _ngay_vn(b.get("tao")) != ngay:
            continue
        if chi_request and (b.get("trang_thai") or "").casefold() != "request":
            continue
        co = set(VER_RE.findall(" ".join([b.get("tom_tat") or "", b.get("mo_ta") or "", *b.get("versions", [])])))
        if version in co:
            pass
        elif not co and uv_mot_ban:
            khong_ver += 1
        else:
            continue
        so[_muc(b.get("uu_tien"))] += 1
        keys.append(b.get("key"))
    return {"so": so, "tong": sum(so), "khong_ghi_version": khong_ver, "keys": keys}


def tai_bug(url: str, token: str, ma: str, ngay: dt.date) -> list[dict]:
    """Bug cua project `ma` (project Jira = ma app) tao quanh `ngay` (du 1 ngay moi ben de loc gio VN o `dem_bug`),
    moi trang thai. Chi doc. Loi Jira -> JiraLoi (noi goi bo qua app, khong ghi so 0 sai)."""
    if not jira_rest.PROJECT_RE.fullmatch(ma or ""):
        raise jira_rest.JiraLoi(f"project key Jira sai mau: {ma!r}")
    tu, den = ngay - dt.timedelta(days=1), ngay + dt.timedelta(days=2)
    jql = f'project = {ma} AND issuetype = Bug AND created >= "{tu:%Y-%m-%d}" AND created < "{den:%Y-%m-%d}" ORDER BY created'
    q = urllib.parse.urlencode({"jql": jql, "fields": "summary,description,priority,status,created,versions",
                                "maxResults": MAX_BUG, "validateQuery": "strict"})
    d = jira_rest._goi(url, token, "GET", f"/rest/api/2/search?{q}")
    ra = []
    for i in (d or {}).get("issues", []):
        f = i.get("fields") or {}
        ra.append({"key": str(i.get("key") or ""), "tao": str(f.get("created") or ""),
                   "uu_tien": str((f.get("priority") or {}).get("name") or ""),
                   "trang_thai": str((f.get("status") or {}).get("name") or ""),
                   "tom_tat": str(f.get("summary") or ""), "mo_ta": str(f.get("description") or ""),
                   "versions": [str(v.get("name") or "") for v in f.get("versions") or []]})
    return ra
