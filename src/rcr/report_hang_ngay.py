"""Report cuoi ngay vao bang "Công việc hàng ngày" (duoi bang plan tuan, cung tab): dong plan hom nay -> chu o -> ghi.

User chot 22/12/2026. Doc plan bang link export (nhu `plan_tuan`), ghi bang `claude -p` voi tool Google Sheets (nhu
`plan_tuan_ghi`: code tim san o cu the, Claude chi doi chieu roi ghi dung cac o do). Chi app Android do Duyen phu
trach (`report_hang_ngay_plan`). Khong tu them dong cho app; o co chu tay khong ghi de.

Phan biet o do bot viet / chu tay: bot nho noi dung da ghi cua tung o trong `out/bot-report-hang-ngay.json`. O dang la
chu do chinh bot ghi (khop file nho) thi duoc ghi lai khi noi dung doi (chay lai cung ngay); o co chu khac -> chu tay.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter as cot_chu

from . import plan_tuan, report_hang_ngay_bang as bang_, report_hang_ngay_bug as bug_, report_hang_ngay_chu as chu
from . import report_hang_ngay_plan as plan_, tc_source
from .cau_hinh_bot import env
from .models import RcError

TEN_STATE = "bot-report-hang-ngay.json"
MAX_O_NHO = 300
VERCODE_RE = re.compile(r"\(\s*(\d+)\s*\)")
KET_QUA_RE = re.compile(r"KET_QUA:\s*(\{.*\})")
THU_TEN = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6"]

PROMPT = (
    "Luot nay do bot QA goi, KHONG co nguoi. Chi duoc ghi DUNG cac o trong danh sach duoi day cua Google Sheet plan "
    "tuan, khong lam gi khac.\n"
    "spreadsheetId: {sid}\n"
    "1. Goi get_spreadsheet voi fields [\"sheets.properties.title\"]. Chon DUNG MOT tab ma ten, sau khi bo het dau '/' va "
    "khoang trang, bang chinh xac '{tab}'. Khong co, hoac nhieu hon mot -> dung, khong ghi.\n"
    "2. Voi TUNG muc trong danh sach JSON: (a) get_values range '<ten tab>'!<o_ten>, o do phai chua ma app <ma>; "
    "(b) get_values range '<ten tab>'!<o>, gia tri hien tai phai bang <truoc> (rong = o trong; bo qua khoang trang thua); "
    "(c) dung ca hai thi update_values range '<ten tab>'!<o> values [[<moi>]]; sai -> bo qua muc do, khong ghi.\n"
    "Khong doc / ghi o nao khac, khong doi dinh dang.\n"
    "Danh sach: {muc}\n"
    "Dong cuoi cung cua cau tra loi la DUNG MOT dong:\n"
    "KET_QUA: {{\"ok\": true, \"da_ghi\": [\"<o>\", ...], \"bo_qua\": [{{\"o\": \"<o>\", \"ly_do\": \"<ngan>\"}}]}}  "
    "hoac  KET_QUA: {{\"ok\": false, \"loi\": \"<ly do ngan>\"}}"
)


def ngay_vn() -> dt.date:
    return dt.datetime.now(bug_.MUI_GIO_VN).date()


# ---- state ----------------------------------------------------------------------------------------------------
def doc_state(out_dir) -> dict:
    try:
        d = json.loads((Path(out_dir) / TEN_STATE).read_text(encoding="utf-8"))
        return d if isinstance(d.get("o"), dict) else {"o": {}}
    except (OSError, ValueError, AttributeError):
        return {"o": {}}


def luu_state(out_dir, da_ghi: dict[str, str]) -> None:
    st = doc_state(out_dir)
    st["o"] = dict(list({**st["o"], **da_ghi}.items())[-MAX_O_NHO:])
    f = Path(out_dir) / TEN_STATE
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)


def doc_hang_doi(out_dir) -> dict:
    """`tin` cua hang doi bot (msg_id -> build) - noi bot nho versionCode. Khong doc duoc -> {}."""
    try:
        return json.loads((Path(out_dir) / "bot-hang-doi.json").read_text(encoding="utf-8")).get("tin", {})
    except (OSError, ValueError):
        return {}


def version_code(tin: dict, ma: str, version_name: str) -> int | None:
    """versionCode CAO NHAT bot da thay cho `ma` + `version_name` (tin build "2.4.0 (25)"); chua thay -> None."""
    ra = []
    for t in (tin or {}).values():
        ver = str(t.get("version") or "")
        if t.get("ma") == ma and ver.split("(")[0].strip() == version_name and (m := VERCODE_RE.search(ver)):
            ra.append(int(m.group(1)))
    return max(ra, default=None)


# ---- ke hoach -------------------------------------------------------------------------------------------------
def ke_hoach(path, ngay: dt.date, tin: dict, tai_bug, state_o: dict) -> dict:
    """Cac o se ghi (`o`), o da dung san (`da_dung`), app bo qua kem ly do (`bo_qua`). Khong ghi gi."""
    if ngay.weekday() > 4:
        raise RcError("report hàng ngày chỉ ghi thứ 2 đến thứ 6")
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        ws = plan_.tab_tuan(wb, ngay)
        if ws is None:
            raise RcError("plan chưa có tab của tuần này")
        bang = bang_.tim_bang(ws)
        if bang is None:
            raise RcError(f"tab {ws.title.strip()} không có bảng «Công việc hàng ngày» (Thứ 2 … Thứ 6)")
        tab, cot = ws.title.strip(), bang.cot_thu[ngay.weekday()]
        chon, bo_qua = plan_.loc_hom_nay(plan_.doc_plan(ws), ngay)
        kh = {"ngay": ngay.isoformat(), "tab": tab, "thu": THU_TEN[ngay.weekday()], "cot": cot_chu(cot), "o": [],
              "da_dung": [], "bo_qua": bo_qua, "da_ghi": []}
        dung = set()
        for d in chon:
            ma = d["ma"]
            vs = [x for x in chon if x["ma"] == ma]
            so_bug = None
            if chu.chuan(d["trang_thai"]) == "fixing":
                try:
                    h = bug_.dem_bug(tai_bug(ma, ngay), d["version"], ngay, uv_mot_ban=len(vs) == 1)
                except Exception as exc:    # noqa: BLE001 - Jira loi: bo qua app, khong ghi so 0 sai
                    bo_qua.append({"ma": ma, "ly_do": f"không đếm được bug Jira ({exc})"})
                    continue
                so_bug = h["so"]
            text = chu.chu_o(d["trang_thai"], d["version"], version_code(tin, ma, d["version"]), so_bug)
            row, ly_do = bang_.tim_dong(ws, bang, ma, d["version"])
            if row is None:
                bo_qua.append({"ma": ma, "ly_do": ly_do})
                continue
            o, ten = f"{cot_chu(cot)}{row}", f"{cot_chu(bang.cot_ten)}{row}"
            truoc = bang_._o(ws, row, cot)
            if any(o in r for r in ws.merged_cells.ranges):
                bo_qua.append({"ma": ma, "ly_do": f"ô {o} nằm trong ô gộp"})
            elif o in dung:
                bo_qua.append({"ma": ma, "ly_do": f"ô {o} đã dành cho version khác của app"})
            elif truoc == text:
                kh["da_dung"].append({"ma": ma, "o": o})
                dung.add(o)
            elif truoc == "" or state_o.get(f"{tab}!{o}") == truoc:
                kh["o"].append({"ma": ma, "version": d["version"], "trang_thai": d["trang_thai"], "o": o, "o_ten": ten,
                                "row": row, "text": text, "truoc": truoc, "hanh_dong": "ghi"})
                dung.add(o)
            else:
                bo_qua.append({"ma": ma, "o": o, "khoa_o": f"{tab}!{o}",
                               "ly_do": f"ô {o} đã có chữ tay «{truoc[:60]}», không ghi đè"})
        return kh
    finally:
        wb.close()


# ---- ghi --------------------------------------------------------------------------------------------------------
def ghi(kh: dict, sid: str, chay_claude=subprocess.run) -> list[str]:
    """Nho Claude ghi cac o trong `kh["o"]` (mot lan goi). Tra cac o da ghi; o Claude bo qua them vao kh["bo_qua"]."""
    from . import bot_chay_claude, bot_hoi_dap, plan_tuan_ghi

    muc = [{"o": o["o"], "o_ten": o["o_ten"], "ma": o["ma"], "truoc": o["truoc"], "moi": o["text"]} for o in kh["o"]]
    prompt = PROMPT.format(sid=sid, tab=kh["tab"], muc=json.dumps(muc, ensure_ascii=False))
    try:
        p = chay_claude(plan_tuan_ghi.lenh(max_turns=str(8 + 3 * len(muc))), input=prompt, capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=plan_tuan_ghi.TIMEOUT + 30 * len(muc),
                        env=bot_chay_claude.moi_truong())
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RcError(f"không chạy được Claude để ghi report hàng ngày: {exc}") from None
    tra_loi = bot_hoi_dap.doc_tra_loi(p.stdout or "")
    kq = KET_QUA_RE.findall(tra_loi)
    try:
        d = json.loads(kq[-1]) if kq else {}
    except ValueError:
        d = {}
    if not d.get("ok"):
        raise RcError("report hàng ngày không ghi được: "
                      + (d.get("loi") or (tra_loi[-200:] if tra_loi else f"Claude thoát mã {p.returncode}")))
    theo_o = {o["o"]: o for o in kh["o"]}
    da_ghi = [o for o in d.get("da_ghi") or [] if o in theo_o]
    for b in d.get("bo_qua") or []:
        if isinstance(b, dict) and b.get("o") in theo_o:
            kh["bo_qua"].append({"ma": theo_o[b["o"]]["ma"], "o": b["o"], "ly_do": f"Claude bỏ qua ô {b['o']}: {b.get('ly_do', '?')}"})
    return da_ghi


def chay(out_dir, ngay: dt.date | None = None, dry_run: bool = False, link: str | None = None, path=None,
         tin: dict | None = None, tai_bug=None, chay_claude=subprocess.run) -> dict:
    """Tinh ke hoach; khong dry-run thi ghi + nho o da ghi. Tra kh (kh["da_ghi"] = cac o da ghi). Loi -> RcError."""
    ngay = ngay or ngay_vn()
    link = link or env(plan_tuan.ENV)
    path = path or plan_tuan.tai(link, Path(out_dir))
    if tai_bug is None:
        url, token = env("JIRA_URL"), env("JIRA_PERSONAL_TOKEN")

        def tai_bug(ma, ngay_):
            if not (url and token):
                raise RcError("thiếu JIRA_URL / JIRA_PERSONAL_TOKEN")
            return bug_.tai_bug(url, token, ma, ngay_)
    tin = doc_hang_doi(out_dir) if tin is None else tin
    kh = ke_hoach(path, ngay, tin, tai_bug, doc_state(out_dir)["o"])
    if dry_run or not kh["o"]:
        return kh
    m = tc_source.SHEET_RE.search(link or "")
    if not m:
        raise RcError(f"chưa cấu hình {plan_tuan.ENV}")
    kh["da_ghi"] = ghi(kh, m.group(1), chay_claude)
    luu_state(out_dir, {f"{kh['tab']}!{o['o']}": o["text"] for o in kh["o"] if o["o"] in kh["da_ghi"]})
    return kh


def tom_tat(kh: dict, dry_run: bool = False) -> str:
    """Tin ngan cho kenh bot: cac o da ghi + app bo qua kem ly do (khong ping ai)."""
    ngay = dt.date.fromisoformat(kh["ngay"])
    dong = [f"📝 Report cuối ngày {ngay:%d/%m} ({kh['thu']}) — bảng «Công việc hàng ngày» của plan tuần"
            + (" [dry-run, chưa ghi]" if dry_run else "")]
    ghi_ = [o for o in kh["o"] if dry_run or o["o"] in kh["da_ghi"]]
    if ghi_:
        dong.append(f"{'Sẽ ghi' if dry_run else 'Đã ghi'} {len(ghi_)} ô:")
        dong += [f"• **{o['ma']}** `{o['o']}`: {o['text']}" for o in ghi_]
    else:
        dong.append("Không có ô nào cần ghi.")
    if kh.get("bo_qua"):
        dong.append("Bỏ qua:")
        dong += [f"• **{b['ma']}**: {b['ly_do']}" for b in kh["bo_qua"]]
    return "\n".join(dong)[:1900]
