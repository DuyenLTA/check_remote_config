"""Luot verify bug: ngoai chay lai case cua bug, phien Claude danh gia VUNG ANH HUONG cua ban fix roi chay lai luon.

User chot 10/12/2026: "dev fix bug xong thi ngoai verify bug ra phai danh gia xem no anh huong den phan nao roi chay
lai phan do nua" - truoc day chi co nhom anh huong (AHxx) viet san trong tab TC cho ban SDK moi.
Cach lam da chot:
- Claude danh gia (doc bug dang verify + bo TC / checklist cung nguon), ghi ly do tung case.
- Tu chay chung luot voi case bug, KHONG gioi han so case (chi lay case that su lien quan).
- Case anh huong FAIL -> `bugs` cua KET_QUA -> menu nhap bug tren tin goc (QA tick + Log Jira) nhu luot check.
Module nay: doan nhac them vao prompt verify, doc `anh_huong` trong KET_QUA, dong tom tat cho tin goc.
"""

from __future__ import annotations

import re

MAX_CASE = 300                # chan tren an toan khi doc JSON (khong phai gioi han nghiep vu)
MAX_TRUONG = 600

# Env cho tool con (rcr-check) trong luot verify: cac case cua bug dang verify, phan tach bang dau phay.
# Co env nay = dang verify -> rcr-check tu bo case nhom AH khoi `--case` (chan cung, khong chi dua vao prompt).
ENV_CASE_BUG = "RCR_VERIFY_CASE_BUG"

# Nhom AH = "anh huong" cua ban SDK moi viet san cuoi tab TC (ma `SDKxxx-AHyy-zz`, vd SDK372-AH01-01). Do la bo kiem
# tra cua luot check round 1, khong phai vung anh huong cua mot ban fix bug.
_AH_RE = re.compile(r"(?<![A-Z0-9])AH\d{2}(?!\d)", re.I)

# Them vao cuoi moi prompt verify (tc / iaa / checklist / sub). {bugs}: cac bug dang verify, do bot soan.
NHAC = (
    "\n\nDANH GIA VUNG ANH HUONG CUA BAN FIX (bat buoc, user chot 10/12/2026):\n"
    "Bug dang verify (dev bao da fix):\n{bugs}\n"
    "1. TRUOC khi chay may: xac dinh ban fix DUNG TOI CHO NAO (doc mo ta bug o tren, doi chieu case cua bug) roi chi chon "
    "case LIEN QUAN TRUC TIEP toi cho do: cung man, cung key Remote Config, cung ad unit / placement, hoac man ngay "
    "truoc / ngay sau neu fix doi preload / hung ad / dieu huong cua chinh man do. Lay danh sach case nhu cach liet ke "
    "case cua workflow (tab TC / bo IAA / checklist Next-Gen / bo TC sub dang dung). Moi case chon phai ghi duoc ly do "
    "ngan 'fix dung toi X nen case nay lien quan' - khong ghi duoc thi bo. KHONG chay lai gan het bo, KHONG lay case "
    "chi vi 'cung tab' / 'cung SDK' / 'cung nhom'. KHONG lay case nhom AH (ma `SDKxxx-AHyy-zz`, vd SDK372-AH01-01: day "
    "la nhom 'anh huong cua ban SDK moi' viet san cuoi tab TC, KHONG phai vung anh huong cua ban fix) tru khi chinh bug "
    "dang verify nam trong case AH do; tool `rcr-check` cung tu bo case AH khoi `--case` khi dang verify. Khong lay "
    "lai chinh case cua bug.\n"
    "2. Chay case bug + case anh huong trong CUNG luot (gop vao `--case` / `--muc` cua cung lenh), cung luat cham "
    "(ra lai FAIL theo 5d, thieu dieu kien -> BLOCKED). Report ghi ro nhom 'Ảnh hưởng của bản fix' kem ly do chon "
    "tung case.\n"
    "3. KET_QUA them truong `anh_huong`: [{{\"case\": \"<ma case>\", \"ly_do\": \"<vi sao bi anh huong, tieng Viet co "
    "dau>\", \"verdict\": \"PASS|FAIL|BLOCKED|NEEDS_HUMAN\", \"thuc_te\": \"<so do that>\"}}] (khong co case nao thi "
    "[] va ghi ly do trong tom_tat). Case anh huong FAIL (da ra lai, chac la bug that) -> them vao `bugs`: "
    "[{{\"case\", \"tieu_de\", \"precondition\", \"buoc\", \"expected\", \"thuc_te\", \"muc_do\": "
    "\"Highest|High|Medium|Low\"}}]. `bugs` KHONG chua case cua bug dang verify (bot tu doi Jira theo `cases`). "
    "`cases` van chi gom case cua bug dang verify."
)


def _cat(s, n: int = MAX_TRUONG) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def mo_ta_bugs(verify: list[dict]) -> str:
    """Bug dang verify -> dong mo ta cho prompt: key, case, tieu de / expected / thuc te luc log (neu bot con giu)."""
    dong = []
    for u in verify or []:
        b = u.get("bug") or {}
        them = "; ".join(f"{nhan}: {_cat(b.get(k), 300)}" for k, nhan in
                         (("tieu_de", "Tiêu đề"), ("expected", "Expected"), ("thuc_te", "Thực tế lúc log"))
                         if b.get(k))
        ds = ", ".join(dict.fromkeys([u.get("case") or "?", *(u.get("cases") or [])]))
        dong.append(f"- {u.get('key', '?')} (case {ds})" + (f" — {them}" if them else ""))
    return "\n".join(dong) or "- (không có mô tả)"


def la_case_ah(case) -> bool:
    """Case thuoc nhom AH cua tab TC (`3.7.2#SDK372-AH01-01`, `AH05`...): lay phan sau `#` roi tim `AHnn`."""
    return bool(_AH_RE.search(str(case or "").rsplit("#", 1)[-1]))


def khoa(case) -> str:
    """Khoa so khop case: phan sau `#` (bo tien to tab), bo khoang trang, casefold. Case cua bug (hop thu Jira) co the
    khac dang voi `--case` (thieu tien to tab, hoa thuong, khoang trang) nen khong so chuoi nguyen."""
    return "".join(str(case or "").rsplit("#", 1)[-1].split()).casefold()


def la_case_cua_bug(case, verify: list[dict]) -> bool:
    return khoa(case) in {khoa(c) for c in case_bug(verify)}


def case_bug(verify: list[dict]) -> list[str]:
    """Moi case cua cac bug dang verify (ke ca `cases` gop cua bug gom nhieu case cung loi)."""
    return [str(c) for u in verify or [] if u.get("case") for c in dict.fromkeys([u["case"], *(u.get("cases") or [])])]


def bo_case_ah(cases: list[str], verify: list[dict]) -> tuple[list[str], list[str]]:
    """(giu, bo): bo case nhom AH khoi danh sach chay, tru case AH ma chinh bug dang verify nam trong do."""
    cua_bug = {khoa(c) for c in case_bug(verify)}
    giu, bo = [], []
    for c in cases:
        (bo if la_case_ah(c) and khoa(c) not in cua_bug else giu).append(c)
    return giu, bo


def loc_anh_huong(ds: list[dict], verify: list[dict]) -> list[dict]:
    """`anh_huong` cua KET_QUA: bo case nhom AH (tru case cua bug) va case cua chinh bug dang verify."""
    return [c for c in ds or [] if not la_case_cua_bug(c["case"], verify) and not la_case_ah(c["case"])]


def nhac(verify: list[dict]) -> str:
    return NHAC.format(bugs=mo_ta_bugs(verify))


def doc(ds) -> list[dict]:
    """`anh_huong` trong KET_QUA -> [{case, ly_do, verdict, thuc_te}] (bo phan tu khong co case)."""
    if not isinstance(ds, list):
        return []
    return [{"case": _cat(c.get("case"), 120), "ly_do": _cat(c.get("ly_do")),
             "verdict": _cat(c.get("verdict"), 30).upper(), "thuc_te": _cat(c.get("thuc_te"))}
            for c in ds if isinstance(c, dict) and str(c.get("case") or "").strip()][:MAX_CASE]


def loc_bugs(bugs: list[dict], verify: list[dict]) -> list[dict]:
    """Bug moi tu case anh huong: bo case cua chinh bug dang verify (bug do bot doi Jira, khong log lai)."""
    return [b for b in bugs or [] if not la_case_cua_bug(b.get("case"), verify)]


def tom_tat(ds: list[dict], max_dong: int = 8) -> str:
    """Dong tom tat cho tin goc: so case + dem verdict, liet ke case khong PASS (chi tiet + ly do o report)."""
    if not ds:
        return ""
    dem: dict[str, int] = {}
    for c in ds:
        dem[c["verdict"] or "?"] = dem.get(c["verdict"] or "?", 0) + 1
    ra = [f"🧭 **Ảnh hưởng bản fix**: chạy lại {len(ds)} case — "
          + " · ".join(f"{n} {v}" for v, n in sorted(dem.items(), key=lambda x: (x[0] != "PASS", x[0])))]
    loi = [c for c in ds if c["verdict"] != "PASS"]
    for c in loi[:max_dong]:
        ra.append(f"• `{c['case']}`: **{c['verdict'] or '?'}** — {_cat(c['thuc_te'] or c['ly_do'], 160)}")
    if len(loi) > max_dong:
        ra.append(f"… còn {len(loi) - max_dong} case (xem report)")
    return "\n".join(ra)
