# rc-check — báo lại trên tin gốc qa-auto (lượt tay / agent, chi tiết mục 7)

Bot tự làm phần này ở lượt bot (`src/rcr/bot_tin_goc.py`). Lượt **chạy tay hoặc agent** (chạy nốt case, đo tay, sửa
report) thì Claude tự làm y như bot (user chốt 09/11, 16/11, nhắc lại 09/12/2026):

1. **Một job một tin gốc:** sửa tin gốc của lượt (`fetch_message` → `edit`), không gửi tin mới. Đính file report HTML
   **bản cuối** (đã `--gop` đủ mọi bộ) + số PASS/FAIL từng bộ.
2. **Danh sách bug đổi** thì dựng lại menu tick bằng `bot_giao_dien` (`rcr:chon:<msg_id>`) rồi edit; edit không truyền
   `view` thì Discord giữ menu cũ.
3. **Xong thì reply đúng một dòng tag QA duyệt** (`DISCORD_DUYET_USER_IDS`) như `bot_tin_goc.ping_xong`:
   ``🔔 **<MÃ>** `<version>` xong — <tóm tắt> (xem tin gốc)``, vì sửa tin thì không ping ai.
4. Không tự publish artifact; cần link thì QA tự gọi `/publish-report` (chốt 01/12/2026).
