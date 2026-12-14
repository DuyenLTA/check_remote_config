# Phase 04 — Lệnh helper `rcr-check --tro-giup <dir>`

## Context
- `cli_check.run` giữ khoá máy cả lệnh `cli_check.py:152` → helper tự giữ `out/.may-<H>.lock`, bot không giao job khác.
- Thứ tự dựng case hiện tại trong `_tren_may`: baseline `:173` → `ad_units.nap_sheet` `:183` (tải sheet KT) → tải TC `:218`
  → `sdk_probe.detect` `:243` → `tc_select.load_cases` `:259` + `rc_dex_keys.bo_sung` `:264` → `run_batch.run_cases` `:305`.
- Kiểm máy trong preflight: `preflight.chay` `preflight.py:343` (màn hình `man_hinh` `:70`, Private DNS `muc_private_dns` `:105`,
  proxy `:84`, tường lửa `:96`, app `_app` `:133`).
- Trạng thái theo máy đã nhận serial: `rc_baseline.read(client, serial, …)`, `net_ctl.chan_ad/bo_chan_ad` (`net_ctl.py:124,137`),
  `mang_cham.bat/tat` (`mang_cham.py:63,97`), `fa_log.bat/doc` (`fa_log.py:49,65`), `ad_log.clear` (`ad_log.py:54`),
  `device_app.hang_may` + `precond_android.doc` (`run_batch.py:196-197`). Biến module (`ad_units._SHEET`, ContextVar
  `log_moc.TU`, `assert_tag.BAN_TAB`, token Firebase) là theo tiến trình → helper là tiến trình riêng nên không rò.

## Overview
Priority P2 · pending · 5h. Helper = một `rcr-check` thứ hai trên máy H, dựng lại đúng bộ case của leader, chạy từng đơn vị
bằng chính `run_batch.run_cases`.

## Key insights
- Helper KHÔNG tải gì (TC, sheet KT): dùng file xlsx + bảng ID ads leader ghi trong meta → cùng một bản sheet cho cả lượt,
  không tranh ghi `out/tc-<id>.xlsx` với leader.
- Không đo SDK lại (`sdk_probe` mở lại app): lấy `sdk`/`tab` từ meta.
- Không audit ID ads, không preflight plan tuần, không đo tay: việc của leader/Claude.
- Đơn vị bị chặn trên máy helper (Android/hãng máy: `precond_android.thieu_android`, `run_batch._thieu_co_dinh`) → để lại
  cho leader → kết quả case phụ thuộc máy y như hôm nay.

## Requirements
- `cli_check`: thêm `--tro-giup DIR`; nhánh sớm trong `_tren_may` (sau khi đã giữ khoá máy) → `chia_luot_tro_giup.chay`.
- `preflight.kiem_may(client, serial, package) -> list[muc]`: tách phần kiểm máy của `preflight.chay` (DRY, preflight gọi lại).
- `src/rcr/chia_luot_tro_giup.py` (mới, < 180 dòng) `chay(args, client, serial) -> dict`:
  1. đọc meta; `con_song(dir)` sai → thoát `{"bo_qua": "leader đã xong"}`.
  2. `kiem_may` có LOI, hoặc `versionName`/`versionCode` khác leader → thoát `{"loi": …}` (bot báo, không chạy).
  3. `rc_baseline.read`; nạp `ad_units._SHEET` từ meta; `tc_select.load_cases(meta.tc, baseline, meta.sdk, meta.tab)` +
     `rc_dex_keys.bo_sung` như `cli_check.py:259-269`; `khoa_rc.bat`.
  4. vòng: `bi_dung(dir, serial)` hoặc leader chết → dừng; `lay(dir, serial, loc=khong_bi_chan)`; None → thoát.
     Với `unit lock` (+ `khoa_rc.giu_don_vi` nếu `giu_rc`): `run_batch.run_cases(…, args_don_vi, goc=record_da_co,
     luot={"path": dir/kq-<serial>.luot.json, "meta": …})`; `xong(id)`.
  5. stdout 1 dòng JSON `{serial, so_don_vi, so_case, loi?}`; log stderr (bot ghi ra `dir/tro-giup-<serial>.log`).
- `args_don_vi`: Namespace từ cờ meta + `case=",".join(keys)`, `report=""`, `keep=False`, `tro_giup=dir` (để `mo()` trả None).
- Ghi nguyên tử cache DEX: `dex_check.py:82`.
- `AdbTransportError` (rút cáp) → để nổ, tiến trình thoát → unit lock nhả → leader thu hồi.

## Data flow
```
bot → rcr-check --package P --serial H --tro-giup DIR
  meta.json ─> kiem_may + so version ─> baseline(H) ─> load_cases(meta.tc)
  loop lay() → run_cases(unit) → kq-H.luot.json (leader đọc) → xong()
```

## Related code files
- Tạo: `src/rcr/chia_luot_tro_giup.py`, `tests/test_chia_luot_tro_giup.py`
- Sửa: `src/rcr/cli_check.py` (arg + 3 dòng rẽ nhánh), `src/rcr/preflight.py` (tách `kiem_may`), `src/rcr/dex_check.py`

## Implementation steps
1. Tách `preflight.kiem_may`, `tests/test_preflight.py` xanh.  2. `chia_luot_tro_giup` + arg.  3. Test với AdbClient giả
   (mẫu `tests/test_cli_check.py`): version lệch → không chạy case; leader đã đóng → thoát; 2 đơn vị → `kq-H.luot.json` đủ
   record, mỗi record có `may=H`; `dat_dung` giữa chừng → xong đơn vị đang chạy rồi thoát; đơn vị bị chặn trên H bị bỏ qua.

## Todo
- [ ] `kiem_may`  - [ ] `--tro-giup`  - [ ] vòng đơn vị  - [ ] DEX cache nguyên tử  - [ ] test

## Success criteria
Chạy tay 2 máy (debug build): `rcr-check … --case <20 case> --chuoi` trên A + `rcr-check --tro-giup <dir> --serial B`
→ file lượt A đủ 20 key, ~nửa có `may=B`.

## Risk
| Rủi ro | K×T | Giảm thiểu |
|---|---|---|
| Máy helper khác model → luồng FO khác (popup, toạ độ) | Trung×Trung | `fo_flow` vốn lái theo dump UI; FAIL sẽ qua 5d (Claude rà FAIL giả) như mọi máy |
| App Tester cài ra build khác (dev đẩy lại cùng version) | Thấp×Cao | so `versionCode` với leader, lệch → không chạy |
| Helper chạy code khác (pull giữa lượt) | Thấp×Thấp | `luot_file.phien_ban_code()` ghi trong record như cũ |

## Security
Helper giữ khoá máy của chính nó; mọi lệnh adb kèm `-s H` (qua `client`, serial truyền xuống mọi hàm).

## Next
Phase 05 (bot gọi lệnh này).
