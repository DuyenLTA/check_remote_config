# Phân tích lượt AIP872 2.0.0 (15) — 08–09/12/2026

Package `com.aiphotogenearator.aivideogenerator.photogallery`, máy Pixel 7 `29301FDH2006K7`.
Nguồn: `out/scratch-261208/...-094826`, `out/scratch-261209/...-024219`, `out/bot-luot-20261209-024219-29301FDH2006K7.log`, `out/bot-hang-doi.json`, `journalctl --user -u rcr-bot --since 2026-12-08`, transcript Claude con (`09e3c4dd`, `b401bb79`) và phiên QA (`3a5688ec`).

## Tóm tắt

Không có lượt nào chạy liền 17 tiếng. Có 2 phiên Claude con:

- **Phiên 1**: 08/12 09:48 → 09/12 02:40, dài 16h52. Phiên này chết vì OOM-kill, chưa kịp đăng report.
- **Phiên 2**: 09/12 02:42 → 09:39. Sau OOM, bot tự lấy lại job trong hàng đợi và chạy lại **từ đầu**.

Report 125/193 (73 PASS · 22 FAIL · 28 cần xem tay + 2 BLOCKED) là report gộp từ **phiên 2**, làm thủ công lúc 09:39. "Vòng 2" sau đó là QA yêu cầu chạy lại.

Job được xếp lúc 08/12 09:43 (Discord msg `1579689854487502970`). Đó là `loai_job: tinh_nang`, gồm các tab `rating, widget, daily checkin, iaa, gen-ngam`.

## (a) Mốc giờ

### Phiên 1 (`09e3c4dd`, thư mục `scratch-261208/...-094826`)

| Bộ | Giờ | Ghi chú |
|---|---|---|
| Preflight | 09:48–09:51 | |
| Rating | 09:51–10:24 | Lệnh đầu thiếu `--tc`, phải chạy lại |
| Khai công thức rating (subagent) | 10:25–11:01 | |
| Rating `--gop` vòng 1 | 11:01–12:01 | |
| Widget | 12:01–12:11 | 7 PASS, 2 BLOCKED |
| Daily checkin | 12:11–12:14 | 11 NEEDS_HUMAN |
| Khai công thức checkin + chạy thử | 12:15–12:38 | |
| Checkin `--gop` | 12:38–12:45 | 14/14 PASS |
| IAA khung + khai khuôn lái (subagent) | 12:45–13:42 | |
| `rcr-iaa chay` lần 2 | 13:42–14:17 | 38 PASS |
| Gen ngầm lần 1, rồi khai công thức (subagent) | 14:17–15:18 | |
| Gen ngầm lần 2 (`--tiep`) | 15:18–16:10 | |
| Rating `--gop` vòng 2 | 16:11–18:09 | Mất 1h58, kết quả 23/23 PASS. Code đổi cf9e258 → 4ed8a7f |
| Chấm tay rating / widget / checkin | 18:32–20:22 | Subagent |
| Chấm tay IAA (5 đợt) | 20:22–22:09 | Subagent |
| Rà gen ngầm + gen ngầm lần 3 (`--tiep`, bật reward 22:45–00:07) | 22:09–02:22 | Subagent |
| Sự kiện cuối, rồi OOM-kill | 02:23 → 02:40:37 | |

### Phiên 2 (`b401bb79`, thư mục `scratch-261209/...-024219`)

| Bộ | Giờ |
|---|---|
| Rating | 02:44–03:58 (74 phút) |
| Widget | 03:59 |
| Checkin | 04:08–04:15 |
| IAA | 04:16–04:51 |
| Gen ngầm | 04:52–06:49. Riêng nhóm chung mất 90 phút. Log dừng giữa lúc đặt config nhóm r06 |
| Gen ngầm r06 chạy lại | 06:52–07:59 |
| Chấm tay (subagent) | 08:06–09:28 |
| Widget chạy lại (launcher sót widget) | 08:56–09:05 |
| Checkin chạy lại | 09:29–09:35 |
| Phiên QA `kill_tree 1289014` → `exit=143`, rồi gộp `--gop` → `run-AIP872-gop` | 09:39 |

### Sau phiên 2 (phiên QA `3a5688ec`)

- Chạy lại 12 case IAA: 10:46–11:30.
- Chạy lại gen ngầm (nhóm r01 + chung + r06): 11:56–13:41.
- Gộp lại lúc 13:42. Kết quả mới: **82 PASS · 20 FAIL · 18 NH · 5 BLOCKED**.

## (b) Bộ và case tốn giờ nhất

Tổng `thoi_gian_s` của tool:

| Giai đoạn | Thời gian tool |
|---|---|
| Phiên 1 | 461 phút |
| Phiên 2 | 199 phút |
| Chạy lại sau đó | 251 phút |

Phần còn lại của phiên 1 là Claude khai công thức (~2h50, 4 subagent) và chấm tay (~7h50).

Theo bộ, phiên 1:

| Bộ | Thời gian |
|---|---|
| Rating | 209 phút (3 lượt: 32 + 59 + 118) |
| Gen ngầm | 184 phút |
| IAA | 46 phút |
| Checkin | 13 phút |
| Widget | 9 phút |

Case tốn nhất:

- Rating gop2: R01-02 21 phút, R01-05 20 phút, R01-10 17 phút.
- R01-05 ở lượt đầu: 11 phút.
- Phiên 2: R01-02 12 phút.

`lich_su_verdict` của mỗi case chỉ dài 1–2 phần tử, vì mỗi vòng ghi ra file lượt mới. Record không có trường `so_lan_tong`.

## (c) 30 case BLOCKED

30 = 28 NEEDS_HUMAN + 2 BLOCKED. File `truoc-iaa-tay` đếm ra 31; một case FAIL đã được đổi sang NH lúc 10:09.

| Nhóm | Số case | Lý do |
|---|---|---|
| IAA `-01`/`-05` (IAA-01-01…10-01, 05-05, 09-05) | 12 | "khung lượt — chờ tool lái theo nhóm": phiên 2 bị kill trước khi chấm tay |
| Daily checkin | 10 | R01-05 dừng ở bước 2, kéo theo 9 case nối chuỗi R01-06…R06-02 bị bỏ qua |
| Gen ngầm | 7 | R07-01..04 cần mua Premium thật (4 case). R02-01 tool không bắt được mốc popup. R05-05 không bắt được toast/ô History. R01-03 |
| Widget R03-01/02 | 2 | Cần máy Android < 8, máy đang chạy là Android 15 |

## (d) Ai kích hoạt chạy lại

- **Các vòng `--gop` trong phiên 1**: do chính Claude con gọi, theo prompt của bot tại `src/rcr/bot_chay_claude.py:152` ("tối đa 2 vòng `--gop`"). Rating gop2 lúc 16:11 diễn ra sau khi QA nhắn "sửa luôn mấy chỗ tool đo sai đi" lúc 15:23.
- **Lần chạy lại toàn bộ lúc 02:42**: do bot **tự** chạy. Journal:
  - `02:40:37 The kernel OOM killer killed some processes in this unit`
  - `02:40:40 ... 10.5G memory peak`
  - `02:41:10 Scheduled restart`
  - `02:42:17 tu tao testvsl ... 2.0.0 (15): testvsl đang gán 13 key (có lượt đang chạy?)`

  Job vẫn còn trong `bot-hang-doi.json`. Bot không gọi `--tiep` vì `luot_do()` (`bot_chay_claude.py:479`) chỉ glob `out/*.luot.json` ở cấp trên cùng. File lượt của phiên 1 nằm trong `out/scratch-261208/...` và đều có `xong: true`.
- **Sau 09:39**: QA ra lệnh trong phiên Claude `3a5688ec`.
  - 10:45: "chạy lại 12 case block của iaa đi"
  - 11:56: "chạy lại 21 case fail với cần xem tay của gen ngầm nữa đi"

## (e) Khoảng đứng im / lỗi

- **02:23–02:40**: phiên 1 không còn sự kiện nào, sau đó bị OOM-kill. Bot hết RAM, peak 10.5G.
- **09:51–10:24**: lệnh rating đầu thiếu `--tc`, phải chạy lại.
- **Gen ngầm phiên 2**: nhóm chung mất 90 phút. r06 dừng ngang lúc 06:49, phải chạy lại 67 phút.
- **Widget phiên 2**: launcher sót widget → 5 BLOCKED, phải chạy lại.
- Không thấy lỗi cài build hay hết giờ background nào của AIP872. Lỗi cài build lúc 11:30–11:33 ngày 09/12 là của AIP882.
- Các khoảng lặng còn lại 15–120 phút là chờ lệnh nền hoặc chờ subagent chấm tay; máy vẫn đang chạy trong lúc đó.

## Việc 2

- Đã `git pull origin main`. Repo không có remote tên `duyenlta`; `origin` là DuyenLTA. HEAD = `de76c55`.
- Trước khi restart, bot rảnh:
  - không có tiến trình `rcr-*` hay `claude -p`;
  - bot không có tiến trình con;
  - hàng đợi `jobs=[]`;
  - không khóa `.may-*.lock` nào đang bị giữ.
- Đã `systemctl --user restart rcr-bot` lúc 17:11:36, hiện active.

## Câu hỏi còn mở

- Có nên sửa `luot_do()` để quét cả `out/scratch-*/`, hoặc gỡ job khỏi hàng đợi khi bot restart, để OOM không còn kéo theo chạy lại từ đầu?
