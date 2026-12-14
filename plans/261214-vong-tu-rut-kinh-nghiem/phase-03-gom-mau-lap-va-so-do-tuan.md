# Phase 03 — Gom mẫu lặp + số đo tuần (Python, không AI)

## Context
- Đầu vào: `out/tin-hieu-luot.jsonl` (phase 01).
- Phân bố lý do thật (258 file lượt, đo 14/12): "chờ tool lái theo nhóm chấm" 555, "dòng này phải nhìn mắt…" 478,
  "chờ rcr-gen-ngam đo" 476, "câu nói về native nhưng không nêu rõ kỳ vọng" 187; loi_chay: "tool định sửa Remote Config
  ngoài điều kiện testvsl" 40, "uiautomator dump that bai" 27, "device not found" 24 → gom theo lý do đã chuẩn hoá là đủ
  ra mẫu, không cần AI để đếm.
- Mẫu CLI: `pyproject.toml:20-33` `[project.scripts]`.

## Overview
Đếm và gom **trong code** để (1) số đo không phụ thuộc Claude, (2) Claude chỉ nhận mẫu đã đủ ngưỡng → ít token, khó bịa.

## Kiến trúc
`tin_hieu_tong_hop.py` (~170 dòng):
- `doc(out, tu, den) -> list[dict]` (bỏ dòng JSON hỏng, đếm số dòng hỏng).
- `chuan_ly_do(s)`: thường hoá, bỏ số / hex / serial / chuỗi trong ngoặc kép, cắt 80 ký tự → khoá nhóm.
- `gom_mau(dong) -> list[Mau]`; `Mau = {id:"M01", loai, khoa, so_lan, so_luot, vi_du:[<=5 {ma,version,case,tab,trich}]}`.
  Loại mẫu:
  | loai | khoá | nguồn |
  |---|---|---|
  | `bug_gia_case` | case key | `menu_bug` bug đề xuất không được chọn |
  | `bug_gia_expected` | Expected đã chuẩn hoá | như trên, khác app cùng câu Expected → luật chấm |
  | `cham_tay_lech` | `v_truoc→v` + tab | `cham_tay` PASS→FAIL / FAIL→PASS (tool chấm sai) |
  | `can_nguoi` | lý do chuẩn hoá | `can_nguoi` cuối lượt + `cham_tay` có `v_truoc` NEEDS_HUMAN/NOT_VERIFIABLE |
  | `loi_tool` | lỗi chuẩn hoá + model máy | `loi_chay`, `ad_click` |
  | `blocked` | lý do chuẩn hoá | `blocked` |
  | `verify_giu` | lý do | `verify.dong` ket=`giu` |
  | `cham_nhat` | case | case nằm top chậm ≥2 lượt |
  Ngưỡng: `so_luot >= NGUONG_LUOT = 2` (lượt khác nhau = `msg_id` khác). Xếp theo `so_lan`, lấy tối đa 20 mẫu.
`tin_hieu_so_do_tuan.py` (~90 dòng): `so_do(dong) -> dict` và `bang(tuan_nay, tuan_truoc) -> str`:
| Số đo | Công thức |
|---|---|
| Tỉ lệ bug giả | Σ bug đề xuất không chọn / Σ bug đề xuất (chỉ menu đã duyệt trong tuần) |
| Menu chưa duyệt | do bot tính lúc báo cáo từ `bot.q.tin` (truyền vào), không từ jsonl |
| % case cần chấm tay | case có `cham_tay` hoặc còn NEEDS_HUMAN/NOT_VERIFIABLE / tổng case |
| Lỗi tool / lượt | Σ `loi_chay` / số lượt |
| Giây TB / case | trung bình `giay_tb` có trọng số `so_case` |
Tuần trước tính lại từ chính jsonl (cửa sổ 14→7 ngày), không lưu thêm trạng thái.
`cli_kinh_nghiem.py` (~60 dòng) — `rcr-kinh-nghiem gom [--ngay 7] [--json]`: in số đo + mẫu, KHÔNG gọi Claude, không
Discord → chủ bot chạy thử trên Ubuntu trước khi bật vòng tuần.

## Related code files
Tạo 3 file trên; sửa `pyproject.toml:33` thêm `rcr-kinh-nghiem = "rcr.cli_kinh_nghiem:main"`.

## Todo
- [ ] chuẩn hoá lý do  - [ ] gom mẫu + ngưỡng  - [ ] số đo 2 tuần  - [ ] CLI  - [ ] test

## Tests (`tests/test_tin_hieu_tong_hop.py`, `tests/test_tin_hieu_so_do_tuan.py`)
- `chuan_ly_do`: hai lỗi khác serial / số → cùng khoá.
- Mẫu 1 lượt → bị loại; 2 lượt → có; cùng `msg_id` ghi 2 lần → tính 1 lượt.
- `bug_gia_expected`: 2 app khác nhau cùng Expected không được chọn → 1 mẫu, `so_luot=2`.
- `so_do`: số liệu tay (3 lượt, 10 bug, 4 không chọn → 40%); chia 0 → "—".
- Dòng hỏng trong jsonl → bỏ qua, không raise.
- CLI `--json` in JSON hợp lệ (capsys).

## Success criteria
`rcr-kinh-nghiem gom` trên dữ liệu thật in bảng 4 số đo + ≤20 mẫu trong < 5 giây.

## Risk
| Rủi ro | K×T | Giảm |
|---|---|---|
| Chuẩn hoá quá thô gộp nhầm lỗi khác nhau | TB×TB | giữ `vi_du` gốc để Claude/chủ bot thấy; test |
| Ngưỡng 2 ra nhiều mẫu nhiễu | TB×Thấp | cắt 20 mẫu; Claude chọn tiếp; chỉnh hằng số sau 2 tuần |

## Rollback
File mới, không ai gọi ngoài CLI và phase 05 → revert vô hại.
