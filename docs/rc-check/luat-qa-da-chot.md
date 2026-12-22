# rc-check — cách hiểu TC QA đã chốt (BẮT BUỘC đọc trước khi chấm / báo bug)

Chấm theo đây, không theo câu chữ TC cũ. TC của bản đang chấm ghi khác **kiến thức nền** thì TC thắng; nhưng các luật QA
chốt dưới đây thắng câu chữ TC.

## Kiến thức nền SDK (QA chốt 06/11/2026)

`sdk-check/references/logic-preload-load-ads-fo-co-ban.md`, gộp từ các tab **"Tổng hợp SDK x"** của sheet TC (6.4.0 nền →
3.2.0 → 3.3.0 → 3.4.0 → 3.5.0; app SDK X dùng mọi mục ≤ X). Gồm: ad load TẠI màn nào, **bảng ad resume theo màn** (Y ở
LFO1/LFO2/OB1/OB2/OB4/Question/OB old khi Home/Recent/khoá màn/notification; N ở Splash/inter/OB3/OB5/consent; kill app/kéo
thanh thông báo/mất mạng → N), OB5, tắt high1/high2 ⇒ 0 request, SWIPE OB2, OB3 auto swipe + nút X, progress splash,
list_language, reload 202 khi chọn ngôn ngữ. Dòng nào kiến thức nền nói là đúng thì KHÔNG đưa vào bug.

User thêm/sửa tab "Tổng hợp SDK x" bất cứ lúc nào: mỗi lượt tool so với bản thô `sdk-check/references/tong-hop-sdk/` và in
`CANH BAO: tab Tong hop SDK moi/doi` → đọc tab đó (`rcr-tong-hop --tc <link>`), cập nhật file kiến thức, rồi
`rcr-tong-hop --tc <link> --ghi` chốt bản thô, commit.

## TC SDK 3.6.1 (template 4)

- Ad resume ở màn tutorial (LFO1, OB1, Question…): AOA hiện khi mở lại là **đúng**, kể cả TC cũ ghi "không show ad resume".
- **Home không có resume.** Kỳ vọng resume ở Home mà không có thì không FAIL.
- Native request hỏng 3 lần (no fill) thì app **thôi request**, đúng thiết kế (log NativeAdHelper "Resume repeat 3 times").
- **Đóng ad resume thì native của màn giữ nguyên, KHÔNG reload** (QA chốt 08/12/2026 theo spec SDK 3.6.2 / 3.7.2:
  "native của màn hiện tại không reload trong lúc / ngay sau resume ad"). Spec 3.0.1 / 3.0.2 chỉ nói load/reload
  chính ad resume (`load_ads_resume`); bảng "Load/Reload resume" là màn nào có ad resume, không phải reload native.
  TC cũ ghi "đóng ad resume → reload native Y" là hiểu sai, đã sửa thành "native Y giữ nguyên, không reload".
  Native chỉ load lại do thao tác khác: chọn item ở Question / OB Old, chọn ngôn ngữ ở LFO (202).
- **OB3 ẩn app rồi mở lại thì native full 303 RELOAD là đúng** (QA chốt 09/12/2026, AIP886 2.9.0 RG08-04). OB3 không
  có ad resume; câu TC "303 giữ nguyên, không reload" không áp dụng, chỉ chấm vế "Vẫn ở OB3". Tool:
  `assert_giu_nguyen.RELOAD_DUNG`.
- **Tên ad không chỉ ra màn:** `301_onb1_o_native` là ad của màn Question. Trước khi chấm FAIL "vẫn load X" phải biết màn
  nào dùng unit đó.
- Splash GIF `video_loop=false` mà vẫn lặp là đúng.
- Cursor hint LFO2 hiện sau `lfo2_cursor_delay` giây **tính từ lúc bấm chọn ở LFO1**; đổi ngôn ngữ ở LFO2 không đếm lại.

## TC SDK 3.5.4 (05/11/2026, AIP872) — áp cho cả các bản FO khác

- App SDK 3.5.4 chấm thẳng theo **tab gốc "TC SDK 3.5.4"**. KHÔNG dùng tab "Bản sao của TC SDK 3.5.4" (bản cũ, ngược luật).
- **Logic hứng ad:** 202 (LFO2) chưa show ở LFO2 thì OB1 hứng → OB1 hiện native 202 là **đúng**; OB sau hiện ad của màn
  trước (vd OB2 hiện …034 khi tắt OB1/OB3) cũng là hứng, không FAIL.
- **Ad resume** (AOA 501 / inter 503 / native full 502) hiện khi ẩn rồi mở lại là **đúng**, kể cả trong luồng tutorial.
- **Tắt một màn chỉ bỏ ad có logic preload/load TẠI màn đó.** Ad load ở Splash vẫn load là đúng (tắt OB3 mà 303 load ở
  Splash, tắt OB Old mà 301_o request ở Splash — đều PASS).
- **Bỏ hẳn dòng "focus ngôn ngữ đầu tiên"** (R02-02): không chấm, không đưa vào bug.

## TC SDK 3.5.4 (05/11/2026, AIP893) — tool: `assert_qa_man_tat_hung_202`

- **Hứng 202:** ad 202 đã load mà chưa show (vd request mới sau khi bấm đổi ngôn ngữ ở LFO2) thì màn OB **đầu tiên**
  show ad 202 đó thay ad của màn (OB1; tắt OB1 thì OB2). "Native 301 hiển thị, không show 202" mà OB1 show 202 → PASS.
- **Màn tắt giữ logic load:** tắt màn (enable_onbN_screen / enable_ob1_old_screen = false) thì ad của màn đó vẫn
  preload/load ở vị trí cũ như luồng đủ, chỉ không show. Câu TC "không có loadAd <ad màn tắt>" bỏ; có request là đúng,
  thiếu request ở điểm preload của luồng đủ là FAIL (so với lượt luồng đủ cùng máy). Màn khác giữ logic thường (305 vẫn
  preload như khi có OB4).
- **Ad load TẠI chính màn đã tắt thì không request là đúng** (QA chốt 09/12/2026, AIP886 2.9.0 O02-01): tắt Question
  old (`enable_ob1_old_screen=false`) thì `301_onb1_o_inter*` 0 request là PASS — không có màn nào để load. Thay vế
  "thiếu request ở điểm preload của luồng đủ là FAIL" ở trên: màn tắt thì có hay không request đều PASS.

## IAA (13/11/2026, AIP893)

- **`*_fail_time=N` (vd `inter_style_fail_time`) đếm số lần load FAIL, tính từ lần fail ĐẦU TIÊN** — lần preload fail
  cũng tính. Fail đủ N lần thì vị trí đó **không reload nữa**: `=3` → fail lần 1, 2, 3 rồi không còn request nào của vị
  trí là PASS; còn request sau lần fail thứ N là FAIL. Không phải N lần gọi lại sau preload. Chấm từ log bằng
  `iaa_cham_log.cham_fail_time`.

## TC SDK 3.7.2 — dòng version chép từ tab 3.6.1 (user chốt 19/11/2026, AIP938) — tool: `assert_tag.BAN_TAB`

- Case `SDK361-RG01-01` (Build) của tab 3.7.2 vẫn ghi "SDK 3.6.1 / Version Lib Ads 1.2.10" vì chép từ tab 3.6.1. Build
  SDK 3.7.2 in `Using version 3.7.2-alpha01` + `Version Lib Ads: 2.0.1-alpha01` là **PASS**: dòng version chấm theo số
  SDK của **tab đang chạy**, không theo số cũ trong TC, không đưa vào menu bug. Tool tự làm khi mã case (`SDK361`) khác
  số tab (`3.7.2`).

## TC SDK 3.7.3 — kho đệm tách khỏi chuỗi (user chốt 19/11/2026, ADA895)

- `ad_preload` = **kho đệm riêng cho từng ad unit ID** (N ad / ID, tổng ≤ 6), chạy song song với chuỗi inter splash
  high → high1 → thường (chuỗi giữ như 3.7.1). Kho chỉ dùng khi cả chuỗi không ra ad, dừng khi vào Home. Spec là chuẩn,
  không chấm "chờ Dev".
- Log `vsl_tutorial_inter_splash_chain` (kể cả "preloading again") **không** phải bằng chứng kho → build không có kho riêng
  thì dòng kiểm kho là FAIL. Dòng cần "đã chọn kho" mà no fill / không có kho thì BLOCKED. Dòng `ad_show` ghi đúng ID key
  phải thấy đúng ID đó, không nhận inter Splash.

## Test key RC tính năng (user chốt 27/11/2026, AIP924)

- Trước khi đổi / test key RC tính năng, đọc cột Description ở **tab mô tả key** (vd tab "remote-config" của checklist
  app) để lấy giá trị hợp lệ và đúng màn / tính năng. **Cấm tự đoán giá trị** (AIP924 log bug sai vì đoán
  `unlock_mode_video` / `max_replay`). Key chỉ có một giá trị (vd `unlock_mode_video` = `free`) thì chỉ check giá trị
  đó chạy đúng. Không có mô tả thì hỏi QA.

## Viết / sửa TC SDK (QA gọi skill `sdk-checklist-generator` / `gen-tc-ad`, rồi duyệt)

- **Chỉ giữ happy case** (user chốt 09/12/2026): bỏ case phải tạo điều kiện đặc biệt — throttle / proxy, chế độ máy
  bay, ép no-fill, rời màn trước khi ad về, bấm Home đúng lúc loading (đã xoá S02, SG04, AH02, AH03, AH04-02/03 khỏi tab
  3.7.2). Đổi chữ Expected thì cho câu mới qua `rcr.assert_check.check` trước để chắc tool vẫn tự chấm được ("Chuyển
  sang OB4" chấm được, "Sang OB4" ra NOT_VERIFIABLE; giữ dạng "~5s").
- **Case ảnh hưởng tới logic cũ** (user chốt 08/12/2026): round 1 bản SDK mới kiểm bản mới có làm sai logic bản trước ở
  màn / key bị đụng không — chỉ phần bị đụng, không chạy lại cả bộ cũ. Case ở nhóm `▌ AHxx … ẢNH HƯỞNG` cuối tab, mã
  `SDKxxx-AHyy-zz`. Đọc **spec gốc** Confluence (mục Ảnh hưởng / Quy tắc thay thế / bảng case), xét đủ 7 loại: preload;
  show + hứng (cả nhánh cuối luồng); điều hướng + tắt màn mới; tắt màn cũ `enable_*_screen`; đổi nguồn config
  (language_code, fallback); new/old user + kill giữa luồng; resume. **Không** đưa event `*_view` / `*_complete` /
  `complete_ob_flow` vào. Điều kiện không tạo được → BLOCKED.
- **Vùng ảnh hưởng khi verify bug** (user chốt 21/12/2026): chỉ là chỗ BẢN FIX đụng tới (case liên quan trực tiếp tới bug: cùng
  màn / key RC / ad unit), không chạy lại gần hết bộ, **không kéo nhóm AH** (`SDKxxx-AHyy-zz`) vào — nhóm AH là bộ của lượt
  check round 1, không phải vùng ảnh hưởng của một bản fix (trừ khi chính bug nằm trong case AH đó). Chặn cứng trong code:
  bot đặt env `RCR_VERIFY_CASE_BUG`, `rcr-check` bỏ case AH khỏi `--case`; `anh_huong` / `bugs` của KET_QUA cũng lọc AH.
