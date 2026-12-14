# Phase 07 — E2E 2 máy, rollout theo cờ, docs

## Context
- Chạy test: `.venv/Scripts/python.exe -m pytest -q` (Windows) / `.venv/bin/python -m pytest -q` (Ubuntu).
- Workflow Claude: `.claude/commands/rc-check.md` mục 4 (lệnh `--case … --chuoi --report`), 5b–5d (đo tay / chạy lại `--gop`).
- Docs: `docs/rc-check/*.md`, `CHANGELOG.md`, `docs/kb-changelog.md`.

## Overview
Priority P2 · pending · 4h. Chứng minh đúng (không lệch kết quả so với 1 máy) trước khi bật cờ trên bot chính.

## Test matrix
| Mức | Cái gì | Ở đâu |
|---|---|---|
| Unit | chia đơn vị / hàng / khoá / sổ RC / co_the_lay / mời helper / tiến độ | phase 01–06 |
| Tích hợp (không máy) | `run_cases` leader + helper giả ghi `kq-*.luot.json`; 2 tiến trình thật tranh `queue.lock`, `.rc-<pkg>.lock` | `tests/test_chia_luot_*` |
| E2E debug | 2 máy, tab SDK 40 case `--chuoi`: so verdict từng case với lượt 1 máy cùng build (chấp nhận khác ở case vốn không ổn định `khong_on_dinh`) | Ubuntu |
| E2E release | 2 máy, bản release `testvsl`: 0 case `config_bi_de`; cuối lượt `keys_dang_gan(testvsl)` rỗng; log thời gian chờ khoá RC | Ubuntu |
| E2E lỗi | rút cáp helper giữa case → đơn vị về hàng, report đủ; QA bấm Dừng → leader + helper chết, `testvsl` dọn; job mới vào giữa lượt → helper nhả | Ubuntu |
| Hồi quy | cờ tắt → toàn bộ `pytest -q` xanh, lượt bot thật 1 máy y như cũ | cả 2 |

## Rollout
1. Merge phase 01–05 với cờ tắt (mặc định). Không đổi gì trên bot.
2. Chạy E2E bằng tay trên Ubuntu (leader `rcr-check`, helper `--tro-giup` gõ tay) → rồi `RCR_CHIA_LUOT=1` cho bot Ubuntu, restart khi rảnh
   (luật: kiểm tiến trình con + khoá máy trước khi restart).
3. Theo dõi 3–5 lượt: thời gian / lượt, số case BLOCKED so với trước, phút chờ khoá RC.
4. Phase 06 + bật cờ trên laptop phụ.
5. Rollback: bỏ `RCR_CHIA_LUOT`, restart khi rảnh. Thư mục `out/chia-luot/` dọn tay được, không ai đọc khi cờ tắt.

## Docs
- Tạo `docs/rc-check/chia-luot-nhieu-may.md`: khi nào chia, ngưỡng `RCR_CHIA_LUOT_TOI_THIEU`, khoá RC, cách đọc dòng `🔀`,
  cách chạy helper bằng tay, dọn thư mục.
- `.claude/commands/rc-check.md`: 2 dòng ở mục 4/5b — record có `may` khác serial lượt là case máy khác chạy; đo tay / chạy lại
  vẫn trên `--serial` của lượt; không tự gọi `--tro-giup`.
- `CHANGELOG.md` + `docs/kb-changelog.md`.

## Related code files
- Tạo: `docs/rc-check/chia-luot-nhieu-may.md`  · Sửa: `.claude/commands/rc-check.md`, `CHANGELOG.md`, `docs/kb-changelog.md`

## Todo
- [ ] E2E debug  - [ ] E2E release  - [ ] E2E lỗi  - [ ] bật cờ Ubuntu  - [ ] theo dõi 3–5 lượt  - [ ] docs

## Success criteria (đo được)
- Lượt 40+ case debug 2 máy: thời gian chạy case giảm ≥ 35% so với 1 máy cùng build.
- Release 2 máy: 0 `config_bi_de`, `testvsl` sạch cuối lượt, verdict khớp lượt 1 máy (trừ case `khong_on_dinh`).
- 1 tin gốc, 1 report, 1 menu bug mỗi job.

## Risk
| Rủi ro | K×T | Giảm thiểu |
|---|---|---|
| Release ít lợi vì nhiều case giữ khoá cả case | Trung×Thấp | đo phút chờ khoá; nếu > 50% thời gian thì chỉ bật cho bản debug (cờ phụ `RCR_CHIA_LUOT_RELEASE=0`) |
| Kết quả lệch giữa máy khác model | Trung×Trung | so verdict ở bước E2E; lệch có hệ thống → để leader chạy tab đó |

## Security
Không đẩy file `out/` lên git (đã ignore); không commit token.

## Next
Sau 1 tuần ổn định: cân nhắc định tuyến case theo hãng máy (ngoài phạm vi hiện tại).
