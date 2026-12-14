"""Dung trang report tu ket qua chay that. HTML tu chua, khong can server.

Bo cuc tester chot 2026-09-28:
    header -> 4 the tong ket (bam de loc) -> khoi "can xu ly" -> thanh loc
    -> danh sach case gap/mo theo nhom -> ghi chu cach chay

Truoc day la mot BANG NGANG 7 cot: doc het mot case phai keo ngang, va 60 case
thi khong con nhin ra toan canh. Danh sach gap cho thay trang thai toan bo
truoc, chi tiet chi mo khi can.

Khoi "can xu ly" o ngay dau: nguoi doc report can biet PHAI LAM GI, khong phai
doc ca 60 case roi tu loc ra.
"""

from __future__ import annotations

import html
import json
import time

from . import report_row
from .report_css import CSS
from .report_js import JS
from .report_tab_audit import boc

E = html.escape

FONTS = ("https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600"
         "&family=IBM+Plex+Mono:wght@400;500&display=swap")
CHIPS = (("ALL", "Tất cả"), ("FAIL", "FAIL"), ("BLOCKED", "BLOCKED"),
         ("PASS", "PASS"), ("NA", "N/A"))
HOW = [
    "Mỗi case: soi key trong DEX → reset (force-stop / lật cờ onboarding / pm clear) → patch "
    "remote config → mở lại app → verify config còn sống → lái các bước Action → chấm từng dòng.",
    "Mỗi dòng Expected đi kèm kết quả của chính dòng đó. Verdict của cả case = dòng xấu nhất, "
    "kể cả dòng chưa chấm được — một case PASS nghĩa là mọi dòng đều đã được chấm.",
    "Ảnh chụp cùng lúc với dump UI nên ảnh và cây node tả cùng một màn hình. Ảnh là bằng chứng "
    "ngữ cảnh (màn nào đang hiện), kết luận lấy từ log và cây node.",
    "Case ads chấm ở tầng request/load, không đòi nhìn thấy ad: inter load nhanh hơn banner nên "
    "nó đè lên trước khi kịp nhìn. Ad phải là ad của ĐÚNG vị trí trong câu. Kho không fill mà "
    "request đúng unit của vị trí đó thì vẫn tính đạt; không có request của vị trí đó là FAIL.",
    "ID quảng cáo trong log bị che còn 3 số cuối → chỉ map được về key remote config khi đuôi "
    "khớp duy nhất. Bảng ID từng vị trí lấy từ sheet 'Check thông số KT' của team QA.",
    "N/A = ngoài phạm vi tester: số liệu trên AdMob/Firebase console (việc của PO), hoặc dòng "
    "phải nhìn mắt (đúng design, đúng màu). BLOCKED = chạy lại thì ra kết quả.",
    "Sau mỗi case config trả về nguyên trạng, kèm mốc fetch cũ để app tự lấy lại config thật.",
]


def _thu_tu(d: dict):
    """Xep theo TINH NANG roi toi so case - dung thu tu tester doc sheet TC.

    Khong xep theo trang thai: case cung mot tinh nang nam canh nhau thi moi
    doi chieu duoc "bat key nay thi the nay, tat thi the kia".
    """
    # So va ma case (`SDK350-...`) khong so sanh duoc voi nhau -> tach hai nhom.
    n = d["n"]
    # Gop nhieu tab: case cung tab nam lien nhau, khong tron CHECKIN-R03 canh RATING-R03.
    return (d.get("tab", ""), d["group"], (0, n, "") if isinstance(n, int) else (1, 0, str(n)), d["key"])


def _chips() -> str:
    return "".join(
        f'<button class="chip" data-f="{v}" aria-pressed="{"true" if v == "ALL" else "false"}">'
        f"{E(ten)}</button>" for v, ten in CHIPS)


# Chip may chen ngay sau nhan trang thai cua dong case: chi chen vao JS khi report co nhieu may.
_DONG_CASE = '<span class="n">#${d.n}</span>${pill(d.status)}'
_DONG_CASE_CO_MAY = _DONG_CASE + '${d.may ? ` <span class="tg" title="máy chạy case này">📱 ${esc(d.may)}</span>` : ""}'


def cac_may(records: list[dict]) -> list[str]:
    """Cac may khac nhau trong record, theo thu tu xuat hien; chi co y nghia khi >= 2 (luot chia nhieu may)."""
    return list(dict.fromkeys(r["may"] for r in records if r.get("may")))


def build(data: dict) -> str:
    dong = sorted(((report_row.build(c), c) for c in data["cases"]), key=lambda p: _thu_tu(p[0]))
    cases = [r for r, _ in dong]
    # Cot "may" CHI hien khi luot that su chay tren >= 2 may: luot 1 may (ke ca bat co chia nhung khong co helper)
    # giu nguyen report tung byte.
    cac = cac_may(data["cases"])
    nhieu_may = len(cac) >= 2
    js = JS
    if nhieu_may:
        for row, goc in dong:
            if goc.get("may"):
                row["may"] = goc["may"]
        js = JS.replace(_DONG_CASE, _DONG_CASE_CO_MAY, 1)
    spec = {**data["spec"], **({"Máy": ", ".join(cac)} if nhieu_may else {})}
    meta = "".join(f"<span>{E(k)} <b>{E(str(v))}</b></span>" for k, v in spec.items())
    # Ghi chu co the la mot cau tho hoac mot khoi HTML dung san. Tu escape cau
    # tho: note cua tc_catalog co the chua `&` hoac `<`, dan thang vao la vo trang.
    note = data.get("warn") or ""
    warn = f'<div class="warn">{note if note.startswith("<") else E(note)}</div>' if note else ""
    how = "".join(f"<li>{E(x)}</li>" for x in HOW)
    # `</script>` trong du lieu se dong the script som -> vo trang. Chen `\\u003c`
    # thay vi `<`: JSON hop le, va trinh duyet khong con thay the dong.
    payload = json.dumps(cases, ensure_ascii=False).replace("<", "\\u003c")
    # Tab 1 = bang tong ket + danh sach case (kem khoi tom tat ID ads), tab 2 = trang audit day du.
    chinh = f"""  <div class="tally" id="tally"></div>

  <section class="card">
    <div class="todo">
      <div><h3>FAIL — cần báo dev</h3><ul id="todoFail"></ul></div>
      <div><h3>BLOCKED — cần chạy lại</h3><ul id="todoBlock"></ul></div>
      <div><h3>Cần PO đối soát console</h3><ul id="todoPo"></ul></div>
    </div>
  </section>

  <div class="bar" role="toolbar" aria-label="Lọc case">
    {_chips()}
    <input class="search" id="q" type="search"
           placeholder="Tìm số case hoặc từ khoá (vd 17, native, mất mạng)" aria-label="Tìm case">
    <button class="linkbtn" id="expandAll">Mở tất cả</button>
    <span class="count" id="count"></span>
  </div>

  <div id="list" style="display:flex;flex-direction:column;gap:14px"></div>

  <details class="find"><summary>Cách chạy &amp; giới hạn của lượt này</summary>
    <ul>{how}</ul></details>
  <p class="foot">Sinh lúc {E(time.strftime("%H:%M %d/%m/%Y"))}</p>
"""
    return f"""<title>{E(data["title"])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="{FONTS}">
<style>{CSS}</style>
<div class="wrap">
  <header style="display:flex;flex-direction:column;gap:8px">
    <span class="eyebrow">{E(data["eyebrow"])}</span>
    <h1>{E(data["title"])}</h1>
    <div class="meta">{meta}</div>
  </header>
  {warn}
  {boc("Bộ TC", chinh, data.get("audit"))}
</div>
<script>
const DATA = {payload};
const TG = {json.dumps(data.get("thoi_gian"), ensure_ascii=False)};
{js}
</script>
"""
