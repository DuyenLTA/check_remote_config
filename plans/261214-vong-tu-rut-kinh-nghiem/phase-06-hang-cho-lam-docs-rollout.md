# Phase 06 — Hàng chờ làm, lệnh áp dụng, docs, rollout

## Context
- Bot chính chạy trên Ubuntu từ monorepo `~/IAA-Tester/bot/rc-check-bot` (Test-Chill/IAA-Tester, nhận code qua subtree pull từ repo gốc laptop
  `check_remote_config` trên Windows; mốc 1bacd11 = rc-check-v8.0). Repo gốc mới là nơi sửa code.
- Quy ước sửa luật vì đầu ra sai: thêm dòng "Bài học" `docs/kb-changelog.md:9-12`; luật QA đã chốt
  `docs/rc-check/luat-qa-da-chot.md`; "luật chốt phải vào code + test".
- Lệnh Claude của repo: `.claude/commands/` (`rc-check.md`, `publish-report.md`, `sub-check.md`).

## Chọn cách làm sau khi duyệt: (b) hàng chờ + phiên Claude thường
| Tiêu chí | (a) Bot tự chạy Claude sửa code trong worktree | (b) Hàng chờ + phiên Claude thường |
|---|---|---|
| Đúng repo | Sai: bot sửa bản trong IAA-Tester trên Ubuntu, repo gốc Windows lệch, phải đồng bộ ngược | Đúng: sửa ở repo gốc, đồng bộ như mọi bản vá |
| Quyền | Cần `Edit/Write/Bash` headless trên máy chạy bot 24/7 | Bot giữ chỉ-đọc |
| Review | Diff chưa ai xem nằm trên máy bot; rủi ro restart nạp code dở | Người + `code-reviewer` + test trước commit |
| Chi phí | Thêm 1 lượt Claude dài / đề xuất | 0 ở bot |
→ **Chọn (b).** (a) để sau nếu hàng chờ đọng > 2 tuần (đo bằng số dòng `duyet` chưa `da_lam`).

## Overview
Đóng vòng: đề xuất đã duyệt có chỗ nằm, có quy trình biến thành code + test, có cách đánh dấu đã làm.

## Kiến trúc
- `out/kinh-nghiem/hang-cho-lam.jsonl` (bot, phase 05) + file `de-xuat-<id>.json` đính tin Discord (chủ bot tải về / dán
  vào phiên Windows — xem câu hỏi mở 1).
- `rcr-kinh-nghiem hang-cho` (thêm vào CLI phase 03, ~20 dòng): in các đề xuất `duyet` chưa `da_lam` (chạy trên máy bot).
- `.claude/commands/ap-dung-de-xuat.md`: phiên Claude nhận JSON đề xuất → đọc `bang_chung`/`vi_du` → viết test tái hiện
  (đỏ) → sửa code/`data/*.yaml` → test xanh → nếu `loai=luat_cham` thêm dòng `docs/kb-changelog.md` (số trước → sau)
  + `luat-qa-da-chot.md` khi là luật QA → `code-reviewer` → commit (không nhắc mã đề xuất trong code/commit) → nhắc chủ
  bot bấm "Đã làm xong" sau khi bot Ubuntu đã kéo bản mới.
- Docs: `docs/rc-check/vong-tu-rut-kinh-nghiem.md` (luồng, file, cờ, số đo, giới hạn máy phụ); README mục bot thêm 4 dòng
  (cờ + lệnh); CHANGELOG chỉ khi gộp mốc lớn (v9.0) — theo quy ước `CHANGELOG.md:3-4`.

## Rollout
1. Merge 01 → deploy → kiểm 2–3 ngày jsonl có dòng đúng (`rcr-kinh-nghiem gom`).
2. Merge 02 → kiểm DM nhắc đầu tiên.
3. Merge 03–05 với `RCR_KINH_NGHIEM_TUAN=0` → chạy tay `rcr-kinh-nghiem gom` + một lần `soat` khô (không đăng) → bật `1`.
4. Thứ Hai đầu tiên: chủ bot duyệt thử 1 đề xuất, làm theo `/ap-dung-de-xuat` hết vòng.

## Todo
- [ ] `hang-cho` CLI  - [ ] lệnh `ap-dung-de-xuat.md`  - [ ] docs + README  - [ ] rollout 4 bước

## Tests
- CLI `hang-cho`: đọc file trạng thái giả → chỉ in `duyet` chưa `da_lam`.
- E2E tay trên Ubuntu: 1 lượt Check thật → dòng `luot`; bấm Không có bug thật → dòng `menu_bug`; `toi_luot` ép giờ (env
  test) → tin tổng kết + thread; tài khoản khác bấm → bị chặn.

## Success criteria
Sau 2 tuần: ≥1 đề xuất đi hết vòng (duyệt → code + test → "Đã làm xong") và mẫu đó giảm ở số đo tuần kế.

## Risk
| Rủi ro | K×T | Giảm |
|---|---|---|
| Hàng chờ đọng, không ai làm | TB×TB | tin tổng kết tuần liệt kê đề xuất `duyet` chưa làm |
| Quên subtree pull + push IAA-Tester | TB×TB | quy trình diff hiện có; ghi trong lệnh áp dụng |

## Câu hỏi còn mở
1. Phiên Claude trên Windows lấy đề xuất đã duyệt thế nào: đủ với file JSON đính tin Discord (tải tay), hay cần đường
   ssh/scp tới máy Ubuntu để đọc `hang-cho-lam.jsonl` trực tiếp?
2. `DISCORD_DUYET_USER_IDS` có thể nhiều id — tất cả đều là "chủ bot" được duyệt đề xuất (như nút build hiện nay), đúng không?
