# Phase 01 — Hàng đơn vị case + khoá file

## Context
- Khoá OS hiện có: `src/rcr/bot_hang_doi.py:27` `_khoa_file` (msvcrt / fcntl, non-blocking), `:78` `giu_may(path)`
  (nhận path bất kỳ; chỉ tên `.may-<serial>.lock` mới bị `RCR_GIU_MAY` bỏ qua `:57`), `:96` `may_ban`.
- Chuỗi: `src/rcr/run_batch.py:140` `duong_chuoi(key, runnable)` lần ngược "Tiếp nối" bằng `fo_ngon_ngu.TIEP_NOI_RE`.
- Danh sách case leader: `run_batch.py:231` `hang = [k.strip() for k in args.case.split(",")]`.

## Overview
Priority P2 · pending · 4h. Module thuần (không adb) để leader và helper chia nhau đơn vị case qua 1 file JSON có khoá.

## Key insights
- Đơn vị = 1 case độc lập HOẶC cả chuỗi (đầu chuỗi + mọi case "Tiếp nối" có trong `--case`), giữ thứ tự gốc.
  Chuỗi luôn chạy nguyên khối trên 1 máy (`ke_lai_chuoi` `run_batch.py:160` vẫn hoạt động vì cả chuỗi nằm trong `hang` cục bộ).
- Sống/chết tiến trình đo bằng khoá OS, không bằng heartbeat: tiến trình chết → OS nhả khoá → không cần dọn.

## Requirements
- `chia_luot_don_vi.chia(case_keys, runnable) -> list[list[str]]` (key đầy đủ qua `tc_select.pick`, gộp theo đầu chuỗi
  bằng `duong_chuoi`; case gõ sai giữ nguyên thành đơn vị riêng để vòng lặp báo lỗi như cũ).
- `chia_luot_don_vi.can_giu_rc_ca_case(chosen) -> bool` (dùng ở phase 02/03): regex trên Action + Precondition:
  `act_compound.HOME_RE`, `MO_LAI_RE`, `KILL_RE` (`act_compound.py:39-44`), `act_resolver.LAUNCH_RE` (`act_resolver.py:56`) /
  `act_cau_fo.MO_LAI_TU_RE` (`act_cau_fo.py:41`) (dùng bởi `act_exec.py:49`), `chosen.get("runtime")`, `net_ctl.tat_truoc_khi_mo(precondition, steps)` (`net_ctl.py:47`, gọi ở `case_run.py:113`).
  Thừa còn hơn sót: sai thì chỉ chậm, không sai kết quả.
- `chia_luot_hang.py` (thư mục lượt chia):
  - `tao(goc: Path, meta: dict, don_vi: list[list[str]], giu_rc: list[bool]) -> Path` → `queue.json`
    `{don_vi:[{id, keys, giu_rc, trang_thai: cho|chay|xong, serial, luc}] , meta}` + `leader.lock` (leader giữ suốt lượt).
  - `lay(dir, serial, loc=None) -> dict|None`: dưới `queue.lock`; trước khi lấy, **thu hồi** đơn vị `chay` có
    `unit-<id>.lock` đang trống (người giữ đã chết) → về `cho`. Trả đơn vị + mở `unit-<id>.lock` (caller giữ bằng `with`).
  - `xong(dir, id)`, `tien_do(dir) -> {tong, xong, chay:{serial: n}, cho}`, `con_song(dir) -> bool` (leader.lock bị giữ).
  - Cờ nhả máy: `dat_dung(dir, serial)` / `bi_dung(dir, serial)` (file `dung-<serial>`).
- `bot_hang_doi.cho_khoa(path, han_s, nhip=0.2)`: context manager chờ có hạn dựa trên `_khoa_file` (cho `queue.lock`, khoá RC).

## Architecture / data flow
```
leader: chia(case_keys) ──> tao(dir) ──queue.json──> lay(serial) <── helper
                                         ▲  queue.lock (giữ ms)     │
         unit-<id>.lock (giữ suốt đơn vị) ┴── chết → OS nhả → lần lay() sau thu hồi
```
Ghi `queue.json` qua `luot_file.ghi_nguyen_tu` (`luot_file.py:54`) — tắt giữa chừng không hỏng file.

## Related code files
- Tạo: `src/rcr/chia_luot_don_vi.py`, `src/rcr/chia_luot_hang.py`, `tests/test_chia_luot_don_vi.py`, `tests/test_chia_luot_hang.py`
- Sửa: `src/rcr/bot_hang_doi.py` (thêm `cho_khoa`, ~20 dòng)

## Implementation steps
1. `cho_khoa` trong `bot_hang_doi.py` (mở fd, lặp `_khoa_file` tới hạn, hết hạn → `TimeoutError`).
2. `chia_luot_don_vi.chia` + `can_giu_rc_ca_case`.
3. `chia_luot_hang` các hàm trên; mọi đọc-sửa-ghi `queue.json` trong `cho_khoa(queue.lock, 30)`.
4. Test: chuỗi 3 case + 2 case lẻ → 3 đơn vị đúng thứ tự; case thiếu đầu chuỗi trong `--case` → đơn vị riêng;
   2 tiến trình (`multiprocessing`) cùng `lay` 50 lần không trùng; tiến trình giữ unit lock bị kill → `lay` sau thu hồi;
   `bi_dung` sau `dat_dung`.

## Todo
- [ ] `cho_khoa`  - [ ] `chia` + `can_giu_rc_ca_case`  - [ ] `chia_luot_hang`  - [ ] test đa tiến trình (Windows + Linux)

## Success criteria
Test mới xanh trên Windows (msvcrt) và Ubuntu (fcntl); không đổi hành vi module cũ (`pytest -q` toàn bộ xanh).

## Risk
| Rủi ro | Khả năng×Tác động | Giảm thiểu |
|---|---|---|
| msvcrt lock 1 byte khác flock khi đóng fd | Trung×Cao | test kill tiến trình thật trên cả 2 OS |
| Regex resume sót case | Trung×Cao (RC lẫn) | thiên về giữ khoá; test với Action thật từ tab 3.6.1/3.7.2 |

## Security
Chỉ file cục bộ trong `out/`; không mạng.

## Next
Phase 03 dùng `chia`/`tao`/`lay`; phase 02 dùng `cho_khoa`, `can_giu_rc_ca_case`.
