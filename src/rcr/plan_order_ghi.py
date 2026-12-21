"""Ghi ke hoach dong bo order -> plan len Google Sheet bang `claude -p` (cung cach `plan_tuan_ghi`).

Code da tinh san tung o / tung dong (`plan_order_dong_bo.tinh`); Claude chi duoc 4 tool Google Sheets, KIEM TRA HET
(tieu de, ma app + version + gia tri cu cua tung dong) truoc khi ghi bat ky o nao, sai mot cho la dung khong ghi.
Thu tu ghi: sua o (dong cu) -> chen dong sau dong Android cuoi -> ghi dong moi. User chot 15/12/2026.
Tat chung bang RC_PLAN_TUAN_GHI=0.
"""

from __future__ import annotations

import json
import subprocess

from . import plan_tuan_ghi
from .models import RcError

# Mot lenh batchUpdate: chen dong + chep dinh dang dong tren + ghi gia tri dang chu (user 15/12/2026: dong them phai
# giong het dong tren - border...; o version hien "4.7.2000" vi dong trong cuoi muc co dinh dang ngay -> ghi chu thuan).
BATCH = plan_tuan_ghi.G + "update_spreadsheet"
SHEET = "<SHEET_ID>"
MAX_TURNS = "40"          # moi dong sua / them la vai lan goi tool; sheet that thuong < 10 dong


def _j(v) -> str:
    return json.dumps(v, ensure_ascii=False)


def _o(v) -> dict:
    """Gia tri o dang chu thuan (stringValue) - so nguyen (uu tien) giu dang so nhu cac dong cu."""
    return {"userEnteredValue": {"numberValue": v} if isinstance(v, int) else {"stringValue": str(v)}}


def _o_a1(o: str) -> tuple[int, int]:
    """'F12' -> (chi so dong 0, chi so cot 0)."""
    from openpyxl.utils.cell import coordinate_from_string, column_index_from_string
    cot, dong = coordinate_from_string(o)
    return dong - 1, column_index_from_string(cot) - 1


def _ghi_o(hang0: int, cot0: int, v) -> dict:
    return {"updateCells": {"start": {"sheetId": SHEET, "rowIndex": hang0, "columnIndex": cot0},
                            "rows": [{"values": [_o(v)]}], "fields": "userEnteredValue"}}


def _yeu_cau(kh: dict) -> list[dict]:
    """MOT batchUpdate cho ca lan dong bo. Tool update_values khong chon duoc cach ghi (mac dinh nhu nguoi go: "4.7.2"
    thanh ngay, "- Apply..." co the thanh cong thuc) -> moi o ghi bang updateCells stringValue.
    1) sua o dong cu (cac dong nay nam TREN cho chen nen chi so khong doi);
    2) chen dong moi sau dong Android cuoi -> chep DINH DANG ca hang ngay tren (border, font, mau, wrap) -> o version
       ep TEXT -> ghi gia tri (user 15/12/2026: dong them phai giong het dong tren, version la chu thuan)."""
    req = [_ghi_o(*_o_a1(g["o"]), g["moi"]) for s in kh["sua"] for g in s["ghi"]]
    them = kh["them"]
    if not them:
        return req
    n_cot, tren, n = kh["so_cot"], them["sau_dong"] - 1, len(them["dong"])   # chi so 0 cua dong tren / so dong chen
    vung = {"sheetId": SHEET, "startRowIndex": tren + 1, "endRowIndex": tren + 1 + n}
    req += [{"insertDimension": {"range": {"sheetId": SHEET, "dimension": "ROWS", "startIndex": tren + 1,
                                           "endIndex": tren + 1 + n}, "inheritFromBefore": True}},
            {"copyPaste": {"source": {"sheetId": SHEET, "startRowIndex": tren, "endRowIndex": tren + 1,
                                      "startColumnIndex": 0, "endColumnIndex": n_cot},
                           "destination": {**vung, "startColumnIndex": 0, "endColumnIndex": n_cot},
                           "pasteType": "PASTE_FORMAT"}},
            {"repeatCell": {"range": {**vung, "startColumnIndex": kh["cot_ver"], "endColumnIndex": kh["cot_ver"] + 1},
                            "cell": {"userEnteredFormat": {"numberFormat": {"type": "TEXT"}}},
                            "fields": "userEnteredFormat.numberFormat"}}]
    req += [_ghi_o(d["hang"] - 1, i, v) for d in them["dong"] for i, v in sorted(d["o"].items())]
    return req


def tao_prompt(kh: dict) -> str:
    """Prompt tat dinh tu ke hoach: cung ke hoach -> cung prompt."""
    tab, sheet, h, cuoi = kh["tab"], kh["sheet_id"], kh["dong_tieu_de"], kh["cuoi_muc"]
    from openpyxl.utils import get_column_letter as cl
    o_tieu_de = f"{cl(kh['cot_ten'] + 1)}{h}"
    kiem = [f"- O {o_tieu_de} (dong tieu de) phai bat dau bang 'Tên dự án' (co the la 'Tên dự án/task'; khong phan biet hoa thuong, bo khoang trang thua)."]
    for s in kh["sua"]:
        k = s["kiem"]
        kiem.append(f"- Dong {s['dong']}: o {k['ten']} phai chua ma app '{s['ma']}' va o {k['ver']} phai chua version '{s['version']}'.")
        for g in s["ghi"]:
            kiem.append(f"  o {g['o']} hien phai la {_j(g['cu'])} (so sanh sau khi bo khoang trang thua / xuong dong thua"
                        + ("; o trong = rong)." if not g["cu"] else ")."))
    them = kh["them"]
    if them:
        kiem.append(f"- Dong {them['sau_dong']}: o {cl(kh['cot_ten'] + 1)}{them['sau_dong']} phai chua ma app '{them['ma_sau']}'"
                    " (day la dong Android cuoi cung truoc cho chen)." if them["ma_sau"] else
                    f"- Dong {them['sau_dong']} la dong cuoi cung cua phan plan (cho chen)." )
    buoc = [f"BUOC 4. Goi update_spreadsheet MOT lan voi requests duoi day (JSON), chi thay moi \"{SHEET}\" bang "
            "sheetId (so nguyen) cua tab da chon o buoc 1, KHONG doi gi khac (khong dung update_values):",
            "  " + _j(_yeu_cau(kh))]
    return (
        "Luot nay do bot QA goi, KHONG co nguoi. Chi duoc ghi DUNG cac o / dong liet ke duoi day cua Google Sheet plan tuan; "
        "khong xoa dong, khong sua o nao khac, khong doi dinh dang, khong dung vao phan 'Report' ben duoi.\n"
        f"spreadsheetId: {sheet}\n"
        f"Gia tri trong JSON la chu that, ghi DUNG tung ky tu (ke ca xuong dong \\n). Dong {h}..{cuoi} la phan plan.\n"
        f"BUOC 1. Goi get_spreadsheet voi fields [\"sheets.properties\"]. Chon DUNG MOT tab ma ten, sau khi bo het dau '/' va "
        f"khoang trang, bang chinh xac '{tab}'. Khong co, hoac nhieu hon mot -> dung, khong ghi.\n"
        f"BUOC 2. Goi get_values MOT lan range '<ten tab>'!A{h}:M{cuoi}; dung ket qua nay de doi chieu moi dong o buoc 3 "
        "(dong N nam o vi tri N - " + str(h) + " + 1 trong ket qua).\n"
        "BUOC 3. KIEM TRA TAT CA truoc khi ghi bat ky o nao. Sai mot kiem tra -> dung, KHONG ghi gi, tra ok false:\n"
        + "\n".join(kiem) + "\n" + "\n".join(buoc) + "\n"
        "Khong doc / ghi o nao khac. Dong cuoi cung cua cau tra loi la DUNG MOT dong:\n"
        "KET_QUA: {\"ok\": true, \"tab\": \"<ten tab>\"}  hoac  KET_QUA: {\"ok\": false, \"loi\": \"<ly do ngan>\"}"
    )


def ghi(kh: dict, chay=subprocess.run) -> None:
    """Cho Claude ghi ke hoach; loi / kiem tra sai / Claude khong tra ket qua -> RcError (khong ghi gi neu kiem tra sai)."""
    from . import bot_chay_claude, bot_hoi_dap

    try:
        p = chay(plan_tuan_ghi.lenh((BATCH,), MAX_TURNS), input=tao_prompt(kh), capture_output=True, text=True,
                 encoding="utf-8", errors="replace", timeout=plan_tuan_ghi.TIMEOUT * 2, env=bot_chay_claude.moi_truong())
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RcError(f"không chạy được Claude để đồng bộ plan: {exc}") from None
    tra_loi = bot_hoi_dap.doc_tra_loi(p.stdout or "")
    kq = plan_tuan_ghi.KET_QUA_RE.findall(tra_loi)
    try:
        d = json.loads(kq[-1]) if kq else {}
    except ValueError:
        d = {}
    if not d.get("ok"):
        raise RcError(f"plan không đồng bộ (tab {kh['tab']}): "
                      + (d.get("loi") or (tra_loi[-200:] if tra_loi else f"Claude thoát mã {p.returncode}")))
