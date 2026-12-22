"""Luot bot ket thuc LOI / HET_GIO ma khong co dong KET_QUA -> lay bug tu file luot (`*.luot.json`) de van co menu bug.

Menu bug cua bot dung tu `bugs` trong dong KET_QUA phien Claude ghi cuoi luot. Phien chet giua chung (AIP918 2.5.0
12/11/2026: 4 tieng roi Loi) thi mat het bug du tool da cham FAIL trong file luot -> QA khong thay menu. O day doc
cac file luot cua package ghi TRONG luot nay, lay case FAIL (ban ghi moi nhat cua moi case) lam bug. Day la FAIL do
TOOL cham, chua ai xem lai -> ghi ro trong bug de QA tick ky truoc khi log Jira.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from . import bot_gom_fail_cung_loi as gom_loi
from . import verify_anh_huong
from .bot_verify_jira import loai_case
from .bot_chay_claude import MAX_BUG, doc_bugs

log = logging.getLogger(__name__)

TRANG_THAI_CUU = ("LOI", "HET_GIO", "HET_HAN_MUC")
GHI_CHU = "Bug lấy từ file lượt (phiên Claude dừng trước khi ghi kết quả) — FAIL do tool chấm, chưa ai xem lại."
BUOC_BO = ("chup_man", "walk", "noop")
NHAN_CHUA_XEP = "[FAIL Claude chưa xếp]"
GHI_CHU_CHUA_XEP = ("FAIL do tool chấm trong file lượt, phiên Claude không đưa vào danh sách bug — "
                    "QA xem lại rồi tick nếu là bug thật.")


def _file_luot(out: Path, package: str, tu_luc: float) -> list[Path]:
    """File luot cua package ghi tu `tu_luc`, cu truoc moi sau (ban ghi sau de len ban ghi truoc)."""
    ds = []
    for f in Path(out).glob("*.luot.json"):
        try:
            if package in f.name and f.stat().st_mtime >= tu_luc:
                ds.append(f)
        except OSError:
            continue
    return sorted(ds, key=lambda f: f.stat().st_mtime)


file_luot = _file_luot          # ten cong khai cho module khac (so tin hieu luot)


def _bug(r: dict, ghi_chu: str = GHI_CHU) -> dict:
    sai = [ln for ln in r.get("lines") or [] if ln.get("v") == "FAIL"]
    buoc = [str(s.get("s") or "") for s in r.get("steps") or [] if s.get("k") not in BUOC_BO and s.get("s")]
    nhan = str(r.get("label") or r.get("key") or "").strip()
    return {
        "case": str(r.get("key") or nhan),
        "tieu_de": f"{nhan}: {sai[0].get('e', '')}" if sai else nhan,
        "precondition": str(r.get("precondition") or ""),
        "buoc": "\n".join(f"{i}. {b}" for i, b in enumerate(buoc, 1)),
        "expected": "\n".join(str(ln.get("e") or "") for ln in sai),
        "thuc_te": "\n".join(str(ln.get("r") or "") for ln in sai) + f"\n({GHI_CHU})",
        "muc_do": "",
    }


def fail_cuoi_luot(out: Path, package: str, tu_luc: float) -> tuple[list[dict], str]:
    """-> (ban ghi cuoi cua moi case co verdict FAIL, duong dan report cua file luot moi nhat co report)."""
    cuoi: dict[str, dict] = {}
    report = ""
    for f in _file_luot(out, package, tu_luc):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            log.warning("khong doc duoc file luot %s", f)
            continue
        if d.get("package") not in (None, package):
            continue
        for r in d.get("records") or []:
            khoa = str(r.get("key") or r.get("label") or "")
            if khoa:
                cuoi[khoa] = r
        rp = Path(str(d.get("report") or ""))
        rp = rp if rp.is_absolute() else Path(out).parent / rp
        if rp.suffix == ".html" and rp.is_file():
            report = str(rp.resolve())
    return [r for r in cuoi.values() if r.get("verdict") == "FAIL"], report


def bug_tu_file_luot(out: Path, package: str, tu_luc: float) -> tuple[list[dict], str]:
    """-> (bug, duong dan report cua file luot moi nhat co report)."""
    fail, report = fail_cuoi_luot(out, package, tu_luc)
    return doc_bugs([_bug(r) for r in fail]), report


def _khoa_da_xep(bugs: list[dict]) -> set[str]:
    """Khoa case cua bug + moi case trong `cases` gop."""
    co = set()
    for b in bugs:
        co |= {verify_anh_huong.khoa(c) for c in [b.get("case"), *(b.get("cases") or [])]}
    return co


def _bug_theo_muc(r: dict, khoa_bug: set[str]) -> bool:
    """Bug cua Claude dat theo muc checklist (`SDKNG-HT-01`) thay vi case: record FAIL tro toi muc do thi da duoc xep."""
    ma = [m.lower() for m in gom_loi.muc_sai(r)]
    return any(k == m or k.endswith("-" + m) for k in khoa_bug for m in ma)


def _ten(r: dict) -> str:
    return str(r.get("key") or r.get("label") or "")


def _noi_vao_bug_co_san(bugs: list[dict], chua: list[dict], fail: list[dict]) -> tuple[list[dict], list[dict], int]:
    """FAIL chua xep CUNG LOI voi mot bug Claude da co (chung chu ky voi record FAIL cua case bug do) -> nen vao
    `cases` cua bug do, khong them muc moi. -> (bugs moi, FAIL con lai, so case da noi)."""
    bugs = [dict(b) for b in bugs]
    ky_bug, loai_bug = [], []
    for b in bugs:
        loai_bug.append(loai_case(str(b.get("case") or "")))
        khoa = {verify_anh_huong.khoa(c) for c in [b.get("case"), *(b.get("cases") or [])]}
        ky_bug.append(set().union(*(gom_loi.chu_ky(r) for r in fail if verify_anh_huong.khoa(_ten(r)) in khoa), set()))
    con, noi = [], 0
    for r in chua:
        ky = gom_loi.chu_ky(r)
        dich = next((i for i, kb in enumerate(ky_bug) if ky & kb and loai_bug[i] == gom_loi.loai_record(r)), None)
        if dich is None:
            con.append(r)
            continue
        bugs[dich]["cases"] = [*(bugs[dich].get("cases") or []), _ten(r)][:MAX_BUG]
        ky_bug[dich] |= ky
        noi += 1
    return bugs, con, noi


def _muc_gom(nhom: list[dict]) -> dict:
    """Mot muc menu cho nhom record FAIL cung loi: tieu de neu loi chung + so case, `cases` liet ke moi case."""
    b = _bug(nhom[0], GHI_CHU_CHUA_XEP)
    if len(nhom) == 1:
        return {**b, "tieu_de": f"{NHAN_CHUA_XEP} {b['tieu_de']}"}
    chung = gom_loi.tieu_de_loi_chung(nhom) or b["tieu_de"]
    ten = [_ten(r) for r in nhom]
    return {**b, "tieu_de": f"{NHAN_CHUA_XEP} {chung} ({len(nhom)} case)", "cases": ten,
            "thuc_te": f"Cùng lỗi ở {len(nhom)} case: {', '.join(ten)}\n{b['thuc_te']}"}


def bo_sung_fail_chua_xep(kq: dict, out: Path, package: str, tu_luc: float | None,
                          verify_bugs: list[dict] | None = None) -> dict:
    """Moi case FAIL trong file luot ma `bugs` cua Claude chua co (so theo `verify_anh_huong.khoa`, ke ca `cases` gop
    va muc checklist) -> menu nhap bug, danh dau `NHAN_CHUA_XEP`; tin goc ghi them dong "N FAIL chua xep". FAIL cung loi
    (chu ky o `bot_gom_fail_cung_loi`) gop MOT muc voi `cases` liet ke het; cung loi voi bug Claude da co thi noi vao
    `cases` cua bug do. Luat nam trong code, khong phu thuoc Claude nho liet ke (AIP919 2.4.0: 16 FAIL nhung menu 3
    bug). Khong vuot MAX_BUG: qua thi cat va ghi so bi cat.
    Luot verify: bo case cua chinh bug dang verify (bot doi Jira, khong log lai) va case nhom AH khong thuoc bug."""
    if not tu_luc or kq.get("trang_thai") != "XONG":
        return kq
    fail, _ = fail_cuoi_luot(out, package, tu_luc)
    bugs = list(kq.get("bugs") or [])
    co = _khoa_da_xep(bugs)
    chua = []
    for r in fail:
        ten = _ten(r)
        if (verify_anh_huong.khoa(ten) in co or _bug_theo_muc(r, co) or (verify_bugs is not None and (
                verify_anh_huong.la_case_cua_bug(ten, verify_bugs) or verify_anh_huong.la_case_ah(ten)))):
            continue
        chua.append(r)
    if not chua:
        return kq
    bugs, chua_moi, so_noi = _noi_vao_bug_co_san(bugs, chua, fail)
    moi = [_muc_gom(nhom) for nhom in gom_loi.gom(chua_moi)]
    cho = max(MAX_BUG - len(bugs), 0)
    them, cat = doc_bugs(moi[:cho]), len(moi) - len(moi[:cho])
    so_case = sum(len(m.get("cases") or [1]) for m in them)
    dong = [f"{so_case} FAIL chưa xếp đã thêm vào menu bug" + (f" (gom thành {len(them)} mục)" if so_case != len(them) else "")] \
        if them else []
    if so_noi:
        dong.append(f"{so_noi} FAIL cùng lỗi với bug Claude đã có, nối vào bug đó")
    if cat:
        dong.append(f"{cat} mục FAIL khác bị cắt vì menu tối đa {MAX_BUG}")
    dong = " · ".join(dong)
    return {**kq, "bugs": bugs + them, "tom_tat": f"{kq.get('tom_tat') or ''}\n{dong}".strip(),
            "dong_chua_xep": [*(kq.get("dong_chua_xep") or []), dong]}   # tin goc luot verify khong dung tom_tat


def cuu_ket_qua(kq: dict, out: Path, package: str, tu_luc: float | None) -> dict:
    """kq luot LOI/HET_GIO khong co bug -> bo sung bug (va link report neu chua co) tu file luot. Khong thi giu."""
    if kq.get("bugs") or kq.get("trang_thai") not in TRANG_THAI_CUU or not tu_luc:
        return kq
    bugs, report = bug_tu_file_luot(out, package, tu_luc)
    if not bugs and not report:
        return kq
    ra = {**kq, "bugs": bugs}
    if report and not kq.get("link"):
        ra["link"] = report
    if bugs:
        ra["tom_tat"] = (f"{kq.get('tom_tat') or ''}\n{len(bugs)} case FAIL trong file lượt. {GHI_CHU}").strip()
    return ra


def main(argv: list[str] | None = None) -> int:
    """Cuu menu bug cho luot da bao xong ma mat bug: `python -m rcr.bot_bug_tu_file_luot --package P --tu "<gio>"`
    in bug lay tu file luot; them `--tha` de tha vao hop thu bug -> bot chinh dat menu tick len tin cua build."""
    import argparse
    import sys
    from datetime import datetime

    from . import bot_hop_thu_bug

    p = argparse.ArgumentParser(prog="rcr-bug-tu-luot", description="Lay case FAIL trong file luot lam bug")
    p.add_argument("--package", required=True)
    p.add_argument("--tu", required=True, help="gio bat dau luot, vd '2026-11-12 10:25'")
    p.add_argument("--version", default="", help="tim tin build theo version, vd '2.5.0 (23)'")
    p.add_argument("--msg-id", type=int, default=None, help="tin cua build o kenh QA (khong co thi tim theo package)")
    p.add_argument("--link", default="", help="link artifact report https (khong co thi de trong)")
    p.add_argument("--tha", action="store_true", help="tha vao hop thu bug cho bot chinh dang menu")
    p.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "out"))
    a = p.parse_args(argv)
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    tu = datetime.strptime(a.tu, "%Y-%m-%d %H:%M").timestamp()
    bugs, report = bug_tu_file_luot(Path(a.out), a.package, tu)
    print(json.dumps({"bugs": bugs, "report": report}, ensure_ascii=False, indent=1))
    if not bugs:
        print("Khong co case FAIL nao trong file luot tu gio do.", file=sys.stderr)
        return 1
    if a.tha:
        f = bot_hop_thu_bug.tha_vao_hop(Path(a.out), bugs, a.link if a.link.startswith("https://") else "",
                                        a.msg_id, a.package, a.version)
        print(f"Da tha {len(bugs)} bug vao {f} - bot chinh dang menu trong ~20s.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
