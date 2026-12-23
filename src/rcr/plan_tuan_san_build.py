"""Dev bao build dung dong plan tuan -> cot "Trạng thái" cua dong do -> "sẵn build", trang thai truoc la gi cung doi.

User chot 09/12/2026: "con nao dev bao build dung yeu cau trong sheet thi chuyen tu chua co build sang san build".
"Dung yeu cau" = plan tuan co dong cua dung ma app + version build (`plan_tuan.ap_plan` khong ghi `plan_thieu`).
User them 09/12/2026: dong dang "Fixing" (dev sua bug, gui build moi) cung chuyen sang "sẵn build".
User chot 21/12/2026: "nhung con nao co build thi doi het sang san build, khong can biet truoc do la o trong hay chua co
build" -> moi trang thai deu doi; chi bo qua o da la "sẵn build" (khong ghi thua).
Cach ghi giong `plan_tuan_ghi` (QA bao test pass -> Released): code tim o, `claude -p` chi co 3 tool Google Sheets
doi chieu ma app + gia tri cu roi ghi DUNG 1 o. Tat rieng bang RC_PLAN_SAN_BUILD=0 (tat chung RC_PLAN_TUAN_GHI=0).
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

from . import plan_tuan, plan_tuan_ghi, tc_source
from .cau_hinh_bot import env
from .models import RcError

ENV_TAT = "RC_PLAN_SAN_BUILD"
# None = trang thai nao cung doi sang GIA_TRI (user chot 21/12/2026), tru o da dung GIA_TRI.
TRUOC = None
# "Released" la xong, khong bao gio keo lai "sẵn build" (user nhac 22/12/2026, AIP894 2.1.0 bi doi nham tu Released).
KHONG_DOI = ("Released",)
GIA_TRI = "sẵn build"      # dung chu trong dropdown cot Trang thai cua sheet plan

PROMPT = (
    "Luot nay do bot QA goi, KHONG co nguoi. Chi duoc ghi DUNG 1 o cua Google Sheet plan tuan, khong lam gi khac.\n"
    "spreadsheetId: {sid}\n"
    "1. Goi get_spreadsheet voi fields [\"sheets.properties.title\"]. Chon DUNG MOT tab ma ten, sau khi bo het dau '/' va "
    "khoang trang, bang chinh xac '{tab}'. Khong co, hoac nhieu hon mot -> dung, khong ghi.\n"
    "2. Goi get_values range '<ten tab>'!{o_ten}. O nay phai chua ma app '{ma}'. Khong chua -> dung, khong ghi.\n"
    "3. Goi get_values range '<ten tab>'!{o_tt}. Gia tri phai la {truoc} (khong phan biet hoa thuong, bo qua khoang "
    "trang thua). Khac -> dung, "
    "khong ghi.\n"
    "4. Goi update_values range '<ten tab>'!{o_tt} values [[\"{gia_tri}\"]].\n"
    "Khong doc / ghi o nao khac, khong doi dinh dang. Dong cuoi cung cua cau tra loi la DUNG MOT dong:\n"
    "KET_QUA: {{\"ok\": true, \"tab\": \"<ten tab>\"}}  hoac  KET_QUA: {{\"ok\": false, \"loi\": \"<ly do ngan>\"}}"
)


def bat() -> bool:
    return plan_tuan_ghi.bat() and env(ENV_TAT) != "0"


def can_doi(truoc: str, truoc_duoc: tuple[str, ...] | None = TRUOC, gia_tri: str = GIA_TRI,
            bo_qua: tuple[str, ...] = ()) -> bool:
    """`truoc_duoc` None = trang thai nao cung doi, tru khi o da dung `gia_tri` (khoi ghi thua) hoac nam trong `bo_qua`."""
    gon = " ".join((truoc or "").split()).casefold()
    if gon in {t.casefold() for t in KHONG_DOI}:      # Released la xong: moi duong doi trang thai deu bo qua
        return False
    if truoc_duoc is None:
        return gon not in {gia_tri.casefold(), *(t.casefold() for t in bo_qua)}
    return any(gon == t.casefold() for t in truoc_duoc)


def _mo_ta_truoc(truoc: str) -> str:
    gon = " ".join((truoc or "").split())
    return f"'{gon}'" if gon else "rong (o trong, chua dien gi)"


def ghi_san_build(ma: str, version: str, ngay: dt.date, out_dir: Path, chay=subprocess.run) -> dict | None:
    """Dong plan cua `ma` `version` -> ghi "sẵn build" (trang thai truoc la gi cung doi). Tra {tab, dong, truoc}; o da la
    "sẵn build" -> None (khong ghi). Khong thay dong / Claude ghi hong -> RcError."""
    return doi_trang_thai(ma, version, ngay, out_dir, TRUOC, GIA_TRI, chay)


def doi_trang_thai(ma: str, version: str, ngay: dt.date, out_dir: Path, truoc_duoc: tuple[str, ...] | None, gia_tri: str,
                   chay=subprocess.run, bo_qua: tuple[str, ...] = ()) -> dict | None:
    """O Trang thai cua dong plan `ma` `version` dang la mot trong `truoc_duoc` -> ghi `gia_tri`. Dung chung cho
    "sẵn build" (dev bao build) va "Fixing" (bao dev check bug - plan_tuan_fixing)."""
    from . import bot_chay_claude, bot_hoi_dap

    link = env(plan_tuan.ENV)
    m = tc_source.SHEET_RE.search(link or "")
    if not m:
        raise RcError(f"chưa cấu hình {plan_tuan.ENV}")
    vt = plan_tuan_ghi.tim_dong(plan_tuan.tai(link, out_dir), ma, version, ngay)
    if not can_doi(vt["truoc"], truoc_duoc, gia_tri, bo_qua):
        return None
    prompt = PROMPT.format(sid=m.group(1), tab=vt["tab"], o_ten=vt["o_ten"], o_tt=vt["o_tt"], ma=ma.upper(),
                           truoc=_mo_ta_truoc(vt["truoc"]), gia_tri=gia_tri)
    try:
        p = chay(plan_tuan_ghi.lenh(), input=prompt, capture_output=True, text=True, encoding="utf-8",
                 errors="replace", timeout=plan_tuan_ghi.TIMEOUT, env=bot_chay_claude.moi_truong())
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RcError(f"không chạy được Claude để ghi plan tuần: {exc}") from None
    tra_loi = bot_hoi_dap.doc_tra_loi(p.stdout or "")
    kq = plan_tuan_ghi.KET_QUA_RE.findall(tra_loi)
    try:
        d = json.loads(kq[-1]) if kq else {}
    except ValueError:
        d = {}
    if not d.get("ok"):
        raise RcError(f"plan tuần không cập nhật (tab {vt['tab']} ô {vt['o_tt']}): "
                      + (d.get("loi") or (tra_loi[-200:] if tra_loi else f"Claude thoát mã {p.returncode}")))
    return {"tab": d.get("tab") or vt["tab"], "dong": vt["dong"], "truoc": vt["truoc"]}


def cau_bao(ma: str, version: str, kq: dict, gia_tri: str = GIA_TRI) -> str:
    return (f"📋 Plan tuần `{kq.get('tab', '?')}` dòng {kq.get('dong', '?')}: **{ma}** `{version or '?'}` → "
            f"Trạng thái **{gia_tri}** (trước: {kq.get('truoc') or '?'}).")
