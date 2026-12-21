"""Jira REST (Server/DC) cho bot verify: tim issue dang Reviewing, comment, chuyen trang thai.

Goi thang REST bang PAT thay vi qua Claude headless: thao tac doi trang thai phai tat dinh,
khong ton tien + thoi gian khoi dong mcp-atlassian. Module khong tu doc env - bot truyen
`url, token` vao (de test). PAT chi nam trong header, khong bao gio vao chuoi loi.

Do tren jira.apero.vn (28/10/2026): cac transition khong co field bat buoc; JQL co key khong
ton tai -> 400 ca lenh, them `validateQuery=warn` thi bo qua key do. Tu Reviewing workflow bug
KHONG co transition "To Do"/"Done" - chi co "Reject Issue" -> Reopened (cot To Do cua board) va
"Close Issue" -> Closed (cot Done) (do 29/10/2026 tren AIP922-106) -> chon transition theo ten
HOAC trang thai dich. Mang toi Jira chap chon (VPN) -> loi ket noi thi thu lai vai lan.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

KEY_RE = re.compile(r"^[A-Z][A-Z0-9]{1,9}-\d+$")
PROJECT_RE = re.compile(r"^[A-Z][A-Z0-9]{1,9}$")
MAX_AUTO_QA = 50
TIMEOUT = 30
USER_AGENT = "qa-workflow-bot/1.0"
SO_LAN_THU = 4
CHO_THU_LAI = 5.0
# Dich khi verify xong, theo thu tu uu tien (ten transition hoac trang thai dich).
DICH_PASS = ("Done", "Closed")
DICH_FAIL = ("To Do", "Reopened")
# Trang thai Jira xep nhom Done nhung nghia la "dev bao da fix, cho QA verify": tren jira.apero.vn ca Resolved LAN
# Reviewing deu thuoc statusCategory Done (do AIP918-147 12/11/2026) -> loc "statusCategory != Done" bo sot ca hai.
# Verify tay phai lay ca nhom nay, khong coi la xong.
CHO_QA_VERIFY = ("Resolved", "Reviewing")
# Bot tu verify (tin build moi) lay ca hai: dev coi Resolved nhu Reviewing (user chot 17/11/2026).
_JQL_CHO_QA = f"status in ({', '.join(CHO_QA_VERIFY)})"
# Workflow AIP959: Resolved chi di duoc sang Reviewing / In Progress, khong co Done hay To Do -> di qua
# trang thai trung gian nay roi moi toi dich.
QUA_TRUNG_GIAN = ("Reviewing",)


class JiraLoi(RuntimeError):
    pass


class JiraMatKetNoi(JiraLoi):
    """Thu lai SO_LAN_THU lan van khong ket noi duoc Jira (VPN / mang chap chon) - request chua toi server,
    noi goi doi mot luc roi thu lai duoc, khong phai loi cua du lieu."""


def link_project(links: list[str]) -> str:
    """Link Jira cua project (`<jira>/browse/<PROJECT>`) suy tu link issue dau tien hop le: bao dev
    bang link nay thay vi liet ke tung bug (user chot 29/10/2026 - liet ke dai). Khong co -> ""."""
    for link in links:
        goc, _, key = str(link or "").rstrip("/").rpartition("/")
        if KEY_RE.fullmatch(key) and goc.endswith("/browse"):
            return f"{goc}/{key.rsplit('-', 1)[0]}"
    return ""


def bat(url: str, token: str) -> bool:
    """Tinh nang verify chi bat khi co token va URL https."""
    return bool(token) and url.startswith("https://")


class _KhongRedirect(urllib.request.HTTPRedirectHandler):
    """urllib mac dinh chep header Authorization sang host redirect toi (SSO, http) -> lo PAT. Chan han."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_MO = urllib.request.build_opener(_KhongRedirect)


def _goi(url: str, token: str, method: str, path: str, body: dict | None = None):
    """Loi ket noi (URLError: request chua toi server) thi thu lai - an toan ca voi POST. Timeout
    khi doc phan hoi thi KHONG thu lai: request co the da ghi roi, gui lai la comment trung."""
    for lan in range(SO_LAN_THU):
        try:
            return _goi_mot_lan(url, token, method, path, body)
        except _MatKetNoi as e:
            if lan == SO_LAN_THU - 1:
                raise JiraMatKetNoi(str(e)) from None
            time.sleep(CHO_THU_LAI)


class _MatKetNoi(Exception):
    pass


def _goi_mot_lan(url: str, token: str, method: str, path: str, body: dict | None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url.rstrip("/") + path, data=data, method=method, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/json",
        "Content-Type": "application/json", "User-Agent": USER_AGENT})
    dich = f"Jira {method} {path.split('?')[0]}"
    try:
        with _MO.open(req, timeout=TIMEOUT) as r:
            raw = r.read()
        return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        chu = e.read()[:200].decode("utf-8", "replace")
        raise JiraLoi(f"{dich} -> HTTP {e.code}: {chu}") from None
    except urllib.error.URLError as e:
        raise _MatKetNoi(f"{dich} khong ket noi duoc: {e.reason}") from None
    except TimeoutError as e:
        raise JiraLoi(f"{dich} khong ket noi duoc: {e}") from None
    except Exception as e:  # noqa: BLE001 - mat ket noi giua chung, trang HTML 200 (proxy)...: khong in chi tiet
        raise JiraLoi(f"{dich} loi {type(e).__name__}") from None


def dang_reviewing(url: str, token: str, keys: list[str]) -> list[str]:
    """Cac key dang cho QA verify (Resolved hoac Reviewing). Key sai mau bi loai truoc khi ghep JQL;
    key da xoa / chuyen project khong tra ve -> coi nhu khong cho verify."""
    sach = sorted({k for k in keys if KEY_RE.fullmatch(k)})
    if not sach:
        return []
    jql = f"key in ({', '.join(sach)}) AND {_JQL_CHO_QA}"
    q = urllib.parse.urlencode({"jql": jql, "fields": "status", "maxResults": len(sach), "validateQuery": "warn"})
    d = _goi(url, token, "GET", f"/rest/api/2/search?{q}")
    return [i["key"] for i in (d or {}).get("issues", [])]


def assignee(url: str, token: str, keys: list[str]) -> dict[str, list[str]]:
    """{key: [login, ten hien thi]} cua nguoi duoc giao; issue chua giao -> []. Key sai mau bi loai."""
    sach = sorted({k for k in keys if KEY_RE.fullmatch(k)})
    if not sach:
        return {}
    q = urllib.parse.urlencode({"jql": f"key in ({', '.join(sach)})", "fields": "assignee",
                                "maxResults": len(sach), "validateQuery": "warn"})
    d = _goi(url, token, "GET", f"/rest/api/2/search?{q}")
    ra = {}
    for i in (d or {}).get("issues", []):
        a = (i.get("fields") or {}).get("assignee") or {}
        ra[i["key"]] = [x for x in (a.get("name"), a.get("displayName")) if x]
    return ra


def trang_thai(url: str, token: str, keys: list[str]) -> dict[str, dict]:
    """{key: {"ten": <ten trang thai>, "xong": <statusCategory Done>}}. Key sai mau bi loai; key da xoa /
    chuyen project khong tra ve."""
    sach = sorted({k for k in keys if KEY_RE.fullmatch(k)})
    if not sach:
        return {}
    q = urllib.parse.urlencode({"jql": f"key in ({', '.join(sach)})", "fields": "status",
                                "maxResults": len(sach), "validateQuery": "warn"})
    d = _goi(url, token, "GET", f"/rest/api/2/search?{q}")
    ra = {}
    for i in (d or {}).get("issues", []):
        st = (i.get("fields") or {}).get("status") or {}
        ten = str(st.get("name") or "")
        ra[i["key"]] = {"ten": ten,
                        "xong": (st.get("statusCategory") or {}).get("key") == "done"
                        and ten.casefold() not in {x.casefold() for x in CHO_QA_VERIFY}}
    return ra


def tim_auto_qa(url: str, token: str, project: str, chua_xong: bool = False) -> list[dict]:
    """Bug mang label `auto-qa` cua project: [{key, link, summary, marker, status}]; marker la
    {case, loai_ban, package} doc tu description, None khi thieu / sai mau. Toi da MAX_AUTO_QA issue.
    Mac dinh bug dang Resolved / Reviewing; `chua_xong` = moi trang thai chua Done (QA bam Verify tay khi dev
    chua keo bug sang Reviewing - bug con nam Backlog / To Do)."""
    from .bot_jira_marker import LABEL, doc_marker

    if not PROJECT_RE.fullmatch(project or ""):
        raise JiraLoi(f"project key Jira sai mau: {project!r}")
    cho = ", ".join(CHO_QA_VERIFY)
    loc = f"(statusCategory != Done OR status in ({cho}))" if chua_xong else _JQL_CHO_QA
    jql = f'project = {project} AND labels = "{LABEL}" AND {loc} ORDER BY key'
    q = urllib.parse.urlencode({"jql": jql, "fields": "summary,description,status", "maxResults": MAX_AUTO_QA,
                                "validateQuery": "warn"})
    d = _goi(url, token, "GET", f"/rest/api/2/search?{q}")
    ra = []
    for i in (d or {}).get("issues", []):
        key = str(i.get("key") or "")
        if not KEY_RE.fullmatch(key):
            continue
        f = i.get("fields") or {}
        ra.append({"key": key, "link": f"{url.rstrip('/')}/browse/{key}", "summary": str(f.get("summary") or ""),
                   "marker": doc_marker(f.get("description")),
                   "mo_ta": str(f.get("description") or "")[:4000],
                   "status": str((f.get("status") or {}).get("name") or "Reviewing")})
    return ra


def bug_cua_app(url: str, token: str, project: str, keys: list[str] = ()) -> list[dict]:
    """Moi bug bot tao cho project (label `auto-qa`, moi trang thai) + cac key bot nho tu truoc khi co label:
    [{key, link, summary, status}], moi cap nhat truoc, toi da MAX_AUTO_QA. Key sai mau bi loai."""
    from .bot_jira_marker import LABEL

    if not PROJECT_RE.fullmatch(project or ""):
        raise JiraLoi(f"project key Jira sai mau: {project!r}")
    jql = f'(project = {project} AND labels = "{LABEL}")'
    sach = sorted({k for k in keys if KEY_RE.fullmatch(k)})
    if sach:
        jql += f" OR key in ({', '.join(sach)})"
    q = urllib.parse.urlencode({"jql": f"{jql} ORDER BY updated DESC", "fields": "summary,status",
                                "maxResults": MAX_AUTO_QA, "validateQuery": "warn"})
    d = _goi(url, token, "GET", f"/rest/api/2/search?{q}")
    ra = []
    for i in (d or {}).get("issues", []):
        key = str(i.get("key") or "")
        if not KEY_RE.fullmatch(key):
            continue
        f = i.get("fields") or {}
        ra.append({"key": key, "link": f"{url.rstrip('/')}/browse/{key}", "summary": str(f.get("summary") or ""),
                   "status": str((f.get("status") or {}).get("name") or "")})
    return ra


def comment(url: str, token: str, key: str, text: str) -> None:
    if not KEY_RE.fullmatch(key):
        raise JiraLoi(f"key Jira sai mau: {key!r}")
    _goi(url, token, "POST", f"/rest/api/2/issue/{key}/comment", {"body": text})


def da_comment(url: str, token: str, key: str, dau: str) -> bool:
    """Issue da co comment bat dau bang `dau` chua - verify lai sau khi chuyen trang thai loi thi
    khong comment trung."""
    if not KEY_RE.fullmatch(key):
        raise JiraLoi(f"key Jira sai mau: {key!r}")
    d = _goi(url, token, "GET", f"/rest/api/2/issue/{key}/comment?maxResults=200")
    return any(str(c.get("body") or "").startswith(dau) for c in (d or {}).get("comments", []))


def _khop(t: dict, x: str) -> bool:
    return x.casefold() in (str(t.get("name") or "").casefold(),
                            str((t.get("to") or {}).get("name") or "").casefold())


def _tim_transition(url: str, token: str, key: str, cac_ten: tuple[str, ...]) -> tuple[str | None, list[dict]]:
    d = _goi(url, token, "GET", f"/rest/api/2/issue/{key}/transitions")
    ts = (d or {}).get("transitions", [])
    return next((t["id"] for x in cac_ten for t in ts if _khop(t, x)), None), ts


def _post_transition(url: str, token: str, key: str, tid) -> None:
    _goi(url, token, "POST", f"/rest/api/2/issue/{key}/transitions", {"transition": {"id": str(tid)}})


def chuyen(url: str, token: str, key: str, ten: str | tuple[str, ...]) -> None:
    """Chuyen issue qua transition khop `ten` theo ten transition HOAC trang thai dich (khong phan
    biet hoa thuong); nhieu ten thi ten dau khop truoc. Tra theo ten vi id transition khac nhau giua
    cac workflow. Khong co duong thang (Resolved o workflow AIP959 chi sang Reviewing / In Progress)
    thi di qua mot buoc QUA_TRUNG_GIAN roi thu lai; van khong khop -> loi, khong doan."""
    if not KEY_RE.fullmatch(key):
        raise JiraLoi(f"key Jira sai mau: {key!r}")
    cac_ten = (ten,) if isinstance(ten, str) else tuple(ten)
    tid, ts = _tim_transition(url, token, key, cac_ten)
    if tid is None:
        qua = next((t["id"] for x in QUA_TRUNG_GIAN for t in ts if _khop(t, x)), None)
        if qua is not None:
            _post_transition(url, token, key, qua)
            tid, ts = _tim_transition(url, token, key, cac_ten)
    if tid is None:
        co = ", ".join(f"{t.get('name', '')} -> {(t.get('to') or {}).get('name', '?')}" for t in ts)
        raise JiraLoi(f"{key} khong co transition '{' / '.join(cac_ten)}' (co: {co})")
    _post_transition(url, token, key, tid)


def dinh_kem(url: str, token: str, key: str, files: list[tuple[str, bytes]]) -> None:
    """Gan file vao issue (POST /attachments, multipart). Jira bat buoc header X-Atlassian-Token: no-check.
    Khong thu lai khi mat ket noi giua chung: request co the da ghi roi, gui lai la anh trung."""
    if not KEY_RE.match(key):
        raise JiraLoi(f"key không hợp lệ: {key!r}")
    if not files:
        return
    ranh_gioi = f"rcr{int(time.time() * 1000)}"
    phan = []
    for ten, du_lieu in files:
        ten = re.sub(r'[^\w.-]', "_", ten)[:100]
        loai = "image/png" if ten.endswith(".png") else "image/webp" if ten.endswith(".webp") else "image/jpeg"
        phan.append(f'--{ranh_gioi}\r\nContent-Disposition: form-data; name="file"; filename="{ten}"\r\n'
                    f"Content-Type: {loai}\r\n\r\n".encode() + du_lieu + b"\r\n")
    body = b"".join(phan) + f"--{ranh_gioi}--\r\n".encode()
    path = f"/rest/api/2/issue/{key}/attachments"
    req = urllib.request.Request(url.rstrip("/") + path, data=body, method="POST", headers={
        "Authorization": f"Bearer {token}", "Accept": "application/json", "X-Atlassian-Token": "no-check",
        "Content-Type": f"multipart/form-data; boundary={ranh_gioi}", "User-Agent": USER_AGENT})
    try:
        with _MO.open(req, timeout=TIMEOUT * 4) as r:
            r.read()
    except urllib.error.HTTPError as e:
        chu = e.read()[:200].decode("utf-8", "replace")
        raise JiraLoi(f"Jira POST {path} -> HTTP {e.code}: {chu}") from None
    except Exception as e:  # noqa: BLE001 - khong in chi tiet (co the chua header)
        raise JiraLoi(f"Jira POST {path} loi {type(e).__name__}") from None
