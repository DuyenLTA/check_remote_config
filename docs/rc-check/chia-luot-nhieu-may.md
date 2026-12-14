# Chia một lượt cho nhiều máy (cùng PC)

Một app có bộ TC dài thì máy test đang rảnh trên **cùng PC** nhảy vào giúp lượt đang chạy. Kết quả vẫn là
1 file lượt, 1 report, 1 menu bug. Bật bằng biến môi trường `RCR_CHIA_LUOT=1` (mặc định tắt — tắt là chạy y như cũ).

## Khi nào bot chia
- Máy rảnh **và** hàng đợi không còn job nào lấy được (còn job khác thì vẫn mỗi máy một app như cũ).
- Lượt đang chạy còn **≥ 6 case** chờ (cài build cho máy phụ mất 3–5 phút).
- Mỗi máy chỉ được mời **một lần** vào một lượt (bị từ chối / nhả máy thì không mời lại → không cài đi cài lại).
- Có job mới vào hàng → máy phụ chạy xong cục case đang làm rồi nhả máy cho job mới.
- Không áp dụng: IAA, gen ngầm, Next-Gen, sub, verify bug; không chia sang PC khác.

## Cách chạy
1. Máy chính (`rcr-check` do Claude gọi) chia case thành **cục**: 1 case lẻ, hoặc nguyên một chuỗi "Tiếp nối"
   (chuỗi luôn chạy trọn trên 1 máy). Hàng chung nằm ở `out/chia-luot/<pkg>-<serial>-<giờ>/queue.json`.
2. Bot cài build cho máy rảnh (gỡ app → tải lại release từ App Tester) rồi chạy
   `rcr-check --package <P> --serial <máy phụ> --tro-giup <thư mục lượt>`.
3. Máy phụ dùng **bộ TC máy chính tải đầu lượt** (chép vào thư mục lượt) — cả lượt chấm cùng một bản sheet.
   Version app khác máy chính → máy phụ không chạy. Case đòi đúng hãng / đời Android thì để máy chính.
4. Máy chính gộp kết quả máy phụ sau mỗi case. Tin gốc có dòng `🔀 Chia lượt: N máy · X/Y case xong` (≤ 60s/lần).
5. Report có nhãn máy trên từng case **chỉ khi** lượt thật sự chạy ≥ 2 máy.

## Remote Config (bản release)
Mọi máy cùng app đọc chung điều kiện `testvsl` trên Firebase, nên đổi RC phải xếp hàng:
- Khoá RC theo package (`out/.rc-<pkg>.lock`): giữ từ lúc gắn key → pm clear → mở app → app đọc xong RC,
  rồi **gỡ đúng key mình gắn** và nhả khoá. Phần còn lại của case các máy chạy song song.
- Nhả khoá khi log SDK báo app đã áp RC (`FirstOpenSDK: Handle remote config` / `Fetch firebase successfully`) —
  đo 14/12/2026: Pixel 4 2,6–4,3s, OPPO 2,4–2,5s sau khi mở app. App không có dòng đó → dự phòng: ≥ 8s và đã thấy
  request ad đầu tiên, tối đa 45s.
- Case có ẩn app / mở lại / kill / mất mạng lúc mở → giữ khoá **cả case** (app có thể đọc RC lại).
- Khi đang chia: cấm `dat` / `tra_het` (gỡ sạch testvsl) cho cùng project Firebase — kể cả lệnh chạy tay.
  Chỉ gắn thêm / gỡ key của mình, đúng luật "chỉ đổi giá trị testvsl".
- Bản debug (config ghi vào máy) không cần khoá RC.

## Sự cố
| Tình huống | Tool làm gì |
|---|---|
| Máy phụ rút cáp / chết giữa case | Cục case về hàng chung, máy khác chạy lại |
| Máy phụ mất cáp > 5 phút | Bot dừng tiến trình máy phụ |
| QA bấm Dừng | Dừng cả máy chính lẫn máy phụ |
| Firebase lỗi lúc gỡ key | Ghi sổ `.rc-<pkg>.so.json`, người giữ khoá sau dọn |
| Máy phụ treo | Sau 60 phút máy chính xin nó dừng, chờ thêm 10 phút rồi kết thúc; case còn lại chạy `--tiep` |

## Tắt
Gỡ `RCR_CHIA_LUOT` khỏi env bot rồi restart bot lúc rảnh.

## Còn phải thử trên máy thật
Lượt 2 máy (debug và release) so với 1 máy; job mới vào giữa lượt;
rút cáp máy phụ; bot restart giữa lượt chia.
