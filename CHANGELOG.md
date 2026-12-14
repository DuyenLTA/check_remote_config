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
| `v7.0` | 10/12 | Bám plan tuần, verify kỹ hơn: việc của build theo dòng plan đúng version; plan tự đổi sẵn build → Fixing → sẵn build; verify chạy lại vùng ảnh hưởng của bản fix; SDK 3.7.2 chạy tab TC 3.7.2 rồi checklist Next-Gen; luật chỉ có trong memory máy cá nhân đưa vào repo |
| `v8.0` | 14/12 | Chia một lượt cho nhiều máy cùng PC: máy rảnh vào giúp app đang chạy, khoá RC xếp hàng theo package, một report gộp; nút «Chọn tất cả» ở menu duyệt bug |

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
| v7.0 | Plan tuần tự đúng trạng thái, QA không ghi tay; bản fix không làm hỏng chỗ khác | Plan tự đổi sẵn build (từ 09/12), Fixing (từ 10/12). Lượt AIP886 2.9.0 trước sửa chỉ lên report 54/120 case tab 3.7.2; từ 10/12 mọi case của tab lên report. Verify vùng ảnh hưởng mới gắn 10/12, chưa có lượt đo | Chưa đo đủ (gắn 10/12) |
| v8.0 | Một app có nhiều máy rảnh thì xong nhanh hơn, không lệch RC giữa các máy | Laptop, Pixel 4 + OPPO CPH2375, ADA895 tab 3.7.3, 15 case: 8 phút 57 giây (1 máy ~15 phút 40 giây, ~43% nhanh hơn); không trùng / sót case, testvsl sạch sau lượt. Bot Ubuntu tự chia: bật 14/12, chưa có lượt (chưa cắm máy) | Đạt phần chạy tay; bot tự chia chưa đo |

## v8.0 — 14/12/2026 · Chia một lượt cho nhiều máy

**Mục tiêu:** máy test rảnh trên cùng PC vào giúp lượt đang chạy, app xong sớm hơn mà không lệch Remote Config giữa các máy.

- Hàng case chung theo lượt, khoá file OS; chuỗi «Tiếp nối» chạy trọn trên một máy; máy chết giữa case thì case về hàng (`334480f`, `83a56e6`).
- Lệnh máy phụ `rcr-check --tro-giup <thư mục lượt>`: dùng bộ TC máy chính tải đầu lượt, khác version app thì không chạy; report có nhãn máy khi lượt chạy ≥ 2 máy (`53c8c1e`).
- Bot mời máy rảnh khi hàng đợi không còn job và lượt còn ≥ 6 case; cài build từ App Tester; dòng `🔀 Chia lượt` trên tin gốc; job mới vào thì máy phụ nhả máy; Dừng dừng cả máy phụ. Bật bằng `RCR_CHIA_LUOT=1` (`4f29727`, `433c138`).
- Khoá RC theo package (bản release): chỉ gắn / gỡ key của mình trong `testvsl`; cấm `dat` / `tra_het` khi có lượt chia cùng project; nhả khoá khi log SDK báo đã áp RC (2–4 giây); ai chờ trước vào trước; case ẩn / mở lại / kill giữ khoá cả case (`8336daf`, `c51fb96`, `e69db8d`, `1002fff`, `d1f3ec2`).
- Menu duyệt bug có nút «Chọn tất cả / Bỏ chọn tất cả»; menu Discord tối đa 25 mục, nút vẫn chọn đủ (`d714f75`).
- testvsl chỉ tự xoá khi đúng version, không còn key, không có lượt chia sống; QA báo pass phải kèm link rollout (`e082d8f`, `a50d2a7`).
- Lịch sử repo viết lại 14/12 (tác giả DuyenLTA); tag cũ trên máy đã theo commit mới. Tài liệu: `docs/rc-check/chia-luot-nhieu-may.md`.

## v7.0 — 10/12/2026 · Bám plan tuần, verify kỹ hơn

**Mục tiêu:** việc của build và trạng thái plan tuần lấy theo plan, không theo tin dev viết; bản fix được kiểm cả vùng nó đụng tới.

- Việc của build (SDK / next-gen / tính năng) lấy theo dòng plan tuần đúng version; verify bug chờ QA bấm «Chạy verify» (`9ea41ef`).
- Dev báo build khớp plan → plan «sẵn build»; mỗi version báo một lần, dev đẩy lại chỉ sửa tin gốc (`370ef0c`, `51ebb1e`).
- Báo dev check bug (bot báo hoặc QA tự nhắn `@… check bug`) → plan Testing → «Fixing»; dev đẩy bản fix, kể cả cùng version → «sẵn build» (`149f4a2`, `b5e28f2`, `bead1ac`).
- Verify bug: Claude đánh giá vùng ảnh hưởng của bản fix, chạy lại trong cùng lượt, case FAIL vào menu nháp bug (`a7601b9`).
- SDK 3.7.2 chạy tab TC 3.7.2 rồi checklist Next-Gen, điền 46 case SDKNG từ kết quả checklist; case tool không tự chạy vẫn lên report (`4c36d8b`, `4e4beb4`, `9ad477a`).
- Bot khởi động lại giữa job thì chạy tiếp; no fill thì BLOCKED ngay; case cần máy khác nhắn qa-auto một lần cuối lượt (`033a1fa`, `de76c55`, `f67613a`).
- Né popup AdMob validator; sửa chấm OB3 reload 303, màn tắt, native resume, gen ngầm (`565a256`, `30216f7`, `fa3262a`, `3b62e51`, `2d4d0e8`).
- Luật QA chỉ nằm trong memory máy cá nhân (bot không đọc) đưa vào repo; dòng version tab 3.7.2 chép từ 3.6.1 chấm theo SDK của tab (`8eaacbb`).
- Bản chép trên `Test-Chill/qa-team` có tag `rc-check-v4.0` → `rc-check-v7.0`. Diễn tập 10/12: `git checkout v6.0` → `git checkout main`, `git describe --tags` đổi v7.0 → v6.0 → v7.0.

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
