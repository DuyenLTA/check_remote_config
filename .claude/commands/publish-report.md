---
description: Publish một report HTML của lượt chấm thành artifact claude.ai — chỉ khi user tự gọi, không nằm trong workflow
argument-hint: "<file .html | package> [--url <link artifact cũ>]"
---

Lệnh **dùng tay**. Workflow `/rc-check` và bot không tự publish nữa (user chốt 01/12/2026: phiên publish `/loop` tốn
token) — report mỗi lượt là file HTML, bot đính kèm vào tin gốc. User cần link artifact thì gọi lệnh này.

`<repo>` = thư mục repo `check_remote_config`. `<bin>` = `<repo>/.venv/bin` (Windows: `<repo>/.venv/Scripts`).

1. Tìm file:
   - Tham số là đường dẫn `.html` → dùng file đó.
   - Tham số là package → report mới nhất của package trong `<repo>/out/` (`ls -t <repo>/out/*<package>*.html | head -1`).
   - Không thấy file → dừng, nói đã tìm ở đâu.
2. Đọc **toàn bộ** file trước khi publish; kiểm `<title>` là report lượt chấm do tool repo này sinh (`rcr-check`,
   `rcr-sdk-check`). Không sửa nội dung report.
3. Link cũ: có `--url` thì dùng; không có thì `<bin>/rcr-artifact --package <package>` xem app đã có link chưa. Có link
   → publish vào đúng link đó (giữ link người ta đã chia sẻ); chưa có → publish mới, `icon` = `report`.
4. Publish bằng tool Artifact, rồi ghi link: `<bin>/rcr-artifact --package <package> --url <link>` (lệnh tự báo Discord
   "Report đã publish"). **Không tự mở trang**, chỉ đưa link trong câu trả lời.

Không làm việc gì khác: không chạy lượt check, không sửa code.
