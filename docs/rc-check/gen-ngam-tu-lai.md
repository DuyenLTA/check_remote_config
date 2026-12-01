# rc-check — tab gen ngầm tự lái (`rcr-gen-ngam`)

Đọc khi: chạy bộ TC gen ngầm (`/check` ô `tinh_nang` = `gen ngầm`), app mới cần khai chữ trên màn, hoặc nhóm báo
`lai_hut`.

## Chạy

**Máy nào cũng chạy được** (user chốt 30/11/2026). Máy dưới Android 13 không có hộp thoại xin quyền `POST_NOTIFICATIONS`
→ tool bỏ dòng R01-01 "xin quyền" + case S01 (chấm tay BLOCKED), các case khác chạy bình thường.

**User free, ưu tiên xem ads** (user chốt 01/12/2026: nhiều app không mua được gói test → BLOCKED mãi). Mua sub chỉ là
đường dự phòng để chạy nốt lần tạo đang dở (ad thưởng không fill, bấm 3 lần không mở) — lần đó ghi `mua_sub_du_phong`,
dòng "xem 1 ads" của nó chấm tay. Mỗi nhóm đặt
`ads_per_image_generate=1`, `ads_per_video_generate=1`; bấm Tạo mà app hiện sheet xem ads thì tool xem 1 reward ad (đóng
sau đếm ngược, no-fill bấm tối đa 3 lần) rồi theo dõi màn chờ. TC trên sheet đã viết lại cho user free (lượt free 10/5,
`daily_reward_by_ads_limit=20`); R07 là kịch bản Premium, chỉ chạy khi mua được sub (`--nhom r07`).

```
<bin>/rcr-gen-ngam chay --package <pkg> --serial <S> --app-label "<app> <bản>"      # cả tab, ~25–30 phút
<bin>/rcr-gen-ngam chay ... --nhom r06 --tiep --luot <file .luot.json>                # chạy lại một nhóm
<bin>/rcr-gen-ngam cham --package <pkg> --luot <file>                                 # chấm lại từ số đo đã lưu
```

Mỗi lần `chay` / `cham` tool **tải lại sheet TC** trước (QA hay sửa giữa các lượt), case đổi chữ thì cập nhật file lượt và in ra. Không `--luot` thì tool dựng khung 37 case thẳng từ sheet TC (vài giây, meta chép từ lượt gen ngầm gần nhất của app).
`rcr-check --tc gen-ngam --no-actions` vẫn đặt config + clear data + lái FO từng case (6+ phút) — dựng khung bằng `--khung`.
Số đo lưu ở `out/gen-ngam-<pkg>-so.json`, video màn chờ ở `out/gen-ngam-video/`.

## Công thức dùng chung (16/11/2026)

`gen_ngam_cong_thuc.yaml` có `khuon_chung` (chữ màn của khuôn app gen ảnh/video); mục theo package chỉ ghi phần riêng
(toạ độ màn, thư mục lưu, giây popup, `bo_dong`) và đè lên khuôn chung. App chưa có mục riêng vẫn chạy bằng khuôn chung;
chữ nào lệch thì thêm vào regex khuôn chung (A|B). Rating (`rating_gen.yaml`) và daily checkin (`checkin_cong_thuc.yaml`)
có mục `khuon` + `nhan_dien` (chữ Home) — app chưa khai thì tool về Home, chọn khuôn khớp (`src/rcr/cong_thuc_khuon.py`),
giống IAA (`iaa_duong_lai.yaml`).

## Nhóm config (mỗi nhóm một lần đặt config + clear data + lái FO)

| Nhóm | Case | Ghi chú |
|---|---|---|
| r01 | R01 | ép `generating_wait_image_seconds=45`: ảnh server 30–34s phải xong TRƯỚC mốc popup (user chốt 16/11/2026), report ghi điều kiện ép |
| chung | S01 → R02–R05 → R08, R01-06 | mở lần đầu bấm Don't allow cho S01; Allow ở S01-02 là cấp quyền cho phần còn lại. Ảnh S01 được mở hết trước R02 (badge = 1). R01-06 đếm hết lượt ở đây (cùng Test Data R01) |
| r06 | R06 | đếm hết lượt video (max_concurrent=3 nhanh nhất) cho R06-03 |
| r07 | R07 | kịch bản Premium, KHÔNG nằm trong lượt mặc định (`--nhom r07` khi mua được sub) |
| dem_r01 | R01-06 | chỉ đếm hết lượt ảnh (khi nhóm chung hỏng ở bước cuối) |

Mỗi nhóm: user free, không mua gói (dòng R01-01 "trạng thái free" chấm theo log billing `premium=False`).

## Cách đo (đã kiểm trên AIP892 Pixel 6)

- **Mốc giây** (popup giây 12 / 5, về Home giây 15 / 8): `logcat -v epoch` START ProcessingActivity → START màn kế.
- **Popup đếm 3 → 2 → 1**: `uiautomator dump` mất ~2,1s/lần, `uiautomator events` của app Compose không mang chữ →
  quay màn hình 540x1200, tách 10 khung/s (imageio-ffmpeg), so vùng tiêu đề popup (popup hiện) và đếm điểm ảnh đổi hẳn
  ở dòng đếm (đổi số); neo giờ khung vào START MainActivity. Đo được: hiện 12,0s, đổi 12,9 / 13,9, về Home 15,0.
- **Bấm OK "ngay"**: nhìn UI không kịp → canh vào màn chờ bằng `dumpsys window` (0,02s), tới giây 12,6 bấm toạ độ nút
  OK đọc ở popup trước cùng lượt (ad thưởng xem xong TRƯỚC khi vào màn chờ, màn chờ không có ad).
- **Toast tự ẩn 8s**: mọi lần nhìn UI đều ghi có toast không; thời gian toast đứng = [lần thấy cuối − lần thấy đầu, lần
  mất − lần chưa thấy trước đó] (tính từ lúc TOAST HIỆN — app có thể hiện toast trễ hơn worker vài giây); PASS khi khoảng
  đó chạm 7–9s.
- **Toast hệ thống** ("Generating, please wait", "2 items deleted"): KHÔNG có trong `uiautomator dump`, `uiautomator
  events` cũng không mang chữ → soi `dumpsys notification` mục "Toast Queue" (có pkg app) liên tục 3s sau khi bấm.
- **Popup đếm ngược là dialog**: lúc nó giữ focus `dumpsys window` có thể không ra tên activity → vẫn coi là ở màn chờ.
  Khung chữ popup / nút OK lấy từ lần nhìn đúng giây `popup_anh_giay` / `popup_video_giay`, dự phòng `popup_hop_*` trong
  công thức app.
- **Quyền thông báo (S01)**: mở lạnh lại mà app hỏi quyền lần nữa, bộ lái FO bấm Cho phép → tool thu hồi lại
  (pm revoke + cờ user-set) để giữ trạng thái đã từ chối.
- **2 lượt chạy chồng (R05)**: tạo VIDEO trước (≥45s) rồi ảnh — ảnh trước thì xong trước khi kịp mở History.
- **Đếm lượt/ngày**: tạo tới khi app chặn; tổng lần vào màn chờ trong nhóm = limit → mỗi lần trừ đúng 1. Bị chặn vì
  đủ `max_concurrent` (không phải hết lượt) thì chờ một lượt xong rồi thử lại.

## Dòng bỏ khỏi report

`bo_dong` trong `src/rcr/data/gen_ngam_cong_thuc.yaml`: dòng T2I / vùng mô tả / copy prompt với app không có T2I
(user chốt 16/11/2026: bỏ khỏi report, không chấm).
