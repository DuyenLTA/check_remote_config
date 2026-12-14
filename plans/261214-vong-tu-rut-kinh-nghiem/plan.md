---
title: "Vòng tự rút kinh nghiệm hằng tuần cho bot rc-check"
description: "Sau mỗi lượt bot ghi tín hiệu (không AI); mỗi tuần Claude soát tín hiệu, tìm mẫu lặp, đề xuất sửa; chỉ chủ bot duyệt bằng nút Discord; đề xuất đã duyệt thành code + test trong phiên Claude thường."
status: pending
priority: P2
effort: 21h
branch: master
tags: [rc-check, bot, discord, claude-headless, kinh-nghiem, metrics]
created: 2026-12-14
---

# Vòng tự rút kinh nghiệm (bot rc-check)

## Mục tiêu
Bot tự ghi lượt nào tốt / dở → mỗi tuần một lượt Claude (chỉ đọc) gom mẫu lặp thành đề xuất sửa → **chỉ chủ bot**
(`DISCORD_DUYET_USER_IDS`, `bot_hoi_dap.la_chu` `src/rcr/bot_hoi_dap.py:137`) bấm Đồng ý / Bỏ / Sửa lại → đề xuất duyệt
vào hàng chờ, phiên Claude thường làm code + test. AI **không bao giờ** tự sửa luật chấm.

## Quyết định đã chốt (không mở lại)
1. Nhịp tuần. 2. Chỉ chủ bot duyệt.
3. (đề xuất planner) Duyệt → hàng chờ + phiên Claude thường làm (phương án b). Bot không tự sửa / commit / push code.

## Luồng dữ liệu 1 dòng
Job xong (`bot_job_check.bao_ket_qua` / `bot_job_verify._bao_ket_qua`) + bấm menu bug (`bot_nut_bam.review_bug`)
→ `out/tin-hieu-luot.jsonl` (append) → thứ Hai 08:00: Python gom 7 ngày thành **mẫu lặp** (≥2 lượt khác nhau) + số đo
tuần này / tuần trước → Claude read-only nhận mẫu, trả `DE_XUAT: [...]` → code kiểm (mẫu có thật, file có thật) →
tin tổng kết + thread ở qa-auto, mỗi đề xuất một tin 3 nút `rcrkn:<hd>:<id>` → trạng thái `out/kinh-nghiem/de-xuat.json`
→ duyệt: thêm `out/kinh-nghiem/hang-cho-lam.jsonl` + file JSON đính kèm tin → phiên Claude thường làm theo `/ap-dung-de-xuat`.

## Phase
| # | Phase | Effort | Phụ thuộc | Trạng thái |
|---|---|---|---|---|
| 01 | [Sổ tín hiệu mỗi lượt](phase-01-so-tin-hieu-moi-luot.md) | 4h | – | pending |
| 02 | [Nhắc menu bug quên duyệt](phase-02-nhac-menu-bug-quen-duyet.md) | 2h | 01 (`luc_menu`) | pending |
| 03 | [Gom mẫu lặp + số đo tuần (không AI)](phase-03-gom-mau-lap-va-so-do-tuan.md) | 4h | 01 | pending |
| 04 | [Claude soát tuần → đề xuất JSON](phase-04-claude-soat-tuan-de-xuat.md) | 3h | 03 | pending |
| 05 | [Đăng Discord + nút chủ bot + trạng thái](phase-05-dang-discord-nut-chu-bot.md) | 5h | 04, 02 | pending |
| 06 | [Hàng chờ làm, lệnh áp dụng, docs, rollout](phase-06-hang-cho-lam-docs-rollout.md) | 3h | 05 | pending |

02 và 03 song song được sau 01. 04→05→06 tuần tự.

## Sở hữu file (phase song song không đụng chung)
- 01: `tin_hieu_luot.py` (mới), `bot_job_check.py`, `bot_job_verify.py`, `bot_nut_bam.py`, `bot_hop_thu_bug.py`, `bot_hang_doi.py` (`TRUONG_LUOT`), `cham_tay.py`
- 02: `bot_nhac_menu_bug.py` (mới), `discord_bot.py` (1 dòng `setup_hook`)
- 03: `tin_hieu_tong_hop.py`, `tin_hieu_so_do_tuan.py`, `cli_kinh_nghiem.py` (mới), `pyproject.toml`
- 04: `kinh_nghiem_claude.py` (mới)
- 05: `kinh_nghiem_trang_thai.py`, `bot_kinh_nghiem_tuan.py`, `bot_nut_kinh_nghiem.py` (mới), `discord_bot.py` (sau 02)
- 06: `cli_kinh_nghiem.py` (sau 03, lệnh `hang-cho`), `.claude/commands/ap-dung-de-xuat.md`, `docs/rc-check/vong-tu-rut-kinh-nghiem.md` (mới), `README.md`, `docs/kb-changelog.md` (quy ước)

## Cờ (đọc qua `cau_hinh_bot.env`, có `bot.env`)
- Sổ tín hiệu: luôn bật (ghi file, bọc try/except, không đổi luồng job).
- `RCR_NHAC_MENU_BUG_GIO` mặc định `24`; `0` = tắt nhắc.
- `RCR_KINH_NGHIEM_TUAN` mặc định `1` trên bot chính; `0` = tắt lượt Claude tuần. Máy phụ không chạy vòng nào.

## Thành công khi (đo được)
- Mỗi lượt Check/verify xong có đúng 1 dòng `luot` trong jsonl; bấm Log Jira / Không có bug thật có 1 dòng `menu_bug`.
- Menu bug mở > 24h → chủ bot nhận đúng 1 DM nhắc / menu; tuần sau đo % menu chưa duyệt (14/12: ~65%) giảm.
- Thứ Hai: 1 tin tổng kết 4 số đo (tỉ lệ bug giả, % case chấm tay, lỗi tool/lượt, giây TB/case) so tuần trước.
- Người khác chủ bot bấm nút đề xuất → không đổi trạng thái (test). Không có đường code nào sửa file repo từ bot.
- Toàn bộ test cũ xanh: `.venv/Scripts/python.exe -m pytest -q`.

## Rollback
`RCR_KINH_NGHIEM_TUAN=0`, `RCR_NHAC_MENU_BUG_GIO=0` + restart khi rảnh. Mỗi phase một commit, revert độc lập; file
`out/tin-hieu-luot.jsonl`, `out/kinh-nghiem/` chỉ thêm, xoá được không ảnh hưởng gì.

## Ngoài phạm vi (YAGNI)
Bot tự viết code (phương án a); đọc Jira "Not a bug"/resolution; tín hiệu checklist Next-Gen (`out/sdk-*/`); gom tín
hiệu từ máy phụ; dashboard web.

## Đã chốt với user (14/12/2026)
- Tự rà mỗi tuần; chỉ chủ bot duyệt (= `DISCORD_DUYET_USER_IDS`, cùng nhóm bấm nút build).
- Đề xuất đã duyệt: bot KHÔNG tự sửa code; `/ap-dung-de-xuat` trên laptop đọc thẳng thread đề xuất qua Discord API (token bot laptop đã có), làm code + test, push Test-Chill/IAA-Tester qua subtree.
