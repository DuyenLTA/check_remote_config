# Changelog — rc-check

Chỉ đánh số theo **mốc lớn** (thay đổi cách làm việc của QA), không đánh từng bản vá nhỏ. Bản vá nằm trong
`git log`; luật chấm đổi vì đầu ra sai nằm ở `docs/kb-changelog.md`.

Mở lại bản cũ: `git checkout v2.0` (xem) rồi `git checkout main` (quay về). Mỗi version là một git tag.
Thư mục đang có file sửa dở thì mở bản cũ ra thư mục riêng, không đụng thư mục đang làm:
`git worktree add ../rcr-v2.0 v2.0` → xem / chạy → `git worktree remove ../rcr-v2.0`.
Diễn tập 08/12/2026 16:14: mở `v2.0` (commit `33c3b14`, 27/10, 108 file `src/rcr`) cạnh bản `main` (245 file), dọn xong thư mục đang làm giữ nguyên.

## Đọc nhanh: version nào làm gì

`git tag -n9` in đủ note này ngay cạnh từng tag.

| Tag | Ngày | Làm được gì |
|---|---|---|
| `v1.0` | 27/09 | Chạy đầu cuối bằng dòng lệnh: đặt RC, lái app, chấm, report HTML |
| `v2.0` | 27/10 | Bot Discord tự nhận build, cài từ App Tester, chạy `/rc-check` không người trên nhiều máy |
| `v3.0` | 30/10 | Vòng bug Jira (QA duyệt → log → verify), nhánh Next-Gen, check ID ads, dừng khi lệch plan tuần |
| `v4.0` | 11/11 | Vận hành 24/7: bot chính Ubuntu, chế độ chuỗi, bot tự ghi log lượt |
| `v5.0` | 25/11 | Phủ SDK tính năng: Widget, Rating, Daily Checkin, IAA, gen ngầm; tab TC 3.7.2 / 3.7.3; một report gộp |
| `v6.0` | 08/12 | Tự khép lượt + nhiều người dùng: QA báo pass thì bot xoá testvsl, ghi plan tuần; chỉ chủ bot bấm nút; report HTML đính tin gốc; no fill vào code chấm; tra Rollout; thời gian cả lượt |

## Mục tiêu đã đạt chưa

Số đo lấy từ `docs/usage-log.md`, log lượt bot trong `out/` và plan bot trong `docs/plan/`. Mốc so sánh: ~3 giờ test tay một bộ TC Remote Config.

| Version | Mục tiêu | Đo được | Đạt? |
|---|---|---|---|
| v1.0 | Một lệnh thay 3 giờ test tay | Sorapix 1.6.0 (10/10, 54 case): ~2 giờ máy nhưng phải sửa tool và chạy lại nhiều lần, cộng dồn ~5,5 giờ. Piclux 2.4.0 (24/10, 22 case): 50 phút nhưng là bản tạm, 16 case chưa chấm | Một phần: chạy được đầu cuối, thời gian chưa ổn định |
| v2.0 | QA không mở terminal, build mới tự được test | Lượt bot đầu 27/10 hỏng (Claude chờ duyệt quyền) → sửa cùng ngày. Từ 29/10 bot tự cài và chạy hết lượt; AIP886 2.7.0 (31/10): 31 phút | Đạt |
| v3.0 | FAIL thành bug Jira mà QA vẫn kiểm soát | AIHomeDesign 1.9.0 (02/11): 3 bug; AIP893 2.5.0 (05/11): 7 bug, đều qua QA tick rồi mới log. Verify bug Reviewing chạy được nhưng chưa thống kê số lượt | Đạt phần log; verify chưa có số đo |
| v4.0 | Chạy 24/7 không người trông, lượt full nhanh hơn test tay | Lượt full AIHomeDesign 270 phút (02/11) → 48 phút (03/11, 55 case, TB 54s/case); AIP893 46 phút; lượt bot AIP872 (05/11, 52 case) 138 phút. 24/7 trên Ubuntu từ 10/11, đang gom log bot | Đạt phần tốc độ; 24/7 chờ 1–2 tuần log |
| v5.0 | Một lượt test hết SDK + tính năng | 2.075 case tới 25/11, 93,4% có PASS/FAIL; 32/32 task có build trong plan tuần 09–27/11 | Đạt |
| v6.0 | QA chỉ còn 3 thao tác; người khác tự dựng và dùng | QA báo pass → bot tự xoá testvsl + ghi plan tuần (từ 26/11). 08/12: 1 QA khác trong nhóm tự dựng theo README, chạy lượt thật | Đạt |

## v6.0 — 08/12/2026 · Tự khép lượt, nhiều người dùng

**Mục tiêu:** QA chỉ còn bấm Check, duyệt bug, báo pass; người khác trong nhóm tự dựng và dùng được.

- QA báo test pass → bot tự xoá condition `testvsl` do bot tạo và ghi plan tuần «Released» + ngày release thực tế (`cdb6bf2`, `8aa5dfa`).
- Nút trên tin bot chỉ chủ bot bấm được; người khác bấm / hỏi thì bot nhắn chủ bot duyệt; lệnh slash ai cũng dùng (`65bbc8d`, `4b7507a`, `97c0593`).
- Report HTML đính thẳng vào tin gốc; publish artifact là lệnh riêng `/publish-report` (`700fe31`, `df76024`).
- No fill mà request đúng unit → PASS, luật vào code chấm IAA và bộ TC theo ID; `rcr-iaa` tự chấm dòng mô tả case `-01` (`0ec9bc9`, `98d8863`).
- Build ghi «fix» hoặc đẩy lại cùng version → chạy verify (`558bb67`); bug Jira gán đúng dev gửi build (`41f8690`, `cf9e258`).
- Gen ngầm / Rating chạy user free xem 1 rewarded, chỉ mua sub khi cần (`8e0b6f7`).
- `/rollout` tra trang Rollout + sheet Checklist trên Confluence, kể cả sheet không gắn nhãn (`76321ad`).
- Report ghi thời gian cả lượt (gồm cài app, check ID ads, chờ), không chỉ tổng thời gian lái case (`b9742d5`).
- IAA ghi ID sheet cạnh ID app ở mọi dòng chấm (`8a7815d`).
- Từ 08/12 có 1 QA khác trong nhóm kéo code về, tự dựng theo README và chạy lượt thật.

## v5.0 — 25/11/2026 · Phủ SDK tính năng

**Mục tiêu:** một lượt Check test hết SDK + các tính năng ghi trong tin build.

- Tự lái và chấm tab Widget, Rating, Daily Checkin, IAA (gồm Uninstall), gen ngầm; tab tính năng lái tới Home trước.
- Tin build ghi tính năng nào thì chạy hết, gộp một report (`b47820d`); QA gõ `/check` thì chỉ chạy đúng thứ gõ (`a71a907`).
- Tab TC 3.7.2, 3.7.3; mọi lượt check ID ads trước (`5d45ec7`).
- Tự tạo condition `testvsl` theo version khi QA bấm Check (`630414b`).

## v4.0 — 11/11/2026 · Vận hành 24/7

**Mục tiêu:** bot chạy liên tục không cần người trông, QA chỉ còn duyệt.

- Bot chính chạy 24/7 trên Ubuntu (systemd tự bật lại, chặn sleep, token Claude dài hạn); Windows là máy phụ nhận job.
- Mỗi build một thread trong forum qa-builds; mọi bước chỉ sửa tin gốc.
- `/policy-check` (Ads + Sub) là bước cuối mỗi lượt.
- Chế độ chuỗi (`--chuoi`): case "tiếp nối" chạy tiếp trên app đang mở → lượt full ~50 phút.
- Máy mất kết nối quá hạn → tự dừng lượt; build lệch plan tuần → nút "Chạy bỏ qua plan".
- Tạo được precondition "ad về muộn" bằng tường lửa Android 13+.
- File workflow tách thành luồng chính + tài liệu đọc khi cần, có test kiểm tính nhất quán.
- Bot tự ghi mỗi lượt vào `out/usage-log-bot.md` (người duyệt, thời gian, kết quả).

## v3.0 — 30/10/2026 · Vòng bug khép kín

**Mục tiêu:** từ FAIL tới bug Jira và verify mà không mất kiểm soát của QA.

- QA tick bug thật trên Discord → bot log Jira (nhãn `auto-qa`, marker case) → báo dev ở kênh project.
- Dev kéo bug sang Reviewing → bot cài build mới, chạy lại đúng case, PASS → Done, FAIL → To Do.
- Check ID ads (audit-fanout) trước khi chạy case; lệch ID không dừng lượt.
- Nhánh checklist Next-Gen cho SDK 3.7.0 / 3.7.1; chọn nhánh theo số SDK trong tin build.
- Dừng khi build khác plan tuần của QA.

## v2.0 — 27/10/2026 · Bot Discord

**Mục tiêu:** QA không phải mở terminal; build mới tự được test.

- Bot đọc tin báo build, hỏi QA (nút Check), cài bản từ App Tester, chạy `/rc-check` bằng Claude headless.
- Hàng đợi + khóa theo máy: nhiều điện thoại chạy song song.
- Prompt cố định, chỉ mở đúng danh sách tool; nội dung tin Discord không vào prompt.

## v1.0 — 27/09/2026 · Chạy đầu cuối bằng dòng lệnh

**Mục tiêu:** thay 3 giờ test Remote Config tay bằng một lệnh.

- Đọc baseline RC, nạp bộ TC, đặt giá trị trên một máy (không cần quyền admin Firebase), xác nhận sống qua lần mở app.
- Lái app theo câu Action, chấm từng dòng Expected bằng log / cây UI / ảnh.
- Report HTML dạng bảng testcase; slash command `/rc-check`.
