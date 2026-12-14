# Phase 05 — Đăng Discord, nút chủ bot, trạng thái bền

## Context
- Định tuyến nút: `discord_bot.on_interaction` `src/rcr/discord_bot.py:208-214` — tiền tố `rcrhoi:` đi riêng (`:211`),
  còn lại vào `bot_nut_bam.xu_ly`, hàm này tách `rcr:<hd>:<msg_id>` thành 3 phần và tra `bot.q.tin_cua` (`bot_nut_bam.py:48-58`).
  → Đề xuất KHÔNG dùng tiền tố `rcr:` (không phải build, sẽ ra "Bot không còn nhớ build này"); dùng `rcrkn:<hd>:<id>`
  giống mẫu `rcrhoi` (`bot_hoi_dap.py:163-171`, view `timeout=None`, khởi động lại vẫn bấm được).
- Chỉ chủ bot: `bot_hoi_dap.la_chu` `:137`; người khác bấm → `bot_nut_bam.bao_chu_bam_nut` `:36-45` (báo riêng chủ bot).
- Lịch tuần: mẫu `bot_don_forum_chu_nhat.toi_luot/_doc/vong_lap` `:25-57` (file `lan_cuoi` chống chạy lại khi restart).
- Kênh: `bot._kenh_qa()` `discord_bot.py:134` (qa-auto). Embed: `bot_tin_goc.embed` `bot_tin_goc.py:21`.
- Ghi file nguyên tử: mẫu `HangDoi.luu` `bot_hang_doi.py:161-167` (ghi `.tmp` rồi `replace`).
- `discord_bot.py` đã 341 dòng → chỉ thêm 3 dòng, logic nằm ở module mới.

## Overview
Thứ Hai 08:00 (giờ máy bot): gom 7 ngày (phase 03) → Claude (phase 04) → tin tổng kết ở qa-auto + thread "🧠 Rút kinh
nghiệm tuần dd/mm" chứa mỗi đề xuất một tin với nút **Đồng ý / Bỏ / Sửa lại**; tag chủ bot một lần ở tin tổng kết.

## Kiến trúc
`kinh_nghiem_trang_thai.py` (~110 dòng) — file `out/kinh-nghiem/de-xuat.json`:
`{"lan_cuoi":"2026-12-21","de_xuat":{id:{...de_xuat, trang_thai:"cho|duyet|bo|da_lam", luc, kenh_id, msg_id,
  ai_bam, luc_bam, ghi_chu_chu}}}`; `doc/luu/cap_nhat/bi_chan(dau_van_tay, bay_gio)`.
Chống lặp: cùng `dau_van_tay` đang `cho` → không đăng lại; `bo` → chặn 4 tuần; `duyet` → chặn 2 tuần (thời gian làm);
`da_lam` → không chặn, nếu mẫu còn lặp thì đề xuất mới ghi "đã làm ngày X mà vẫn lặp N lần" (đóng vòng đo hiệu quả).
`bot_kinh_nghiem_tuan.py` (~170 dòng): `toi_luot(bay_gio, lan_cuoi)` (thứ Hai, ≥ 08h, chưa chạy hôm nay),
`async chay_tuan(bot)`: gom → lọc chặn → `asyncio.to_thread(kinh_nghiem_claude.soat, ...)` → `dang(...)`; ghi `lan_cuoi`
CHỈ sau khi đăng xong (lỗi Discord → 10 phút sau thử lại, không gọi Claude lần 2: cache kết quả `out/kinh-nghiem/tuan-<ngay>.json`).
Tin tổng kết: bảng 4 số đo tuần này/tuần trước (↑↓), số menu bug còn mở (> 24h, tính từ `bot.q.tin`), top 5 mẫu, số đề xuất.
Thread: `msg.create_thread(...)`; thiếu quyền → đăng thẳng qa-auto (log cảnh báo).
`bot_nut_kinh_nghiem.py` (~150 dòng): `TIEN_TO="rcrkn"`, `view(id)`, `view_da_duyet(id)` (nút "Đã làm xong"),
`async xu_ly(bot, it)`:
- Không phải chủ → `bot_nut_bam.bao_chu_bam_nut`.
- `duyet` → trạng thái `duyet`, append `out/kinh-nghiem/hang-cho-lam.jsonl`, sửa tin "✅ Đồng ý — @chủ — chờ phiên Claude
  làm (code + test)" + đính `de-xuat-<id>.json`, view còn nút "Đã làm xong".
- `bo` → `bo`, gỡ nút, ghi người bấm.
- `sua` → mở `discord.ui.Modal` (TextInput ≤1000 ký tự, custom_id `rcrkn:suagui:<id>`). Modal submit đến lại
  `on_interaction` (type `modal_submit`): đọc giá trị từ `it.data["components"]` (không cần view còn sống → restart an toàn);
  lưu `ghi_chu_chu`, xử lý như `duyet` (ghi chú đi kèm vào hàng chờ). Ghi chú KHÔNG bao giờ vào prompt Claude của bot.
- `xong` → `da_lam`.
- Đề xuất không còn trong file / đã xử lý → trả lời ephemeral, không đổi gì (bấm 2 lần an toàn).
Sửa `discord_bot.py`: `:110` thêm `asyncio.create_task(bot_kinh_nghiem_tuan.vong_lap(self))` (vòng tự kiểm cờ
`RCR_KINH_NGHIEM_TUAN`); `:211` thêm nhánh `startswith("rcrkn:")` → `bot_nut_kinh_nghiem.xu_ly`; import `:40-43`.

## Related code files
Tạo: 3 module trên. Sửa: `src/rcr/discord_bot.py` (≈3 dòng).

## Todo
- [ ] trạng thái + chống lặp  - [ ] vòng tuần + đăng  - [ ] nút + modal  - [ ] định tuyến  - [ ] test

## Tests
- `tests/test_kinh_nghiem_trang_thai.py`: ghi/đọc nguyên tử; chặn `bo` 4 tuần / `duyet` 2 tuần; `da_lam` không chặn.
- `tests/test_bot_kinh_nghiem_tuan.py`: `toi_luot` (CN → không; T2 07:59 → không; T2 08:00 → có; đã chạy → không);
  0 mẫu → không gọi `soat`; Claude lỗi → vẫn đăng số đo; Discord lỗi → không ghi `lan_cuoi`, lần sau dùng cache, `soat` gọi 1 lần.
- `tests/test_bot_nut_kinh_nghiem_chi_chu_bot.py` (mẫu `test_bot_nut_bam_chi_chu_bot.py`): người khác bấm Đồng ý → trạng
  thái giữ `cho`, chủ nhận DM; chủ bấm → `duyet` + 1 dòng hàng chờ; bấm lại → không thêm dòng; modal submit giả
  (`data.components`) → `ghi_chu_chu` lưu; người khác gửi modal → bị chặn.
- `tests/test_discord_bot_dinh_tuyen_rcrkn.py`: `rcrkn:` không rơi vào `bot_nut_bam.xu_ly`.

## Success criteria
Thứ Hai đầu tiên: 1 tin tổng kết + thread; restart bot rồi bấm nút cũ vẫn chạy; chỉ chủ bot đổi được trạng thái.

## Risk
| Rủi ro | K×T | Giảm |
|---|---|---|
| Bot tắt đúng 08:00 thứ Hai | TB×Thấp | `toi_luot` nhận cả ngày thứ Hai sau 08h, ngày sau vẫn chưa chạy → chạy bù (≤ thứ Tư) |
| Đăng trùng sau restart giữa chừng | Thấp×TB | cache kết quả + `lan_cuoi` sau khi đăng; mỗi đề xuất lưu `msg_id` |
| Tin > 2000 ký tự | TB×Thấp | đề xuất dùng embed (4096), cắt trường |
| Thiếu quyền tạo thread | TB×Thấp | rơi về đăng thẳng qa-auto |

## Security
Nút + modal kiểm `la_chu` ở MỌI nhánh (kể cả modal submit). Không đường code nào ghi file trong repo; chỉ `out/kinh-nghiem/`.

## Rollback
`RCR_KINH_NGHIEM_TUAN=0`; nút cũ vẫn trả lời (chỉ đổi trạng thái file). Revert commit gỡ cả định tuyến.
