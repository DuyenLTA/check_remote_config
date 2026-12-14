# Phase 06 — Máy phụ (Windows, `RCR_VAI_TRO=phu`) chia trong chính máy mình

## Context
- Máy phụ chỉ xin job: `bot_may_phu.vong_may_phu` `bot_may_phu.py:224`; máy đang bận / có khoá → bỏ xin `:237-238`;
  xin lại mỗi `XIN_LAI` = 2h `:41`. Bot chính nhớ yêu cầu (`bot.xin_cho`), có job thì `giao` ngay (`chia_viec` `:159`).
- Nhận `giao`: `nhan_o_may_phu` `:181`; máy bận / có khoá → trả `tra` `:194-196`.
- Máy phụ không biết hàng đợi của bot chính → "hết job lấy được" chỉ suy ra được: đã `xin` mà chưa được `giao`.

## Overview
Priority P3 · pending · 2h · **làm sau khi phase 07 chạy ổn trên Ubuntu**. Cùng `bot_chia_luot`, chỉ khác điều kiện "rảnh".

## Key insights
- Bot chính giao ngay trong nhịp 5s khi có job → yêu cầu `xin` treo ≥ 60s = bot chính không có job cho máy đó.
- Máy helper vẫn phải tiếp tục "xin" để bot chính có đường giao job khi hàng có việc → nhận `giao` cho máy helper =
  tín hiệu "có job": đặt `dung-<serial>`, chờ helper thoát (≤ 1 đơn vị, trần 20 phút) rồi chạy job.

## Requirements
- `vong_may_phu`: máy trong `bot.tro_giup` coi như rảnh khi xét xin (không bị `may_ban` gạt `:237`).
- Điều kiện mời helper ở máy phụ: `bot_chia_luot.bat()` và máy đã `xin` ≥ 60s chưa được `giao` (`bot.da_xin[serial]`).
- `nhan_o_may_phu`: `serial in bot.tro_giup` → `chia_luot_hang.dat_dung` + chờ `bot.tro_giup` nhả serial (poll 5s, trần
  20 phút; quá trần → `tra` như cũ) → chạy job như thường.
- Tiến độ trên tin gốc: máy phụ sửa được tin bot (chung token, `bot_may_phu.py` docstring `:20-22`) → dùng lại
  `bot_chia_luot.cap_nhat_tien_do`.

## Related code files
- Sửa: `src/rcr/bot_may_phu.py` (~25 dòng), test: `tests/test_bot_may_phu.py`

## Implementation steps
1. Hook xin / nhận `giao` / mời helper.  2. Test: xin treo < 60s → không mời; ≥ 60s → mời; `giao` cho máy helper → ghi
   `dung-<serial>`, chạy job sau khi helper nhả; helper không nhả trong trần → `tra`.

## Todo
- [ ] hook xin  - [ ] hook giao  - [ ] mời helper  - [ ] test

## Success criteria
Laptop 2 máy: 1 lượt bot giao → máy thứ 2 vào làm helper; job mới vào → helper nhả, job chạy trên máy đó.

## Risk
| Rủi ro | K×T | Giảm thiểu |
|---|---|---|
| Job chờ helper nhả tới 20 phút | Trung×Trung | trần 20 phút rồi `tra`; đơn vị 1 case ~1–3 phút, chuỗi dài mới lâu |
| `thu_hoi_job_treo` (`HAN_MAY_PHU` 30 phút) nhầm | Thấp×Trung | helper không phải job → không gửi/không cần `song`; job leader vẫn gửi `song` như cũ |

## Security
Không đổi kênh điều phối, không loại tin mới.

## Next
Phase 07 bật cờ trên laptop sau Ubuntu.
