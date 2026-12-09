# Change log knowledge base — rc-check

KB của workflow này: `.claude/commands/rc-check.md` (quy trình, luật audit PASS/FAIL),
`src/rcr/data/*.yaml` (`ad_id_keys`, `ad_units`, `fo_flow`, `reset_rules`, `sdk_rules`, `ui_names`),
`docs/`, sheet "Check thông số KT" (tải lại mỗi lượt).

Mỗi lần sửa KB: thêm một dòng vào mục "Bài học" nếu sửa vì đầu ra sai, ghi số trước và sau.

## Bài học (sửa vì đầu ra sai)

| Ngày | Đầu ra sai | Sửa gì | Trước → sau |
|---|---|---|---|
| 19/11/2026 | AIP936 (OPPO f3466cdb): hộp thoại "System Launcher isn't responding" (launcher ANR 22:00) nằm đè màn app cả lượt, ảnh các bước bị che, R01-01 BLOCKED rồi mới PASS ở lần chạy lại | `anr_he_thong`: dump UI / trước mỗi ảnh chụp thấy ANR của tiến trình hệ thống (launcher, systemui…) thì bấm Wait; ANR của chính app giữ nguyên | Hộp thoại đè cả lượt → tự đóng |
| 20/11 | QA hay quên xoá condition `testvsl` sau khi test pass (7/14 project còn testvsl, AIP508 còn gán 6 key); bot không tự tạo condition nên lượt AIP508 1.1.0 (3) dừng ở bước "chưa nhắc version" | `/testvsl` tạo theo đúng version; nhắc xoá kèm nút khi QA báo test pass; chỉ đụng condition tài khoản bot tạo (đọc người tạo từ lịch sử version RC) | phải nhớ tự xoá/tạo trên Console → bot nhắc + bấm 1 nút |
| 19/11/2026 | Vòng /publish-report đứng 03:15–16:14 (phiên Claude chạm hạn mức tuần, tiến trình vẫn sống nên systemd không mở lại), report bot không có link | `bot_cho_publish`: report chờ quá 15 phút → bot tự `systemctl --user restart rcr-publish` (cách nhau ≥30 phút) rồi mới cảnh báo QA | ~13 giờ không link → ≤15 phút |
| 19/11/2026 | Report Next-Gen gộp chung "ngoài phạm vi" cả dòng app không có lẫn dòng tool không làm được (không fill, máy VN không ép UMP EEA, cần APK cũ) → không biết phần QA còn phải làm | `sdk_nextgen_ket.khong_lam_duoc` + report tách 2 mục và ghi 2 số | AIP924: 24 ngoài phạm vi → 15 không áp dụng · 9 tool không làm được |
| 16/11/2026 | Khoá máy theo CẢ job: bot / rcr-iaa / rcr-gen-ngam giữ khoá suốt lệnh, lệnh con biết cha giữ qua env `RCR_GIU_MAY`; máy bận thì báo bận, không chạy chồng | `bot_hang_doi.giu_may_ca_job`, `bot_chay_claude._khoa_job` | — |
| 16/11/2026 | Bộ case có "Tiếp nối" → tự bật `--chuoi` (quên cờ là pm clear giữa chuỗi, kết quả sai) | `run_batch.tu_bat_chuoi` | — |
| 16/11/2026 | Máy không chụp được màn Result (could not get idle state, Android 12) → bỏ các case sau cần gen, báo chạy máy Android 13+ | `bo_case_thieu_cong_thuc.KHONG_DUMP` | — |
| 16/11/2026 | Precondition "App bật màn Add widget" mà Test Data thiếu key → tự đặt `widget_screen_placement=true` | `data/precondition_config.yaml` | — |
| 16/11/2026 | Đo màu chữ có alpha (#FF0000 vẽ ra 236,0,0): chặt ra 0/0 thì đo lại ngưỡng 24, vẫn phải tách hẳn đối chứng | `mau_chu._dem_hai_ben` | — |
| 16/11/2026 | Bước "(không kill app)" không còn bị lái thành force-stop | `act_compound.KHONG_KILL_RE` | — |
| 16/11/2026 | Checkin AIP892 (khuôn beauty) + về Home chờ 60s (inter che) | `data/checkin_cong_thuc.yaml` | — |
| 16/11/2026 | Bot phải chấm hết dòng NEEDS_HUMAN / NOT_VERIFIABLE (mở ảnh của chính case) trước KET_QUA | `bot_chay_claude.NHAC_CHAM_HET` | — |
| 16/11/2026 | AIP921 lượt IAA + widget + rating mất ~6 giờ 40: rating chạy 23 case 34 phút ra 18 NEEDS_HUMAN cùng lý do "chưa có công thức gen"; khuôn IAA mới hỏng 2 lần, mỗi lần chạy cả 4 biến thể (~20 phút/biến thể) | `bo_case_thieu_cong_thuc`: case đầu báo thiếu công thức gen thì bỏ các case sau cần gen cùng loại (và case tiếp nối); `rcr-iaa chay` dừng khi biến thể đầu hỏng đoạn (`--chay-du` để chạy đủ) | rating 34 phút → vài phút; khuôn hỏng mất 20 phút thay vì 80 |
| 16/11/2026 | Công thức tính năng đã đóng gói dùng chung giữa các app cùng khuôn: gen ngầm `khuon_chung`, rating / checkin `khuon` + `nhan_dien` chữ Home; app mới không cần khai riêng, chữ lệch thì thêm vào regex khuôn | `src/rcr/cong_thuc_khuon.py`, `gen_ngam_may.cong_thuc` | — |
| 16/11/2026 | AIP921 rating R01-06 FAIL "popup không hiện ở Launcher" trong khi tool dừng ở bước gen (chưa tới chỗ popup) | `assert_check._ha_fail_khi_buoc_dung` hạ mọi FAIL vì vắng mặt (`VANG_MAT_RE`: không thấy / không hiện / không có request / không có event) khi tool dừng giữa bước | FAIL giả → đo tay |
| 13/11/2026 | AIP918 Linguza 3.7.2 chấm theo tab 3.6.1 nên R01-01 FAIL giả "kỳ vọng 3.6.1" | QA tạo tab "TC SDK 3.7.2"; `tc_catalog.CA_HAI_SDK` ghim tab 3.7.2 | Tab 3.6.1 + checklist → tab 3.7.2 + checklist |
| 13/11/2026 | Tab daily checkin AIP893 2.6.0: (1) Test Data mới "key=JSON đang chạy trên Firebase, sửa: f=x" bị đọc thành giá trị "JSON đang chạy…" + key rác → case dừng; (2) R05-01 FAIL / R01-04 BLOCKED vì sheet sửa sau lượt; (3) mọi bước checkin phải đo tay, câu "Mở app vào Home, bấm Check-in, đóng Unlocked" bị dịch thành chỉ lái vào Home | `tc_json_dang_chay` (lấy JSON đang chạy, key chưa khai trên server thì chỉ gồm field TC sửa); `act_checkin` + `checkin_may` + `assert_checkin` + `data/checkin_cong_thuc.yaml` (đóng Add Widget, Check-in, Unlocked, sheet unlock, gen free + History, kill/mở lại, đổi ngày máy qua Date & time và luôn trả giờ cuối case) | 14 case đo tay → tự lái + tự chấm; R01-01/02 BLOCKED → PASS |
| 12/11/2026 | AIP892 tab rating: mọi bước (gen ảnh, chọn sao, bấm Rate/X, thoát app, back, shortcut) ra NEEDS_HUMAN, Claude đo tay cả lượt ~2,5 tiếng | Tự lái + tự chấm tab rating: `act_rating` / `assert_rating` / `rating_may` (đo nút X bằng khung chụp liên tục), công thức gen theo app `data/rating_gen.yaml`, hết lượt gen thì mua sub test bằng `sub_thao_tac.mua` | 9 case đo tay → R03/R05/R06/R07/R08 tự PASS, 50–265s/case |
| 11/11/2026 | AIP918 Linguza ghi SDK 3.7.2 mà lượt chạy tab TC 3.6.2 (tool tự lấy tab gần nhất), không chấm checklist | Luật 3.7.2 đưa vào code: `tc_catalog.CA_HAI_SDK` chọn đúng tab 3.6.1, preflight in `Nhanh: CA HAI` kể cả khi tin build ghi next-gen | Chấm nhầm tab → tab 3.6.1 + checklist Next-Gen |
| 09/11/2026 | AIP944 1.3.0 Next-Gen dừng ở dòng 53/54 vì ID ads lệch sheet | Lệch ID không dừng lượt, dòng ads của vị trí lệch chấm theo unit thật trong log (`d1b1674`) | Dừng giữa lượt → chạy hết checklist, câu báo liệt kê vị trí lệch |
| 09/11/2026 | File workflow có 6 chỗ mâu thuẫn và 6 đường dẫn `data/*.yaml` không tồn tại, agent làm sai mà không ai biết | Tách luồng chính / tài liệu đọc khi cần, thêm `tests/test_workflow_rc_check.py` kiểm đường dẫn, lệnh, độ dài (`ad2c09b`) | 12 lỗi → 0, test chặn lỗi mới |
| 09/11/2026 | Build dùng unit test Google bị chặn ở preflight, phải xin dev bản khác | Unit test → `CHU Y`, chạy tiếp; dòng ads của vị trí dùng ID test không PASS chỉ nhờ request (`054a3cf`) | Dừng → chạy hết, cảnh báo đầu câu báo |
| 05/11/2026 | SDK 3.5.4 chấm theo tab "Bản sao của…" (bản cũ, kỳ vọng ngược luật) | Chấm thẳng tab gốc "TC SDK 3.5.4" (`4032197`) | Kỳ vọng sai → đúng tab QA tạo |
| 05/11/2026 | Sheet TC sửa giữa lượt nhưng tool chấm theo bản tải lúc đầu | Mọi lệnh (cả `--gop`/`--tiep`) tải lại sheet, cảnh báo khi sheet đổi (`4c95904`) | Chấm theo kỳ vọng cũ → đối chiếu kỳ vọng mới |
| 03/11/2026 | AIHomeDesign 1.9.0 lượt full mất 270 phút (lâu hơn test tay 90 phút) | FAIL chạy một lần là đủ (`203cb17`), chế độ chuỗi chạy case tiếp nối trên app đang mở (`ba9032d`), tải sheet TC một lần mỗi lượt (`a6df78e`) | 270 phút → 48 phút (55 case, TB 54s/case) |
| 02/11/2026 | Lượt bản release thiếu quyền Firebase lại gợi ý xin dev bản debuggable | Hướng dẫn `firebase login` / `--reauth`, không gợi ý sửa APK (`94afcc5`) | Chờ dev → QA tự đăng nhập |
| 06/10/2026 | Report "35 PASS" có 3 PASS giả | Mọi PASS phải dẫn đúng ad unit của vị trí theo sheet, §5c (`c3ac959`) | 3 PASS giả → bị bắt trước khi publish |
| 07/10/2026 | 8/12 FAIL là sai, do app tự fetch Firebase ghi đè giá trị đã patch | Chạy lại mọi FAIL, đọc lại config sau khi chấm, §5d (`09d23ee`) | 8 FAIL sai → BLOCKED kèm lý do |
| 07/10/2026 | Luật viết riêng cho từng app (ID nút X) | Bỏ, dùng luật chung (`12e2be3`) | Quy tắc cũ đã xóa |
| 07/10/2026 | Bằng chứng trong report lấy từ lượt khác lượt ra verdict | Bằng chứng phải cùng lượt (`a8de060`) | — |
| 24/10/2026 | Piclux 2.4.0: 22 case tốn ~3× thời gian vì chạy lại 3 lần cả dòng "phải nhìn mắt" | Không chạy lại khi dòng còn mở đều suy từ câu chữ, khi 2 lần ra y hệt, hoặc khi precondition không tạo được | UI-003 dừng sau 2 lần thay vì 3 |
| 24/10/2026 | NAT-004/BAN-002 ("mạng vừa phải để ad show muộn") ra NEEDS_HUMAN 3 lần | Nhận câu này là điều kiện không tạo được; case NEEDS_HUMAN cũng hạ BLOCKED kèm lý do | NEEDS_HUMAN → BLOCKED, chạy 1 lần |
| 24/10/2026 | TC đặt `image_url`, server dùng `media_url`, không ai được báo | Cảnh báo `tc_lech` khi nạp TC và trên report (chỉ cảnh báo: app này đọc cả hai, đã đo bằng log) | 0 → cảnh báo trước khi chạy |
| 24/10/2026 | 7 case Piclux phải chấm tay vị trí progress/nhãn và màu chữ | Chấm bố cục bằng bounds + `wm density`; màu chữ trên PNG gốc, bounds đọc lại từng khung | Dump thật: 5 dòng bố cục ra PASS/FAIL; UI-003 title PASS 20.130 px; subtitle nền trùng màu → NEEDS_HUMAN |
| 24/10/2026 | Hạ PASS giả phải sửa tay JSON rồi `--gop` | Lệnh `--cham-tay` ghi từng dòng kèm lý do, tính lại verdict, dựng lại report | Không còn sửa tay file lượt |
| 24/10/2026 | Piclux 2.4.0: REG-002 "preload 201" và SPLA-003 "preload 106" ra PASS bằng native test …110 / …379 không thuộc vị trí nào | Dòng thứ tự preload chỉ xét unit map được về vị trí trong câu, như dòng "show" | 2 PASS giả → FAIL (ID vị trí đã biết) hoặc không chấm (chưa biết) |
| 24/10/2026 | Piclux 2.4.0: build dùng unit test Google cho native/banner, chạy 50 phút mới biết | Preflight mở app một lần, request bằng `ca-app-pub-3940256099942544/` → LỖI, dừng | Phát hiện sau ~20s thay vì sau 50 phút |
| 24/10/2026 | BACK trên inter thật …588 → 2 `ad_click`; tool chưa từng đọc event này (cùng ngày tool tự bấm BACK trên AdActivity 23 lần, không biết có click không) | Đếm `ad_click` mỗi case; có thì BLOCKED, không chạy lại, dừng cả lượt; cấm Claude gửi phím/tap lên ad thật khi chấm tay | 0 → đo được mọi click trong lượt |
| 10/10/2026 | Sorapix 1.6.0: 11 FAIL lặp lại, nghi do tool bắt thiếu frame (OB3X) và chưa đủ tiền đề | Xem dòng 23/10 | — |
| 23/10/2026 | Sorapix 1.6.0 OB3X-001/002/004/005: "nút X không hiện" trong khi OB3 đứng 8,6s mà tool chỉ có 1–2 khung. `dumpsys activity top` treo cả cửa sổ, uiautomator chỉ được gọi lại sau mỗi khung nhanh nên dừng theo. OB3X-013: khung uiautomator ghi 0,12s sau lúc rời OB3 bị tính là màn kế | Hai vòng nhìn chạy độc lập, dumpsys quá 2s thì bỏ khung đó. Có quãng >3s không nhìn được màn thì không kết luận "không hiện", trả NEEDS_HUMAN. Khung uiautomator trong 0,5s sau lúc rời OB3 không tính là màn kế | Chấm lại offline dữ liệu 10/10: 6 FAIL OB3X → 5 cần chạy lại, 1 PASS. Chưa chạy lại trên máy |

## Luật user / QA chốt

Quyết định nghiệp vụ (không phải do đầu ra sai). Mỗi ngày "chốt" ghi trong file luật phải có dòng ở đây —
`tests/test_workflow_rc_check.py` kiểm.

| Ngày | Luật | File luật | Commit |
|---|---|---|---|
| 09/12/2026 | No fill mà vế cần chấm phải có ad đang hiện → BLOCKED ngay, không chạy lại / không thử lại tay. Case cần máy khác: gom cuối lượt, nhắn qa-auto đúng 1 lần, chờ tối đa 20 phút; QA không đổi máy → BLOCKED như cũ | `.claude/commands/rc-check.md` 5d2, `docs/rc-check/ky-thuat-do-tay.md`, `src/rcr/chay_lai.py` | — |
| 09/12/2026 | Chạy lại case ít hơn: tab SDK FO tối đa 2 lần/vòng (trước 3); BLOCKED vì kho không fill 2 lần liền thì dừng; vòng `--gop` cùng code không chạy lại case đã đủ 2 lần (áp cả tab SDK). Phần còn mở đo tay cuối lượt (AIP886 2.9.0: 9 case chạy lại ~90 phút, vòng --gop 21 case ~45 phút) | `src/rcr/run_batch.py`, `src/rcr/chay_lai.py` | — |
| 09/12/2026 | OB3 ẩn app rồi mở lại thì native full 303 **reload là đúng** (RG08-04 AIP886 2.9.0 không phải bug). Tắt màn thì ad load tại chính màn đó **không request là đúng** (tắt Question old → `301_onb1_o_inter*` 0 request, O02-01 PASS); bỏ vế "thiếu request ở điểm preload luồng đủ là FAIL" | `docs/rc-check/luat-qa-da-chot.md`, `src/rcr/assert_giu_nguyen.py`, `assert_qa_man_tat_hung_202.py` | — |
| 09/12/2026 | Build cần test gì lấy theo **plan tuần** (dòng của đúng version build: SDK / next-gen / tính năng), không theo chữ trong tin build; plan chưa có dòng version đó thì tạm theo tin build và tin hỏi Check ghi rõ. Verify bug khi có build mới **không tự tải build**: bot đăng danh sách bug kèm nút Chạy verify / Bỏ qua, QA bấm mới xếp hàng như nút Check | `src/rcr/plan_tuan.py` (`ap_plan`), `bot_nhan_build.py`, `bot_cong_viec.py`, `bot_job_verify.py`, `bot_nut_bam.py` | — |
| 09/12/2026 | Dev báo build **khớp dòng plan tuần** (đúng mã app + version) → bot đổi ô **Trạng thái** của dòng đó từ "Chưa có build" sang "sẵn build" (chỉ khi đang là "Chưa có build"), thêm 1 dòng vào tin gốc của build. Tắt bằng `RC_PLAN_SAN_BUILD=0` | `src/rcr/plan_tuan_san_build.py`, `bot_nhan_build.py` (`danh_dau_san_build`) | QA tự đổi tay → bot đổi |
| 09/12/2026 | AIP886 dev build liên tục cùng version → mỗi lần bot mở 1 tin hỏi Check mới + tin "bản fix không có bug" → spam. Giờ **mỗi version báo 1 lần**: tin Check chưa bấm thì sửa tin gốc (link + SDK mới, dòng "🔁 Dev đẩy lại lần N"), không ping; chỉ ping khi lượt đang chờ/chạy hoặc đã chạy xong; bản fix không có bug thì im | `bot_dev_day_lai.py`, `bot_nut_bam.py` (`da_bam`), `bot_nhan_build.xep_verify` (`day_lai`) | N tin/N lần build → 1 tin + dòng đếm |
| 08/12/2026 | Đóng ad resume thì native của màn giữ nguyên, **không reload** (theo spec 3.6.2 / 3.7.2); TC cũ ghi "reload native" là hiểu sai | `docs/rc-check/luat-qa-da-chot.md`, `src/rcr/assert_resume.py` | 3b62e51 |
| 02/12/2026 | Thêm lệnh Discord `/publish-report link_tin:<link tin gốc>`: bot tải file HTML đính kèm tin, xếp hàng chờ, gõ `/clear` + `/publish-report hang-cho` vào phiên Claude Code ngồi chờ trong tmux `rcr-publish` (không `/loop`, rảnh không tốn token), có link thì thay vào tin gốc. Mục chờ quá 1 ngày bị bỏ | `src/rcr/bot_lenh_publish.py`, `bot_cho_publish.py`, `discord_bot.py`, `.claude/commands/publish-report.md`, `deploy/cai-phien-publish-ubuntu.sh` | — |
| 01/12/2026 | Report lượt chấm chỉ là file HTML, bot đính file vào tin gốc kết quả (lượt check và verify, cả máy phụ); workflow và bot không tự publish artifact nữa, bỏ hàng chờ + phiên `/loop 5m /publish-report` (tốn token). Cần link artifact thì user tự gọi `/publish-report <file|package>`. Thay luật 10–11/11 "không gửi HTML, chỉ gửi link artifact" | `rc-check.md` mục 6–7b, `.claude/commands/publish-report.md`, `src/rcr/bot_job_check.py`, `bot_job_verify.py`, `bot_cong_viec.py`, `discord_bot.py`, `bot_chay_claude.py` | — |
| 30/11/2026 | Build không ghi SDK (chỉ verify bug): tin báo gửi vào bài Forum của build (tạo bài mới nếu chưa có, không nhãn Chờ duyệt) thay vì qa-auto; lượt verify sau đó gửi cùng bài (AIP929 1.0.1 (3) nhận xong không thấy trong Forum) | `src/rcr/bot_nhan_build.py` hoi_build_moi | — |
| 30/11/2026 | Lượt tạo bằng /check (không link tin build): tìm tin build cùng mã app + version trong kênh project `<mã>-…` để biết dev gửi build → chỉ tag dev đó, gán assignee Jira theo dev đó; không thấy mới tag cả 2 dev (AIP919 2.1.0 (18) 23/11 tag cả 2 dù DungNT2-Assistant đã gửi tin build 18/11) | `src/rcr/bot_kenh_project.py` _ten_gui_trong_kenh_project | — |
| 30/11/2026 | Nút bấm trên tin bot (Check, Verify, Log Jira, Huỷ, Dừng…) chỉ chủ bot (`DISCORD_DUYET_USER_IDS`) bấm được; người khác bấm → bot không làm gì, nhắn riêng chủ bot ai bấm nút nào ở tin nào. Lệnh slash ai cũng dùng được | `src/rcr/bot_nut_bam.py` bao_chu_bam_nut | — |
| 30/11/2026 | Hỏi đáp: chỉ chủ bot (`DISCORD_DUYET_USER_IDS`) hỏi là trả lời ngay; người khác hỏi → bot nhắn riêng chủ bot kèm nút Duyệt trả lời / Bỏ qua, câu hỏi gắn ⏳, chưa duyệt không gọi Claude. Lệnh slash / nút vẫn ai cũng dùng được | `src/rcr/bot_hoi_dap.py` xin_duyet / xu_ly_nut, `discord_bot.py` on_interaction | — |
| 30/11/2026 | Giảm chi phí lượt bot: phiên `claude -p` không nạp hook / CLAUDE.md / rule / skill cấp user (context mở đầu 61K → 36K token), lượt /rc-check và hỏi đáp bỏ MCP; chấm tay giao từng case cho subagent (Agent, tuần tự) để phiên chính không phình (lượt đắt nhất 88 triệu token cache-read, $25,9) | `src/rcr/bot_chay_claude.py` GON / KHONG_MCP / NHAC_GIAO_SUBAGENT, `bot_hoi_dap.py`, `bot_log_jira.py`, `plan_tuan_ghi.py` | — |
| 30/11/2026 | Kho không fill mà có request đúng unit → vế hiển thị / vị trí / show khi back về cũng PASS, không BLOCKED theo 5d2 (AIP933-94 IAA-08-01 bị BLOCKED dù reload đúng 29/29 chu kỳ) | `rc-check.md` §5, §5d2, `src/rcr/bot_chay_claude.py` NHAC_LOAD_KHONG_SHOW | — |
| 30/11/2026 | Luật no fill ở dòng trên mới nằm trong prompt, code chấm vẫn ra BLOCKED nên Claude phải chấm lại → đưa vào code: dòng "Có fill thì … hiển thị" request đúng unit mà không fill → PASS (IAA lẫn bộ TC theo ID). `rcr-iaa cham` tự chấm thêm 4 loại dòng mô tả của case `-01` từ log: thứ tự high → thường, dừng khi remote disable (log `tat`), reload mỗi N s (≥ 3 chu kỳ khớp, không kết luận FAIL), khoảng cách inter N s (chỉ kết luận FAIL). Đối chiếu log thật 7 app: 283 dòng Claude từng chấm tay thì tool giờ chấm được, khớp 280; 3 dòng lệch do log `high` thiếu đoạn (Claude dùng log `-doan`) | `src/rcr/iaa_cham_log.py` cham_mot_tang, `assert_ad_theo_id.py` cham_theo_case, `iaa_cham_dong_mo_ta.py`, `cli_iaa.py` cham | — |
| 26/11/2026 | QA báo test pass: bot ghi plan tuần, «Trạng thái» = Released và «Release thực tế» = ngày báo pass (code tìm ô, `claude -p` với kết nối Google Sheets chỉ ghi đúng 2 ô) | `src/rcr/plan_tuan_ghi.py`, `src/rcr/bot_testvsl.py` `_ghi_plan` | — |
| 26/11/2026 | SDK 3.7.2 chỉ chạy bộ TC tab 3.7.2, không chấm checklist Next-Gen nữa, kể cả khi tin build ghi next-gen (11/11–25/11 chạy cả hai) | `src/rcr/tc_catalog.py` `tab_ghim`, `src/rcr/preflight.py` `muc_sdk`, `rc-check.md` mục 0b, `sdk-check/WORKFLOW.md` | — |
| 26/11/2026 | QA báo test pass: condition `testvsl` do tài khoản bot tạo thì bot tự xoá, chỉ báo "đã xoá" ở `#condition_fb`; nút Xoá chỉ còn khi không tự xoá được (đang có lượt chạy app, Firebase lỗi) | `src/rcr/bot_testvsl.py` `nhan_tin_pass` | — |
| 20/11/2026 | Verify bug dòng checklist Next-Gen chỉ chạy `rcr-sdk-check --muc <mục chứa dòng>`, không /rc-check cả checklist, không preflight / ID ads (AIP885 verify MED-01 chạy cả mục 1–4) | `src/rcr/bot_chay_claude.py` PROMPT_VERIFY_CHECKLIST, `muc_checklist` | — |
| 20/11/2026 | QA gõ `/check` thì chỉ chạy đúng thứ được gõ: không kéo tính năng từ tin build, không thêm tính năng theo plan tuần (AIP944 1.5.0 bị kéo thêm IAA/widget/rating/checkin/gen ngầm) | `src/rcr/bot_lenh_slash.py` `_check`, `src/rcr/bot_job_check.py` (`chi_lenh`) | — |
| 19/11/2026 | Bỏ bước policy khỏi workflow rc-check / bot, kể cả lượt có bộ IAA (thay luật 16/11): policy là lệnh `/policy-check` riêng, user tự gọi | `.claude/commands/rc-check.md` §7a, `src/rcr/bot_chay_claude.py` | — |
| 17/11/2026 | Preload: ad đã load ở màn trước mà chưa dùng thì màn sau dùng lại là đúng; phiên bot không được ghi "PO/QA xác nhận" khi chưa có xác nhận thật (AIP921 IAA-04-01) | `src/rcr/bot_chay_claude.py` NHAC_LOAD_KHONG_SHOW | — |
| 17/11/2026 | Reward 'thoát giữa chừng không thưởng': force-stop app lúc ad đang chạy rồi mở lại để kiểm, không BLOCKED; luồng Uninstall: màn Thank You chỉ hiện ~3s sau khi đóng inter Gỡ cài đặt — theo dõi từng giây | `src/rcr/bot_chay_claude.py` NHAC_LOAD_KHONG_SHOW | — |
| 17/11/2026 | Check kĩ mọi ý của cột Ad description (màn preload, màn hiển thị, chu kỳ / sự kiện reload…): dòng gộp nhiều màn / sự kiện / key tách mỗi ý một dòng `↳`, câu nhiều vế có dòng "Đủ từng vế" | `src/rcr/tc_iaa_tach_y.py`, `docs/rc-check/iaa-chay-theo-nhom.md` | — |
| 17/11/2026 | Cột Ad description có key RC ngoài `show_*` (vd `free_scan_nutrition_limit_per_day = 3`) → check hết: sinh case `IAA-ii-05` đổi giá trị từng key, chấm app có ăn key không | `src/rcr/tc_iaa_key_mo_ta.py`, `src/rcr/tc_iaa_tu_sheet_kt.py`, `.claude/commands/rc-check.md` | — |
| 17/11/2026 | Verify bug nhận cả Resolved lẫn Reviewing, PASS → Done (Resolved đi qua Reviewing); verify không giới hạn thời gian | `src/rcr/bot_jira_rest.py`, `src/rcr/bot_chay_claude.py` | 9327d16 |
| 17/11/2026 | Dòng hiển thị ads: đã request + load ok đúng unit mà không show → PASS, không báo bug (chỉ cần có request + load là đúng) | `src/rcr/iaa_cham_log.py` cham_mot_tang, `src/rcr/bot_chay_claude.py` NHAC_LOAD_KHONG_SHOW | — |
| 16/11/2026 | Rating: 'Rate on Google Play' mở store có sẵn của máy (vd vivo App Store khi máy chưa cài Google Play) là đúng, không phải bug; BACK trong store bên thứ ba là ngoài phạm vi | `src/rcr/bot_chay_claude.py` NHAC_RATING_KHONG_GEN | — |
| 16/11/2026 | App không gen ảnh/video (không có màn Result gen): case rating cần màn Result gen ảnh/video bỏ qua — không test, không lấy màn khác thay, chấm tay `KHONG_AP_DUNG` và report bỏ hẳn case/dòng đó | `src/rcr/bot_chay_claude.py` NHAC_RATING_KHONG_GEN, `report_data.bo_khong_ap_dung` | — |
| 16/11/2026 | App mới tool chưa có công thức lái: phiên bot đo tay xong phải khai công thức vào `src/rcr/data/` (iaa_duong_lai / rating_gen / checkin / gen_ngam / fo_flow), chạy lại đúng case để chứng minh, ghi file đã sửa vào tóm tắt | `src/rcr/bot_chay_claude.py` NHAC_LUU_CONG_THUC | — |
| 16/11/2026 | Policy kèm lượt IAA chỉ check **ads** (`/policy-check --chi-ads`: không mua sub, bỏ rule tab Sub_VN) | `rc-check.md` 7a, `src/rcr/bot_chay_claude.py` NHAC_POLICY, repo audit `policy_check_runner.py` | — |
| 16/11/2026 | Lượt có bộ IAA (chỉ tính năng hay SDK kèm tính năng) bắt buộc chạy thêm `/policy-check` làm bước cuối, rule FAIL vào menu bug dạng `policy#<mã rule>`; lượt không có IAA vẫn theo luật 11/11 (policy tách riêng) | `rc-check.md` 7a, `src/rcr/bot_chay_claude.py` NHAC_POLICY | — |
| 16/11/2026 | Mọi lượt chạy app phải check ID ads (audit-fanout) trước, kể cả lượt chỉ chạy tính năng (`/check tinh_nang`); bỏ luật 11/11 "tab tính năng không check ID ads" | `rc-check.md` 3c + 4, `src/rcr/bot_chay_claude.py` PROMPT_TINH_NANG, `src/rcr/bot_job_check.py` | — |
| 16/11/2026 | `/check` ô `tinh_nang` có thêm lựa chọn `tất cả` = chạy cả 5 bộ tính năng (rating, widget, daily checkin, IAA, gen ngầm) trong một lượt; bỏ luật 13/11 "không có lựa chọn gộp" | `src/rcr/bot_lenh_slash.py` | — |
| 16/11/2026 | Gen ngầm: dòng T2I / vùng mô tả / copy prompt của app không có T2I bỏ khỏi report; nhóm R01 được ép `generating_wait_image_seconds=45` để ảnh xong trước popup, report ghi rõ | `src/rcr/data/gen_ngam_cong_thuc.yaml`, `docs/rc-check/gen-ngam-tu-lai.md` | rcr-gen-ngam |
| 14/11/2026 | Tin build ghi cả SDK lẫn tính năng → check hết tính năng đã đóng gói trong cùng lượt, gộp một report | `.claude/commands/rc-check.md` | b47820d |
| 12/11/2026 | Tab TC widget: chạy theo lượt chuẩn AIP893 2.6.0 (16) — tool tự xác nhận dialog launcher, xem widget trên home screen (`dumpsys appwidget`), tap widget phải mở Splash; case cần Android < 8.0 (R03) ra BLOCKED ngay vì không có máy, không chạy lặp | `src/rcr/act_widget.py`, `assert_widget.py`, `precond_android.py` | — |
| 12/11/2026 | Chạy hết bộ case trước rồi mới chạy lại case chưa PASS, tối đa 2 vòng `--gop`; sửa tool giữa lượt không dừng lượt đang chạy | `src/rcr/bot_chay_claude.py` PROMPT | — |
| 12/11/2026 | Tab tính năng (rating, widget, daily checkin, IAA, gen ngầm) tự lái vào Home trước mỗi case; vắng event khi tool chưa lái tới chỗ bắn → đo tay, không FAIL | `rc-check.md` 4, `src/rcr/run_batch.py`, `src/rcr/assert_check.py` | — |
| 12/11/2026 | Check gì cũng tải lại sheet liên quan trước (TC, Check thông số KT, plan, TC sub, Tổng hợp SDK); tải hỏng thì dừng, bỏ đường lùi về bản `out/` cũ của sheet ID ads và sheet TC sub | `rc-check.md` 4, `src/rcr/ad_units_sheet.py`, `src/rcr/sub_tc.py` | — |
| 12/11/2026 | Bộ IAA đọc mục "3. ID ads inapp" của tab app ở sheet Check thông số KT (QA dán kịch bản vào đó); bộ gen ngầm đọc sheet TC gen ngầm riêng; cả hai chạy qua `/check` ô `tinh_nang` | `rc-check.md` 4, `src/rcr/tc_tinh_nang_rieng.py` | — |
| 11/11/2026 | Lệnh nền bị Claude Code cắt (~2 giờ) thì chạy tiếp bằng `rcr-check --tiep`, không chạy lại từ đầu, không báo xong khi còn case | `src/rcr/bot_chay_claude.py` PROMPT | — |
| 11/11/2026 | SDK 3.7.2: chấm cả bộ TC tab 3.6.1 lẫn checklist Next-Gen | `rc-check.md` 0b | — |
| 11/11/2026 | Bot không gửi file HTML report nữa: lượt chưa có artifact ghi "đang publish", phiên Claude Code `/publish-report` trên máy bot publish rồi bot thay link vào tin | `bot_cho_publish.py`, `.claude/commands/publish-report.md` | — |
| 11/11/2026 | Policy Ads + Sub tách khỏi lượt nghiệm thu: không tự chạy `/policy-check` ở cả hai nhánh, QA gọi riêng khi cần; gộp lại sau | `rc-check.md` 7a | — |
| 09/11/2026 | Build lệch plan tuần: QA bấm "Chạy bỏ qua plan" thì chạy hết như thường | `rc-check.md` 3b | `fc90976` |
| 09/11/2026 | Build dùng unit test Google: không dừng, không xin dev bản khác | `rc-check.md` 3b | `054a3cf` |
| 09/11/2026 | Next-Gen: ID lệch sheet không dừng lượt (chốt lại sau AIP944) | `sdk-check/WORKFLOW.md` | `d1b1674` |
| 09/11/2026 | Next-Gen: đo tay phải ra cùng kết quả giữa các lượt cùng build | `sdk-check/WORKFLOW.md` | `8d513b3` |
| 06/11/2026 | Kiến thức nền SDK lấy từ tab "Tổng hợp SDK", tra trước khi báo bug | `docs/rc-check/luat-qa-da-chot.md` | `e38905a` |
| 04/11/2026 | Sub: chu kỳ gia hạn test đọc từ popup (W/M 5 phút, Y 30 phút); billing chỉ cập nhật khi kill app | `.claude/commands/sub-check.md` | `374a9d7` |
| 03/11/2026 | Precondition không tạo được thì BLOCKED, cấm đo thay ("đừng có làm giả") | `rc-check.md` 5d2 | — |
| 30/10/2026 | Build khác plan tuần → dừng, không check ID ads, không chạy case | `rc-check.md` 3b | `8d36744` |
| 30/10/2026 | Nhánh Next-Gen cũng check ID ads trước khi chạy | `sdk-check/WORKFLOW.md` | `8d36744` |
| 29/10/2026 | Mọi máy QA là máy test AdMob: `ad_click` không dừng lượt | `rc-check.md` 0c | `f89d5aa` |
| 28/10/2026 | ID ads lệch sheet: không dừng rc-check, chạy tiếp | `rc-check.md` 3c | `391477a` |
| 28/10/2026 | Auto test có bug: QA review trên Discord trước rồi mới log Jira | `rc-check.md` 7b | `17efd13` |
| 24/10/2026 | FAIL chạy một lần là đủ, không lặp lượt xác nhận (áp vào code 03/11) | `rc-check.md` 5d | `203cb17` |
| 24/10/2026 | Next-Gen: kết quả phải giống nhau mỗi lần chạy, chấm bằng code; không lặp lượt chỉ để xác nhận | `sdk-check/WORKFLOW.md` | `bb5c51a` |
| 07/10/2026 | Tool dùng cho nhiều app: không viết luật riêng cho một app, nút nhận theo vai trò | `docs/rc-check/kha-nang-lai-va-cham.md` | `12e2be3` |
| 06/10/2026 | User chỉ cần gửi package, còn lại tool tự lấy (bản SDK, bộ TC, ID ads) | `rc-check.md` 4 | `67f0b39` |

## Commit đụng tới KB

| Ngày | Commit | Loại | Thay đổi | File KB |
|---|---|---|---|---|
| 10/10/2026 | `3ea8391` | Sửa sau lỗi | fix: wait for a filled config file after reset and settle sooner after an onboarding swipe | `.claude/commands/rc-check.md` |
| 07/10/2026 | `a8de060` | Thêm quy tắc | feat: require report evidence to come from the run the verdict is based on | `.claude/commands/rc-check.md` |
| 07/10/2026 | `c1b0ca4` | Thêm quy tắc | feat: grade per-screen ad shows from events and pass LFO quickly on demand | `.claude/commands/rc-check.md` |
| 07/10/2026 | `12e2be3` | Thêm quy tắc | feat: require /rc-check to re-verify every FAIL and avoid app-specific rules | `.claude/commands/rc-check.md` |
| 07/10/2026 | `09d23ee` | Thêm quy tắc | feat: confirm FAILs and detect config overwrites before reporting | `src/rcr/data/ui_names.yaml` |
| 06/10/2026 | `67f0b39` | Thêm quy tắc | feat: read per-position ad unit IDs from the QA spec sheet on every run | `.claude/commands/rc-check.md` |
| 06/10/2026 | `c3ac959` | Thêm quy tắc | feat: make /rc-check audit every PASS for the right ad unit before reporting | `.claude/commands/rc-check.md` |
| 06/10/2026 | `0beb3be` | Thêm quy tắc | feat: grade OB3 timers, the X button and ad lines from real measurements | `src/rcr/data/ui_names.yaml` |
| 06/10/2026 | `4e84384` | Thêm quy tắc | feat: tell the command how to hold a short-lived screen with a broken Private DNS | `.claude/commands/rc-check.md` |
| 05/10/2026 | `ff142d3` | Thêm quy tắc | feat: load the testcase workbook straight from its Google Sheet link | `.claude/commands/rc-check.md` |
| 03/10/2026 | `baa8e3a` | Thêm quy tắc | feat: grade NEEDS_HUMAN and NOT_VERIFIABLE lines on the device instead of handing them back | `.claude/commands/rc-check.md` |
| 02/10/2026 | `f35b195` | Thêm quy tắc | feat: drive compound test steps instead of misreading them | `.claude/commands/rc-check.md` |
| 29/09/2026 | `07d9c72` | Thêm quy tắc | feat: bring the slash command back in line with the tool | `.claude/commands/rc-check.md` |
| 28/09/2026 | `37aed96` | Thêm quy tắc | feat: say in the command who reconciles the console figures | `.claude/commands/rc-check.md` |
| 28/09/2026 | `14b8836` | Thêm quy tắc | feat: read ad unit ids from the team checklist so ad lines can be graded | `src/rcr/data/ad_units.yaml` |
| 28/09/2026 | `31e2e71` | Thêm quy tắc | feat: drive a swipe step, and let an observation clause follow a goto step | `.claude/commands/rc-check.md` |
| 28/09/2026 | `9c22abf` | Thêm quy tắc | feat: say which remote is read-only and which one takes the pushes | `.claude/commands/rc-check.md` |
| 28/09/2026 | `e16432d` | Thêm quy tắc | feat: keep the /rc-check command in the repo, matching what the tool now does | `.claude/commands/rc-check.md` |
| 27/09/2026 | `ac9d0bb` | Thêm quy tắc | feat: let the first-open walker drive a step that says go to a screen | `docs/plan/phase-04-device-reset-and-action-resolver.md` |
| 27/09/2026 | `ce31eab` | Thêm quy tắc | feat: hand the report path to the publisher and remember its link | `docs/plan/phase-06-report-web-ui-and-e2e.md` |
| 27/09/2026 | `32aea30` | Thêm quy tắc | feat: an ad that is requested but never filled counts as a pass | `docs/plan/phase-05-assert-dump-and-verdict.md`, `docs/plan/plan.md` |
| 25/09/2026 | `f557529` | Thêm quy tắc | feat: reach the exact onboarding page, and read UI names from the test case | `src/rcr/data/ui_names.yaml` |
| 25/09/2026 | `a5a2296` | Thêm quy tắc | feat: walk the first-open flow to the screen a case is about | `src/rcr/data/fo_flow.yaml` |
| 25/09/2026 | `c4d5b10` | Khác | docs: record what was measured on the device and what it changed | `docs/plan/phase-04-device-reset-and-action-resolver.md`, `docs/plan/phase-05-assert-dump-and-verdict.md`, `docs/plan/phase-06-report-web-ui-and-e2e.md`, `docs/plan/plan.md` |
| 25/09/2026 | `3162cfd` | Thêm quy tắc | feat: put the app back to the state a case asks for | `src/rcr/data/reset_rules.yaml` |
| 24/09/2026 | `613bf20` | Thêm quy tắc | feat: sync SDK tutorial specs from Confluence and lint cases with spec rules | `docs/plan/plan.md`, `src/rcr/data/sdk_rules.yaml` |
| 23/09/2026 | `9d8c048` | Thêm quy tắc | feat(plan): record shared per-SDK test sheets and 2026-09-23 device findings | `docs/plan/phase-03-testcase-loader-and-rc-key-extract.md`, `docs/plan/phase-04-device-reset-and-action-resolver.md`, `docs/plan/phase-05-assert-dump-and-verdict.md`, `docs/plan/plan.md` |
| 23/09/2026 | `ab593d3` | Thêm quy tắc | feat: merge precondition keys, expand choice values, force ad fill/fail | `src/rcr/data/ad_id_keys.yaml` |
| 09/09/2026 | `3861f00` | Thêm quy tắc | feat: read test cases from an xlsx file and pull out the keys to set | `docs/plan/phase-03-testcase-loader-and-rc-key-extract.md`, `docs/plan/plan.md` |
| 08/09/2026 | `4478828` | Khác | docs: make the in-repo plan the single source of truth | `docs/plan/plan.md` |
| 08/09/2026 | `fb81847` | Khác | docs: version the implementation plan with the code | `docs/plan/phase-01-skeleton-adb-and-rc-baseline-reader.md`, `docs/plan/phase-02-rc-patch-and-verify-survival.md`, `docs/plan/phase-03-testcase-loader-and-rc-key-extract.md`, `docs/plan/phase-04-device-reset-and-action-resolver.md` +4 |

Sinh lại bảng: `git log --name-only -- .claude src/rcr/data docs`
