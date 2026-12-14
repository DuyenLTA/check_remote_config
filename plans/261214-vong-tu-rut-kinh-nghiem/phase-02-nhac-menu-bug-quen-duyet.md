# Phase 02 — Nhắc chủ bot menu bug quên duyệt

## Context
- Đo 14/12/2026: ~65% menu bug chưa ai duyệt.
- Menu "mở" = tin trong `bot.q.tin` (`bot_hang_doi.py:144`, lưu file `:161-167`) có `bugs` khác rỗng và `jira is None`
  (`review_bug` đặt `jira` khi Log / Không có bug thật: `bot_nut_bam.py:173`, `:224`).
- `luc_menu` gắn ở phase 01 (`bot_hop_thu_bug.gan_bug`).
- Mẫu vòng lặp nền: `bot_don_forum_chu_nhat.vong_lap` `src/rcr/bot_don_forum_chu_nhat.py:45-57` (wait_until_ready,
  `while not bot.is_closed()`, try/except, `asyncio.sleep(CHU_KY)`); đăng ký ở `discord_bot.py:108-109` (chỉ bot chính,
  máy phụ `return` ở `:99-101`).
- Mẫu nhắn riêng chủ bot: `bot_nut_bam.bao_chu_bam_nut` `src/rcr/bot_nut_bam.py:36-45` (lặp `bot.duyet`, `fetch_user().send`).
- Link tin: `bot._tin_qa(msg_id)` `discord_bot.py:138` → `jump_url` (tin Forum hoặc qa-auto).

## Overview
Mỗi 10 phút quét menu mở; menu mở quá `RCR_NHAC_MENU_BUG_GIO` (mặc định 24) giờ mà chưa nhắc → gom thành **một DM**
gửi chủ bot, liệt kê `MÃ version — n bug — link`. Mỗi menu nhắc đúng 1 lần cho mỗi `luc_menu`.

## Kiến trúc
- Đánh dấu nhắc trong chính tin: `c["nhac_luc_menu"] = c["luc_menu"]` rồi `bot.q.nho_tin(c)`. Menu dựng lại (lượt chạy lại
  → `luc_menu` mới) thì tự đủ điều kiện nhắc lại; không cần reset cờ.
- Tin cũ không có `luc_menu` (trước khi deploy) → BỎ QUA (không spam menu cũ); số menu cũ còn mở chỉ hiện trong báo cáo tuần.
- DM tối đa 20 dòng + "… còn N menu"; không tag ở qa-auto (luật "một job một tin gốc").

## Related code files
Tạo `src/rcr/bot_nhac_menu_bug.py` (~80 dòng): `GIO()` đọc env, `can_nhac(tin, bay_gio, gio) -> list[dict]` (thuần, test
được), `async nhac(bot)`, `async vong_lap(bot)` (CHU_KY=600).
Sửa `src/rcr/discord_bot.py:109` — thêm 1 dòng `asyncio.create_task(bot_nhac_menu_bug.vong_lap(self))` + import `:40-43`.

## Implementation steps
1. `can_nhac`: lọc `bugs and c.get("jira") is None and luc_menu and bay_gio - luc_menu >= gio*3600 and
   c.get("nhac_luc_menu") != luc_menu`; bỏ msg_id đang `bot.dang_log` (`discord_bot.py:84`).
2. `nhac`: lấy `jump_url` từng tin (lỗi fetch → dùng chữ `MÃ version` không link); gửi DM; gửi được ít nhất 1 chủ → đánh dấu.
3. Gửi hỏng toàn bộ → không đánh dấu, nhịp sau thử lại.

## Todo
- [ ] module + vòng lặp  - [ ] đăng ký setup_hook  - [ ] test

## Tests (`tests/test_bot_nhac_menu_bug.py`)
- `can_nhac`: 23h → không; 25h → có; đã nhắc cùng `luc_menu` → không; `luc_menu` mới → có; không `luc_menu` → không;
  `jira` đã có → không; env `0` → vòng lặp không gửi gì.
- `nhac` với bot giả: 3 menu → 1 DM chứa 3 dòng, cả 3 tin có `nhac_luc_menu`; DM lỗi → không đánh dấu.

## Success criteria
Menu > 24h nhận đúng 1 DM; restart bot không nhắc lại (trạng thái nằm trong `bot-hang-doi.json`).

## Risk
| Rủi ro | K×T | Giảm |
|---|---|---|
| Spam DM sau deploy | TB×TB | bỏ tin không có `luc_menu`; gom 1 DM / nhịp |
| `nho_tin` ghi file mỗi menu | Thấp×Thấp | chỉ khi có menu cần nhắc |

## Rollback
`RCR_NHAC_MENU_BUG_GIO=0` hoặc bỏ dòng `create_task`.
