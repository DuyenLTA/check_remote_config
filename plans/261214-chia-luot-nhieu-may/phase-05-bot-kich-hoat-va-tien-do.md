# Phase 05 — Bot: kích hoạt helper, cài build, tiến độ, Dừng

## Context
- Vòng chia job bot chính: `discord_bot.py:227` `worker`; máy rảnh `:246-247` (không trong `self.ban`, không `may_ban`);
  `self.q.co_cho()` `:248`; `self.q.lay()` `:263`; `self.ban[serial] = msg_id` `:266`; `_chay_tren` `:283` giải phóng `:285-286`.
- Hàng đợi: `bot_hang_doi.HangDoi.co_cho` `:183` (KHÔNG xét luật cùng package) vs `lay` `:202` (xét `ban` package `:209`) →
  `co_cho()` có thể True trong khi `lay()` trả None.
- Cài build: `bot_cong_viec.cai(package, version, loai, serial)` `bot_cong_viec.py:61` → `rcr-cai-build` → `app_tester_ui.cai`
  `app_tester_ui.py:285` (`pm uninstall` `:296` rồi tải lại release từ App Tester).
- Chạy tiến trình có Dừng: `bot_tien_trinh.bat_dau(khoa, chu)` `:31`, `chay(cmd, khoa, timeout)` `:75`, `dung(khoa, ly_do, chu)` `:62`.
- Canh mất máy: `bot_canh_may.kiem(bot, san)` `:46` dùng `bot.ban`.
- Dừng: `bot_dung_luot.bam_dung` `:38` tìm serial theo `bot.ban` `:52`; dọn RC `_don_rc` `:73` (`tra_het`).
- Tin gốc job: nội dung đặt lúc chạy `bot_job_check.py:157` ("📲 Đã cài… Đang chạy /rc-check…").

## Overview
Priority P2 · code xong, chờ kiểm máy thật · 5h. Bot quyết khi nào máy rảnh nhảy vào lượt, cài build, chạy helper, nhả máy khi có job, hiện tiến độ.

## Key insights
- Helper KHÔNG nằm trong `bot.ban` (nếu có, `bam_dung` `:52` có thể bắt nhầm serial helper thay vì leader) → dict riêng
  `bot.tro_giup: dict[serial, msg_id]`; mọi chỗ tính "máy rảnh" loại cả `tro_giup`.
- Chỉ lượt do bot chạy mới tham gia được (cần `version`/`loai_ban` để cài): lượt tìm bằng `dang-chay-<serial>.json` với
  `serial ∈ bot.ban`.

## Requirements
- `HangDoi.co_the_lay() -> bool`: cùng điều kiện `lay()` nhưng không đánh dấu; `lay()` dùng lại nó (DRY).
- `src/rcr/bot_chia_luot.py` (mới, < 180 dòng):
  - `bat() -> bool`: `RCR_CHIA_LUOT == "1"`.
  - `luot_dang_chay(bot) -> list[dict]`: đọc `out/chia-luot/dang-chay-*.json`, giữ cái có leader trong `bot.ban` và
    `chia_luot_hang.con_song`; kèm `tien_do`.
  - `moi_tro_giup(bot, may_ranh)`: gọi mỗi nhịp `worker` SAU vòng `lay()`, chỉ khi `not q.co_the_lay()`. Với mỗi máy rảnh:
    chọn lượt có `cho` lớn nhất thoả `cho - TOI_THIEU * so_dang_cai(lượt) >= TOI_THIEU` (mặc định 6) → `bot.tro_giup[s] = msg_id`
    → task `_chay_tro_giup`.
  - `_chay_tro_giup(bot, job, serial, dir)`: `bot_tien_trinh.bat_dau(serial, msg_id)` → `to_thread(bot_cong_viec.cai, …)`
    (lỗi → log + bỏ, không đụng tin gốc) → `to_thread(bot_tien_trinh.chay, [rcr-check, --package, P, --serial, S,
    --tro-giup, DIR], S, timeout=TIMEOUT_BO_TC, env=moi_truong())` → `finally` pop `bot.tro_giup[s]`.
  - `nha_khi_co_job(bot)`: `q.co_the_lay()` True → `chia_luot_hang.dat_dung(dir, s)` cho mọi helper (xong đơn vị đang chạy thì thoát).
  - `cap_nhat_tien_do(bot)`: ≤ 1 lần/60s/lượt, chỉ khi đổi: sửa tin gốc, thay dòng cuối bắt đầu bằng `🔀`:
    `🔀 Chia lượt: N máy (A, B) · X/Y case xong`. Lấy nội dung hiện tại của tin, bỏ dòng `🔀` cũ, nối dòng mới (không đổi view/embeds).
  - `dung_tro_giup(msg_id, ly_do)`: `bot_tien_trinh.dung(s, ly_do, msg_id)` cho mọi `s` của job.
- `discord_bot.worker`: `ranh` loại `self.tro_giup`; sau vòng `lay` gọi `nha_khi_co_job`, `moi_tro_giup`, `cap_nhat_tien_do`
  (mọi gọi bọc try/except như khối máy phụ `:268-281`, lỗi không chặn chia job).
- `bot_canh_may.kiem`: canh `dict(bot.ban) | bot.tro_giup` (helper mất cáp quá 5 phút → giết tiến trình helper; đơn vị về hàng).
- `bot_dung_luot.bam_dung`: sau khi dừng leader gọi `bot_chia_luot.dung_tro_giup` (cả lượt dừng → helper cũng dừng; `_don_rc`
  vẫn `tra_het` như cũ vì không còn ai chạy).

## Data flow
```
worker nhịp 5s: adb devices → ranh → lay() cho job ─┐
                                                    └ không còn job lấy được → moi_tro_giup → cai(H) → rcr-check --tro-giup
có job mới → nha_khi_co_job → helper xong đơn vị → thoát → máy H rảnh → nhịp sau lay() giao job cho H
tien_do(dir) ──60s──> sửa tin gốc (dòng 🔀)
```

## Related code files
- Tạo: `src/rcr/bot_chia_luot.py`, `tests/test_bot_chia_luot.py`
- Sửa: `src/rcr/discord_bot.py`, `src/rcr/bot_hang_doi.py`, `src/rcr/bot_canh_may.py`, `src/rcr/bot_dung_luot.py`

## Implementation steps
1. `co_the_lay` + test (`tests/test_bot_hang_doi.py`: job cùng package đang chạy → `co_cho` True, `co_the_lay` False).
2. `bot_chia_luot` + test với bot giả (mẫu `tests/test_bot_canh_may.py`, `tests/test_bot_dung_luot.py`): cờ tắt → không làm gì;
   còn job lấy được → không mời; dưới ngưỡng → không mời; 2 máy rảnh + cho=7 → mời 1 (lần 2 bị chặn bởi `so_dang_cai`);
   job mới vào → `dung-<serial>` được ghi; Dừng → `dung` gọi cho helper; tiến độ không sửa tin khi không đổi.
3. Hook `worker`, `canh_may`, `bam_dung`.

## Todo
- [x] `co_the_lay`  - [x] `bot_chia_luot`  - [x] hook worker  - [x] canh máy  - [x] Dừng  - [x] test

## Success criteria
Test xanh; chạy bot thật 2 máy, 1 job: tin gốc hiện `🔀 Chia lượt: 2 máy …` tăng dần; job thứ 2 vào giữa lượt → helper nhả
máy trong ≤ 1 đơn vị và job 2 bắt đầu trên máy đó.

## Risk
| Rủi ro | K×T | Giảm thiểu |
|---|---|---|
| Cài build trên helper ~3–5 phút, hàng cạn trước khi xong | Trung×Thấp | ngưỡng 6 case; helper vào thấy hết thì thoát ngay |
| Sửa tin gốc đè nội dung bước khác | Thấp×Trung | chỉ thay dòng `🔀`; không sửa khi job đã có `kq` |
| Rate limit Discord | Thấp×Thấp | 60s/lượt, chỉ khi đổi |
| Bot restart giữa lượt chia | Trung×Trung | tiến trình con chạy `start_new_session` (`bot_tien_trinh.py:84`) nên có thể sống sót [UNVERIFIED]: helper còn giữ khoá máy (`may_ban` True → bot không giao trùng) và tự thoát khi `leader.lock` trống; job chạy tiếp theo `chay_tiep_tu` (`bot_hang_doi.py:138`) như hôm nay |

## Security
Không quyền mới; lệnh helper truyền danh sách tham số (không shell), serial lọc bằng `SERIAL_RE` như `bot_chay_claude.py:351`.

## Next
Phase 06 (máy phụ), Phase 07 (E2E + bật cờ).
