"""Logic thuan (khong mang, khong Discord) cua luot bot tu verify bug dev da keo sang Reviewing.

Chi bug bot tu tao tren Jira (ghi chu "tao moi") moi duoc verify: issue bot chi cap nhat vao
ban co san co the do nguoi log, noi dung khac case cua bot -> tu keo Done de sai.
Ket luan chi PASS/FAIL khi luot chay XONG va verdict dung chuoi do; moi thu khac giu nguyen
Reviewing. Chu trong comment Jira / tin Discord do code soan tu state, cat ngan tung truong.
"""

from __future__ import annotations

import re
import unicodedata

from . import verify_anh_huong
from .bot_jira_rest import link_project

# `<tab>#<so|TC ID>` (tab co the co dau cach `daily checkin#4` hoac gach ngang `gen-ngam#GEN-R04-04`)
# hoac TC ID tran (`SDK350-OB3X-013`).
CASE_TC_RE = re.compile(r"^[\w.-]+(?: [\w.-]+)*#[\w.-]+$|^SDK\d{3}-[\w-]+$")
# Ma dong checklist Next-Gen (sdk-check/references): `EV-07`, `HT-03`, `KT-02`, `MED-02`, `HV-01`, `1.7`.
# Khong giao voi CASE_TC_RE (TC luon co `#` hoac tien to SDKnnn-).
CASE_CHECKLIST_RE = re.compile(r"^(?:[A-Z]{2,4}-\d{1,3}|\d{1,2}\.\d{1,2})$")
# Case bo TC sub Android (`/sub-check`): `sub#<so TC>` - kiem TRUOC CASE_TC_RE (mau do cung khop `x#y`).
CASE_SUB_RE = re.compile(r"^sub#\d{1,4}$")
# Case bo TC IAA (muc "3. ID ads inapp" o sheet KT, khong nam trong sheet TC chung): `IAA-01-01`, khong co `#`.
CASE_IAA_RE = re.compile(r"^IAA-\d{2}-\d{2}$")
# Nhap bug ID ads lech sheet thong so KT (bug_id_ads_lech_sheet.CASE): `ID-ADS-01`. Verify = chay lai check ID ads roi
# code so ID / vi tri cua bug voi ket qua moi (verify_bug_id_ads), khong chay case nao.
CASE_ID_ADS_RE = re.compile(r"^ID-ADS-\d{2}$")
LY_DO_THIEU_MARKER = "thiếu marker auto-qa — cần verify tay"
MAX_TRUONG = 300
MAX_TIN = 1900


def _khong_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "").replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower().strip()


def _cat(s, n: int = MAX_TRUONG) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def loai_case(case: str) -> str | None:
    """"tc" (bo TC, chay bang --case) | "checklist" (dong checklist Next-Gen) | "sub" (bo TC sub, `/sub-check`)
    | "iaa" (bo TC IAA, chay bang rcr-iaa) | "id_ads" (check lai ID ads voi sheet KT) | None (khong chay lai duoc)."""
    if CASE_ID_ADS_RE.fullmatch(case or ""):
        return "id_ads"
    if CASE_IAA_RE.fullmatch(case or ""):
        return "iaa"
    if CASE_SUB_RE.fullmatch(case or ""):
        return "sub"
    if CASE_TC_RE.fullmatch(case or ""):
        return "tc"
    return "checklist" if CASE_CHECKLIST_RE.fullmatch(case or "") else None


def cases_cua(u: dict) -> list[str]:
    """Moi case cua mot bug can chay lai: `case` chinh + `cases` gop (bug gom nhieu case FAIL cung loi). Chi giu case
    cung loai voi case chinh (TC / checklist / ... chay bang lenh khac nhau, bot_verify_chia_nhom_case chia theo case chinh)."""
    ra = [u["case"]]
    lo = loai_case(u["case"])
    for c in u.get("cases") or []:
        c = str(c).strip()
        if c and c not in ra and loai_case(c) == lo:
            ra.append(c)
    return ra


def ung_vien(tin: dict, ma: str) -> list[dict]:
    """Moi issue bot da tao cho app `ma` (qua cac tin build cu) -> [{key, link, case, bug, loai_ban_goc}].
    Mot key chi lay mot lan (tin moi hon de len)."""
    ra: dict[str, dict] = {}
    for c in tin.values():
        if c.get("ma") != ma or not isinstance(c.get("jira"), dict):
            continue
        bug_theo_case = {b.get("case"): b for b in c.get("bugs") or [] if isinstance(b, dict)}
        for i in c["jira"].get("issues") or []:
            key = str(i.get("key") or "")
            if not key or not _khong_dau(str(i.get("ghi_chu") or "")).startswith("tao moi"):
                continue
            case = str(i.get("case") or "")
            bug = bug_theo_case.get(case) or {}
            ra[key] = {"key": key, "link": str(i.get("link") or ""), "case": case,
                       "bug": bug, "loai_ban_goc": c.get("loai_ban", ""),
                       **({"cases": bug["cases"]} if isinstance(bug.get("cases"), list) else {})}
    return list(ra.values())


def phan_loai(uv: list[dict], loai_ban_moi: str, package: str = "") -> tuple[list[dict], list[tuple[dict, str]]]:
    """(chay duoc, [(bo qua, ly do)]). Lan nhom (TC / checklist / sub / IAA / ID ads) van chay het trong mot luot,
    moi nhom mot lan goi Claude (bot_verify_chia_nhom_case, user chot 21/12/2026)."""
    chay, bo = [], []
    for u in uv:
        if not u["case"]:
            bo.append((u, LY_DO_THIEU_MARKER))
        elif loai_case(u["case"]) is None:
            bo.append((u, "case không chạy lại tự động được — cần verify tay"))
        elif u.get("package") and package and u["package"] != package:
            bo.append((u, f"bug của package {u['package']}, build mới là {package} — cần verify tay"))
        # Bug log tu ban debug verify duoc tren ban release (RC doi qua Firebase testvsl, 31/10/2026); chieu nguoc
        # lai (checklist Next-Gen ban release -> ban debug) van can verify tay.
        elif u["loai_ban_goc"] and u["loai_ban_goc"] != loai_ban_moi and                 (u["loai_ban_goc"], loai_ban_moi) != ("debug", "release"):
            bo.append((u, f"bug từ bản {u['loai_ban_goc']}, build mới là bản {loai_ban_moi} — cần verify tay"))
        else:
            chay.append(u)
    return chay, bo


def ket_luan(kq: dict, u: dict) -> str | None:
    """"PASS" / "FAIL" hoac None (giu Reviewing)."""
    if kq.get("trang_thai") != "XONG":
        return None
    # Dong checklist: Claude co the tra thang ket cua rcr-sdk-check (KHOP/SAI); DO_TAY, KHONG_AP_DUNG... -> khong ket luan.
    doi = {"KHOP": "PASS", "SAI": "FAIL"} if loai_case(u["case"]) == "checklist" else {}
    vds = []
    for case in cases_cua(u):           # bug gom nhieu case: PASS chi khi MOI case PASS, co case FAIL thi FAIL
        vds.append(next((vd for c in kq.get("cases") or []
                         if c.get("case") == case and (vd := doi.get(c.get("verdict"), c.get("verdict"))) in ("PASS", "FAIL")),
                        None))
    if "FAIL" in vds:
        return "FAIL"
    return "PASS" if all(vd == "PASS" for vd in vds) else None


def _thuc_te(kq: dict, u: dict) -> str:
    ds = cases_cua(u)
    tt = {c.get("case"): c.get("thuc_te", "") for c in reversed(kq.get("cases") or [])}
    if len(ds) == 1:
        return tt.get(ds[0], "")
    ra = [f"{c}: {tt[c]}" for c in ds if tt.get(c) and not str(next(
        (x.get("verdict") for x in kq.get("cases") or [] if x.get("case") == c), "")).upper() == "PASS"]
    return "; ".join(ra)


def noi_dung_comment(u: dict, kl: str, job: dict, kq: dict, may: str, giu: str = "", doi_giua: bool = False) -> str:
    """`giu`: ten trang thai bug dang o (ngoai Reviewing) khi FAIL -> chi comment, khong chuyen.
    `doi_giua`: bug bi doi trang thai trong luc bot chay -> chi comment ket qua, khong chuyen."""
    dong = [f"[Bot auto verify] {kl} trên build {_cat(job.get('version'), 40)} ({job.get('loai_ban', '')}), "
            f"máy {_cat(may, 60)}, case {', '.join(cases_cua(u))}.",
            f"Expected: {_cat(u['bug'].get('expected'))}",
            f"Thực tế: {_cat(_thuc_te(kq, u))}"]
    if str(kq.get("link") or "").startswith("https://"):   # duong dan file tren may dev khong mo duoc
        dong.append(f"Report: {_cat(kq['link'], 500)}")
    dong.append("→ Bug đã đổi trạng thái trong lúc bot chạy, bot không chuyển trạng thái" if doi_giua
                else "→ Done" if kl == "PASS" else f"→ Vẫn lỗi, giữ {giu}" if giu else "→ Bug reopen (To Do)")
    return "\n".join(dong)


def tin_ket_qua(job: dict, dong: list[tuple[str, dict, str]]) -> str:
    """dong: [(loai, uv, ghi chu)] voi loai in done|todo|giu|bo -> tin qa-auto <= MAX_TIN ky tu."""
    icon = {"done": "✅ Done", "todo": "🔁 To Do", "giu": "⚠️ Giữ Reviewing", "bo": "⏭ Bỏ qua", "cho": "⏳ Chờ chạy",
            "vanloi": "❌ Vẫn lỗi", "passcm": "✅ PASS (chỉ comment)"}
    ra = [f"🔁 **Verify bug Jira** — **{job.get('ma', '')}** `{_cat(job.get('version'), 40)}`"]
    for loai, u, ghi_chu in dong:
        them = f" — {_cat(ghi_chu, 160)}" if ghi_chu else ""
        st = str(u.get("status") or "Reviewing")
        nhan = f"⚠️ Giữ {st}" if loai == "giu" else icon[loai]
        if loai == "cho" and st.casefold() != "reviewing":     # bug QA bam Verify tay khi chua keo Reviewing
            them = f" — đang {_cat(st, 40)}{them}"
        ra.append(f"{nhan} [{u['key']}]({u['link']}) `{u['case'] or '—'}`{them}" if u["link"]
                  else f"{nhan} {u['key']} `{u['case'] or '—'}`{them}")
    chu = "\n".join(ra)
    return chu if len(chu) <= MAX_TIN else chu[: MAX_TIN - 1] + "…"


def tin_tom_tat_verify(job: dict, kq: dict) -> str:
    """Tin tra loi duoi tin verify: CHI cac bug dang verify (ma bug, ma dong, PASS/FAIL, so do), do code soan.
    Truoc day dang nguyen `tom_tat` cua Claude - ke ca so ca checklist ("1 Sai (EV-11), 19 Do tay") -> QA
    tuong bug van FAIL du bug da Done (user 29/10/2026)."""
    ra = []
    for u in job.get("verify") or []:
        kl = ket_luan(kq, u) or "chưa kết luận"
        tt = _thuc_te(kq, u)
        ra.append(f"• **{u['key']}** `{u['case']}`: **{kl}**" + (f" — {_cat(tt, 300)}" if tt else ""))
    ah = verify_anh_huong.tom_tat(kq.get("anh_huong") or [])
    if ah:                                       # vung anh huong cua ban fix (user chot 10/12/2026)
        ra.append(ah)
    ra += [f"🆕 {d}" for d in kq.get("dong_chua_xep") or []]     # FAIL Claude chua xep da them vao menu bug
    if kq.get("trang_thai") != "XONG":
        ra.append(f"Lượt dừng: {_cat(kq.get('tom_tat'), 300)}")
    for ly in dict.fromkeys((kq.get("loi_nhom") or {}).values()):   # nhom dung trong luot nhieu nhom
        ra.append(f"Dừng {_cat(ly, 300)}")
    chu = "\n".join(ra) or _cat(kq.get("tom_tat"), 300)
    return chu if len(chu) <= MAX_TIN else chu[: MAX_TIN - 1] + "…"


def tin_bao_dev_fail(job: dict, dong: list[tuple[str, dict, str]]) -> str | None:
    """Tin bao dev cuoi luot verify o kenh project khi con bug van FAIL (da keo ve To Do): cung kieu
    tin "Nho dev check bug" thuong le, khong goi la reopen - het luot thi bao check bug nhu moi luot
    (user chot 29/10/2026). So bug + link Jira cua project, khong liet ke. None khi khong co."""
    fail = [u for loai, u, _ in dong if loai == "todo"]
    if not fail:
        return None
    ban = f"{job.get('ma', '')}---{job['ten']}" if job.get("ten") else job.get("ma", "")
    link = link_project([u.get("link", "") for u in fail])
    return "\n".join([f"🐞 **Nhờ dev check bug** — bản build **{ban} v{_cat(job.get('version'), 40)}**",
                      f"Có {len(fail)} bug cần check trên Jira: "
                      + (f"<{link}>" if link else ", ".join(u["key"] for u in fail))])
