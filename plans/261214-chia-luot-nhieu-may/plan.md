---
title: "Chia một lượt rc-check cho nhiều máy test cùng PC"
description: "Máy test rảnh (hàng đợi bot không còn job lấy được) nhảy vào lượt đang chạy trên cùng PC, nhận từng đơn vị case (chuỗi nguyên khối) từ hàng chung, kết quả gộp về 1 file lượt / 1 report / 1 menu bug."
status: in-progress
priority: P2
effort: 30h
branch: master
tags: [rc-check, bot, chia-luot, firebase, testvsl, adb]
created: 2026-12-14
---

# Chia lượt rc-check cho nhiều máy (cùng PC)

## Mục tiêu
Một app có bộ TC dài (60–120 case, 1–3 phút/case) chạy xong nhanh hơn: máy rảnh nhận bớt case từ lượt
đang chạy. Bật bằng `RCR_CHIA_LUOT=1` (mặc định tắt). Tắt cờ → hành vi y như hôm nay.

## Quyết định đã chốt (không mở lại)
1. Chỉ máy cắm cùng PC; khoá liên tiến trình = khoá file OS (`bot_hang_doi._khoa_file`).
2. Chỉ chia khi máy RẢNH và hàng đợi bot không còn job lấy được; có job → helper nhả máy sau đơn vị đang chạy.
3. Bản release: khoá RC theo package, giữ từ publish → pm clear → mở app → app lấy xong RC; case ẩn/mở lại/
   resume giữ khoá CẢ case (cả đơn vị nếu chuỗi). Bản debug: không khoá RC.

## Kiến trúc 1 dòng
Leader (`rcr-check` do Claude gọi) tạo thư mục lượt chia `out/chia-luot/<pkg>-<serial>-<hhmmss>/`
(queue.json + khoá) → bot thấy máy rảnh → cài build (gỡ + tải lại App Tester) → chạy
`rcr-check --package P --serial H --tro-giup <dir>` → helper lấy đơn vị, chạy bằng chính `run_batch.run_cases`,
ghi `kq-<H>.luot.json` → leader gộp record vào file lượt của mình sau mỗi case → Claude làm 5b–5d trên 1 file lượt.

## Phase
| # | Phase | Effort | Phụ thuộc | Trạng thái |
|---|---|---|---|---|
| 01 | [Hàng đơn vị + khoá file](phase-01-hang-don-vi-va-khoa-file.md) | 4h | – | done |
| 02 | [Khoá RC theo package (release)](phase-02-khoa-rc-theo-package.md) | 6h | 01 | done (spike hoãn) |
| 03 | [Leader lấy case từ hàng + gộp record](phase-03-leader-lay-tu-hang-va-gop-record.md) | 4h | 01, 02 | done |
| 04 | [Lệnh helper `--tro-giup`](phase-04-lenh-helper-tro-giup.md) | 5h | 01, 02, 03 | done |
| 05 | [Bot: kích hoạt, cài build, tiến độ, Dừng](phase-05-bot-kich-hoat-va-tien-do.md) | 5h | 04 | done |
| 06 | [Máy phụ (Windows) chia trong máy mình](phase-06-may-phu-chia-cuc-bo.md) | 2h | 05 | pending |
| 07 | [E2E 2 máy, rollout, docs](phase-07-e2e-rollout-docs.md) | 4h | 05 (06 tuỳ chọn) | pending |

Tuần tự 01→02→03→04→05. Spike tín hiệu "app lấy xong RC" (đầu phase 02) làm song song với 01.

## Sở hữu file (không phase song song nào đụng chung)
- 01: `chia_luot_don_vi.py`, `chia_luot_hang.py` (mới), `bot_hang_doi.py` (thêm `cho_khoa`)
- 02: `khoa_rc.py` (mới), `case_run.py`, `rc_patch.py`, `rc_verify.py`, `rc_firebase_app.py`, `apk_tai_nguyen.py`
- 03: `chia_luot_leader.py` (mới), `run_batch.py`
- 04: `chia_luot_tro_giup.py` (mới), `cli_check.py`, `preflight.py`
- 05: `bot_chia_luot.py` (mới), `discord_bot.py`, `bot_hang_doi.py` (`co_the_lay`), `bot_canh_may.py`, `bot_dung_luot.py`
- 06: `bot_may_phu.py`; 07: `docs/rc-check/chia-luot-nhieu-may.md`, `.claude/commands/rc-check.md`, `CHANGELOG.md`

## Ngoài phạm vi (YAGNI)
`rcr-iaa`, `rcr-gen-ngam`, `rcr-sdk-check` (Next-Gen), `/sub-check`, verify bug (ít case); chia khác PC;
định tuyến case theo hãng máy (case bị chặn trên máy helper để leader chạy).

## Thành công khi
- Cờ tắt: toàn bộ test cũ xanh, không đổi output.
- Cờ bật, 2 máy, bộ 40 case debug: thời gian chạy case giảm ≥ 35%, 1 file lượt chứa đủ 40 key, 1 report, 1 menu bug.
- Bản release 2 máy: không case nào `config_bi_de`/BLOCKED do RC lẫn giữa máy; `testvsl` sạch cuối lượt.
- Rút cáp helper giữa case → đơn vị về hàng, leader chạy nốt, report đủ case.

## Rollback
Gỡ `RCR_CHIA_LUOT` khỏi env bot + restart khi rảnh → mọi nhánh mới bị bỏ qua. Mỗi phase là commit riêng, revert độc lập.

## Đã chốt với user (14/12/2026)
1. Khoá RC bản release: spike tìm tín hiệu "app lấy xong RC" trong log; không có → đợi theo giờ sàn 8s / trần 45s. Bật chia cho cả release lẫn debug.
2. Ngưỡng mời helper: lượt còn ≥ 6 case chờ.
3. Case phụ thuộc máy (Android/hãng): leader chạy như hôm nay.
4. Report hiện cột "máy" CHỈ khi lượt có chia; lượt 1 máy giữ nguyên report.
5. Helper dùng LẠI file TC + bảng ID ads leader vừa tải đầu lượt (cả lượt chấm cùng 1 bản sheet), không tự tải.
