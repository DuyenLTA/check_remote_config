---
description: Publish một report HTML của lượt chấm thành artifact claude.ai — chỉ khi user tự gọi, không nằm trong workflow
argument-hint: "<file .html | package | hang-cho> [--url <link artifact cũ>]"
---

Lệnh **dùng tay**. Workflow `/rc-check` và bot không tự publish nữa (user chốt 01/12/2026: phiên publish `/loop` tốn
token) — report mỗi lượt là file HTML, bot đính kèm vào tin gốc. User cần link artifact thì gọi lệnh này.

**Tham số `hang-cho`** (bot gõ vào phiên tmux `rcr-publish` khi QA gõ `/publish-report` trên Discord, 02/12/2026):
`<bin>/rcr-publish ds` → mỗi mục `{id, file, ten}`: làm bước 2 và 4 với `file`, publish mới (`icon` = `report`, không dò
link cũ, không chạy `rcr-artifact`), rồi `<bin>/rcr-publish xong <id> <link>` — bot tự thay link vào tin gốc. Danh
sách rỗng → trả lời "Không có report chờ." rồi dừng. Một mục lỗi thì bỏ qua, làm tiếp mục khác.

`<repo>` = thư mục repo `check_remote_config`. `<bin>` = `<repo>/.venv/bin` (Windows: `<repo>/.venv/Scripts`).

1. Tìm file:
   - Tham số là đường dẫn `.html` → dùng file đó.
   - Tham số là package → report mới nhất của package trong `<repo>/out/` (`ls -t <repo>/out/*<package>*.html | head -1`).
   - Không thấy file → dừng, nói đã tìm ở đâu.
2. Đọc nội dung trước khi publish, nhưng **qua bản sao đã bỏ ảnh**: report trung bình ~4 MB (tới ~15 MB), gần hết là
   ảnh base64 — đọc nguyên file đốt token và không vừa context. Tạo bản sao trong scratchpad:
   `sed -E 's#data:image/[a-z+]+;base64,[A-Za-z0-9+/=]+#data:image/png;base64,ANH#g' <file> > <scratchpad>/xem.html`,
   đọc hết bản sao đó; kiểm `<title>` là report lượt chấm do tool repo này sinh (`rcr-check`, `rcr-sdk-check`).
   **Publish file gốc** (giữ ảnh), không sửa nội dung report.
3. Link cũ: có `--url` thì dùng; không có thì `<bin>/rcr-artifact --package <package>` xem app đã có link chưa. Có link
   → publish vào đúng link đó (giữ link người ta đã chia sẻ); chưa có → publish mới, `icon` = `report`.
4. Tách tab Check ID ads: `<bin>/rcr-publish tach <file> <scratchpad>/pub-<id hoặc package>` — in ra `index.html`
   (+ `audit.html` khi report có tab audit). Trình xem artifact không chạy `<iframe srcdoc>` (tab hiện lại chính report,
   lồng hai lần), nên trang audit phải là file riêng. **Publish bằng `publish_files`** đúng các file lệnh in ra
   (`as` = `index.html`, `audit.html`; republish link cũ thì `mode` = `replace`), rồi ghi link: `<bin>/rcr-artifact --package <package> --url <link>` (lệnh tự báo Discord
   "Report đã publish"). **Không tự mở trang**, chỉ đưa link trong câu trả lời.

Không làm việc gì khác: không chạy lượt check, không sửa code.
