# Phase 03 — Leader lấy case từ hàng chung + gộp record helper

## Context
- Vòng case: `src/rcr/run_batch.py:179` `run_cases`; `hang` tĩnh `:231`, `wanted = hang.pop(0)` `:233`;
  chuỗi lái lại chèn đầu `hang` `:561`; trả config cuối chuỗi `:581`.
- Ghi sau mỗi case: `luu()` `:202-218` → `luot_file.gop(goc, moi)` `:206` → `luot_file.ghi` + `ghi_report`.
- Gọi từ `cli_check._tren_may` `cli_check.py:305` (sau khi tải TC, đo SDK, nạp sheet ID ads `ad_units.nap_sheet` `:183`).
- Bot đặt env cho `claude -p` = `os.environ` + vài biến (`bot_chay_claude.moi_truong` `:462`) → `RCR_CHIA_LUOT` của bot
  tự xuống `rcr-check`, không cần sửa prompt.

## Overview
Priority P2 · pending · 4h. Leader trong suốt với Claude: vẫn 1 lệnh `rcr-check --case … --chuoi --report …`, vẫn 1 file lượt.

## Key insights
- Chỉ đổi NGUỒN của `hang`: hết `hang` cục bộ thì xin đơn vị kế từ hàng chung. Logic từng case giữ nguyên (không refactor 400 dòng).
- `luot_file.gop` "đợt sau thắng, giữ thứ tự xuất hiện đầu" (`luot_file.py:125`) → gộp record helper rồi sắp lại theo
  thứ tự `--case` để report giống chạy 1 máy.
- Lượt nhỏ (vòng `--gop` chạy lại 5b/5c, verify) không chia: dưới ngưỡng thì không tạo thư mục.

## Requirements
`src/rcr/chia_luot_leader.py` (mới, < 150 dòng):
- `mo(args, runnable, tc_info, baseline, bo_qua, log_fn) -> NguonChia | None`: trả `None` khi `RCR_CHIA_LUOT` tắt, tiến trình là helper (`args.tro_giup`), `--khung`,
  `--keep`, `--set`, hoặc số case chưa có kết quả < `RCR_CHIA_LUOT_TOI_THIEU` (mặc định 6). Ngược lại `chia_luot_don_vi.chia`
  → `chia_luot_hang.tao` với meta: package, serial leader, `tc` (đường file xlsx đã tải, `args.tc`), `tab`, `sdk`
  (`tc_info["sdk"]`), cờ chạy (`chuoi`, `no_walk`, `full_walk`, `no_dex_check`, `co_build_dev`), `bo_qua`, bảng ID ads của
  package (`ad_units._SHEET`), `versionName`/`versionCode` app trên máy leader, `firebase` (có/không). Ghi trỏ
  `out/chia-luot/dang-chay-<serial>.json` cho bot. Gọi `khoa_rc.bat`.
- `NguonChia.lay_don_vi() -> list[str]`: đánh `xong` đơn vị trước, nhả `giu_don_vi` cũ; lấy đơn vị mới (mở `giu_don_vi` nếu
  `giu_rc`); hàng hết nhưng còn đơn vị `chay` của helper → chờ (5s/nhịp, thu hồi đơn vị của helper chết) tới khi có đơn vị về
  hoặc tất cả `xong`; trần chờ 60 phút/đơn vị → thu hồi + `dat_dung` helper đó.
- `NguonChia.record_tro_giup() -> list[dict]`: đọc mọi `kq-*.luot.json` (`luot_file.doc`) trong thư mục.
- `NguonChia.dong()`: xoá trỏ `dang-chay-*.json`, nhả `leader.lock` (helper thấy và thoát).

Sửa `run_batch.run_cases` (≤ 15 dòng):
- đầu hàm: `nguon = chia_luot_leader.mo(...)`; nếu có thì `hang = []`.
- vòng: `while hang or (nguon and (hang := nguon.lay_don_vi())):` ; khi đổi đơn vị đặt `truoc_chuoi = None`.
- `luu()`: `tat_ca = luot_file.gop(list(goc), *(nguon.record_tro_giup(),) if nguon else (), moi)` rồi sắp theo `args.case`.
- `finally`: `nguon.dong()`.
- record của leader và helper thêm `"may": serial` (report/bug biết case chạy máy nào; không đổi luật chấm).

## Data flow
```
cli_check → run_cases ─ mo() ─> out/chia-luot/<dir>/queue.json + dang-chay-<serial>.json
  loop: lay_don_vi() → case… → luu(): gop(goc, kq-*.luot.json, moi) → <run>.luot.json + report.html
  hết: chờ helper → luu(xong=True) → dong()
```

## Related code files
- Tạo: `src/rcr/chia_luot_leader.py`, `tests/test_chia_luot_leader.py`
- Sửa: `src/rcr/run_batch.py`

## Implementation steps
1. `chia_luot_leader` + test với hàng thật trong `tmp_path`.
2. Hook `run_batch` (gate bằng `nguon is None` → đường cũ y hệt).
3. Test `run_cases` (mẫu `tests/test_run_batch.py`, `case_run.run_case` giả): cờ tắt → output byte-y-hệt; cờ bật 1 máy →
   cùng kết quả; giả helper ghi `kq-H.luot.json` giữa chừng → file lượt cuối đủ key, đúng thứ tự; helper "chết" (unit lock
   trống) → leader tự chạy đơn vị đó; `--tiep` (bo_qua) không chạy lại case đã xong.

## Todo
- [ ] chia_luot_leader  - [ ] hook run_batch  - [ ] sắp record theo `--case`  - [ ] trường `may`  - [ ] test

## Success criteria
`pytest -q` xanh; cờ tắt không đổi output; test hàng giả cho 1 file lượt đủ case.

## Risk
| Rủi ro | K×T | Giảm thiểu |
|---|---|---|
| Ghi `kq-*.luot.json` lúc leader đang đọc | Trung×Thấp | helper ghi qua `ghi_nguyen_tu`; đọc lỗi → bỏ qua lần đó |
| Trạng thái học giữa case (`gen_thieu`, `dau_hong`) không chia sẻ | Cao×Thấp | chấp nhận: chỉ tốn thêm vài case chạy thừa |
| Claude `--tiep` sau khi leader chết | Thấp×Trung | file lượt đã gộp record helper tới case cuối; thư mục cũ mồ côi, helper thấy `leader.lock` trống thì thoát |

## Security
Không mới.

## Next
Phase 04 (helper đọc meta thư mục này).
