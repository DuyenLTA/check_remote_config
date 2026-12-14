# Phase 02 — Khoá RC theo package (bản release)

## Context
- Publish RC: `src/rcr/rc_patch.py:96-99` gọi `rc_firebase.dat` (`rc_firebase.py:224`) — `dat` GỠ mọi key khác của `testvsl`.
- Trả RC: `rc_patch.py:113-116` gọi `rc_firebase.tra_het` (`rc_firebase.py:245`) — gỡ hết. Gọi qua `run_batch._try_restore`
  (`run_batch.py:100`, cuối chuỗi `:581`) và trong `case_run`.
- Thứ tự case release trong `case_run.apply_case`: patch `case_run.py:97` → `device_reset.prepare_firebase` `:98`
  (pm clear; old_user lái FO rồi tắt, `device_reset.py:195`) → log clear/`fa_log.bat` → `device_app.restart` `:119`
  → `rc_verify.verify` `:132`.
- `rc_verify.verify` bản release đọc **server** (`rc_verify.py:34-41` → `rc_firebase_app.gia_tri_that`), không đọc máy.
  Bị gọi lại ở `_noi_tiep` `case_run.py:155` và `verify_cuoi` `case_run.py:354`.
- Cùng package hiện không chạy song song vì đè `testvsl` của nhau: `bot_hang_doi.py:206-209`.
- Luật user: chỉ sửa giá trị điều kiện `testvsl` qua `rc_firebase._sua` (`rc_firebase.py:190`); song song thì cộng thêm
  `gan` / `tra(keys)`, không `dat`/`tra_het`.

## Overview
Priority P2 · pending · 6h. Tuần tự hoá "cửa sổ RC" giữa các tiến trình cùng package trên 1 PC, server sạch giữa 2 cửa sổ.

## Key insights
- App release chỉ nhận RC mới ở lần mở đầu sau `pm clear` (docstring `device_reset.py:196-198`). Sau khi app lấy xong,
  đổi server không ảnh hưởng case — TRỪ case ẩn/mở lại/kill/runtime/mất mạng lúc mở (app có thể fetch lại).
- Vì verify release so với server, gỡ key sau cửa sổ sẽ làm `_noi_tiep` và `verify_cuoi` báo lệch giả → phải dùng
  **ảnh server chụp trong cửa sổ**.
- Cửa sổ sạch: `gan(keys case)` → pm clear → mở → app lấy RC → `verify` (chụp ảnh) → `tra(keys case)` → nhả khoá.
  Cộng thêm/gỡ đúng key mình gắn = đúng luật `testvsl` dùng chung, và người sau không thấy key lạ.

## Requirements
`src/rcr/khoa_rc.py` (mới, < 150 dòng), trạng thái theo tiến trình (mỗi máy 1 tiến trình → không rò):
- `bat(package, dir_chia)` / `dang_chia() -> bool`: chỉ bật khi tiến trình là leader/helper của lượt chia.
- `cua_so(baseline)` async context: `bot_hang_doi.cho_khoa(out/.rc-<package>.lock, 3600)`; vào khoá đọc sổ
  `out/.rc-<package>.so.json` (key người giữ trước chết để lại) → `rc_firebase.tra(project, keys)` dọn; tái nhập được
  (đang giữ cả đơn vị → no-op).
- `dat_rieng(project, gia_tri)`: `_sua(gan(go(t, keys_minh - gia_tri), gia_tri))` — thay `dat` khi chia; ghi sổ trước publish.
- `tra_cua_minh(project)`: `tra(project, keys_minh)` rồi xoá sổ — thay `tra_het` khi chia.
- `giu_don_vi(baseline)` context: giữ khoá + key suốt đơn vị (case cần giữ cả case, `chia_luot_don_vi.can_giu_rc_ca_case`).
- `anh_server(project)`: ảnh `gia_tri_that` chụp trong cửa sổ; `rc_verify` dùng ảnh này khi `dang_chia()` và ngoài cửa sổ.
- `cho_app_lay_rc(client, baseline)`: tín hiệu "app lấy xong RC" (xem Spike), trần `device_reset.WAIT_FRC` (45s, `device_reset.py:52`).

Chèn (mỗi chỗ ≤ 5 dòng, chỉ khi `baseline.firebase and khoa_rc.dang_chia()`; ngoài ra giữ nguyên):
- `case_run.apply_case`: mở cửa sổ trước `:97`; sau `verify` `:132` → `cho_app_lay_rc` → đóng cửa sổ (trả key) trừ khi đang
  `giu_don_vi`. Lỗi giữa cửa sổ → `finally` trả key + nhả khoá.
- `rc_patch.patch` `:96-99` → `khoa_rc.dat_rieng`; `rc_patch.restore` `:113-116` → `khoa_rc.tra_cua_minh`.
- `rc_verify.verify` `:34-41` → dùng `khoa_rc.anh_server` nếu có.
- Ghi cache nguyên tử (2 tiến trình ghi cùng file): `rc_firebase_app.py:164` `CACHE_APP.write_text`, `apk_tai_nguyen.py:77`
  → `luot_file.ghi_nguyen_tu`.

## Spike — HOÃN tới khi thử máy thật (14/12/2026, user duyệt bỏ qua phần máy)
Đã code chỉ cách dự phòng: `khoa_rc.cho_app_lay_rc` chờ max(mở app + 8s, request ad đầu trong `ad_log`), trần
`device_reset.WAIT_FRC`. Chỗ cắm tín hiệu log sau này: `khoa_rc.tin_hieu_log(client, baseline) -> bool | None`
(hiện trả None = chưa biết). Bản gốc của mục Spike giữ nguyên bên dưới.

### Spike gốc (làm đầu phase, 1h) — tín hiệu "app lấy xong RC"
Bản release không đọc được sandbox → không dùng được cách `_activate_filled` (`device_reset.py:137-163`).
Thử trên 1 app release: (a) `setprop log.tag.FirebaseRemoteConfig DEBUG` / `VERBOSE` + logcat; (b) log SDK Apero lúc lấy RC;
(c) request ad đầu tiên sau mở (`ad_log`) hoặc app rời Splash (`fo_flow`). Chọn tín hiệu sớm nhất đáng tin; fallback
= max(foreground + 8s, request ad đầu tiên), trần 45s. Ghi kết quả đo vào phase này trước khi code.

## Data flow (release, 2 máy)
```
A: [khoá RC] dat_rieng(kA) → pm clear → mở → lấy RC → verify(ảnh) → tra(kA) [nhả] → lái/chấm (dùng ảnh)
B:                                      chờ khoá ......................[khoá RC] dat_rieng(kB) → ...
```

## Related code files
- Tạo: `src/rcr/khoa_rc.py`, `tests/test_khoa_rc.py`
- Sửa: `src/rcr/case_run.py`, `src/rcr/rc_patch.py`, `src/rcr/rc_verify.py`, `src/rcr/rc_firebase_app.py`, `src/rcr/apk_tai_nguyen.py`

## Implementation steps
1. Spike tín hiệu, ghi kết quả.  2. `khoa_rc.py` + test với `rc_firebase` giả lập template (mẫu `tests/test_rc_firebase.py`).
3. Hook `rc_patch`, `rc_verify`, `case_run`.  4. Ghi cache nguyên tử.  5. Test: `dang_chia()` False → gọi đúng `dat`/`tra_het`
   như cũ (test cũ `test_case_run_restore.py`, `test_rc_firebase.py` xanh); True → chỉ `_sua` với key của mình; sổ mồ côi
   được dọn; 2 tiến trình cùng package không chồng cửa sổ; `_noi_tiep` sau khi trả key vẫn `CONFIG_OK` nhờ ảnh.

## Todo
- [~] spike (hoãn, có fallback)  - [x] khoa_rc  - [x] hook case_run/rc_patch/rc_verify  - [x] cache nguyên tử  - [x] test

## Success criteria
Test đa tiến trình: không bao giờ 2 cửa sổ chồng nhau; sau lượt `keys_dang_gan(testvsl)` rỗng; không PUT nào đổi ngoài `testvsl`
(`chi_doi_dieu_kien` `rc_firebase.py:182` vẫn chặn).

## Risk
| Rủi ro | K×T | Giảm thiểu |
|---|---|---|
| App fetch lại ngầm (không ẩn/mở) sau khi trả key | Thấp×Cao | `verify_cuoi` không còn bắt được → giữ cờ tắt cho tới khi E2E (phase 07) so kết quả 1 máy vs 2 máy |
| Đơn vị giữ cả case chặn máy khác lâu | Cao×Trung (mất lợi tốc độ, không sai) | phase 03 xếp đơn vị giữ-RC xen kẽ; log thời gian chờ khoá |
| Tín hiệu lấy RC trả sớm | Trung×Cao | fallback có sàn 8s; E2E so `config_bi_de` |
| Rò sổ khi bị kill | Trung×Thấp | người sau dọn bằng sổ; Dừng lượt vẫn `tra_het` như cũ (`bot_dung_luot.py:73`) |

## Security
Không thêm quyền; mọi PUT vẫn qua `_sua` + `If-Match` + `chi_doi_dieu_kien`.

## Next
Phase 03/04 gọi `khoa_rc.bat` khi vào chế độ chia và `giu_don_vi` cho đơn vị cần giữ cả case.
