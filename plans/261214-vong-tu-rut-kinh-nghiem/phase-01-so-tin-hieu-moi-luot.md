# Phase 01 — Sổ tín hiệu mỗi lượt (không AI)

## Context
- Job Check báo kết quả: `src/rcr/bot_job_check.py:131` `bao_ket_qua`; khối ghi log lượt idempotent `da_log` ở `:161-168`
  (gọi `usage_log.ghi_luot_bot`, bọc try/except) → móc ngay sau, cờ riêng `da_tin_hieu`.
- Job verify: `src/rcr/bot_job_verify.py:233` `_bao_ket_qua`; `dong` (done/todo/giu/bo/vanloi) tính ở `:236-239`,
  `da_bao` ở `:251`.
- Menu bug: `src/rcr/bot_nut_bam.py:154` `review_bug`; nhánh "Không có bug thật" `:172-178`; log Jira thành công `:224-225`
  (`c["jira"] = kq`). Tick `bug_chon` = index trong `c["bugs"]`.
- Mọi menu bug đi qua `bot_hop_thu_bug.gan_bug` `src/rcr/bot_hop_thu_bug.py:45` (luồng Check `bot_job_check.py:172`,
  verify `bot_job_verify.py:260`, hộp thư `bot_hop_thu_bug.py:77`) → chỗ duy nhất gắn `luc_menu`.
- Trường job không mang sang job mới: `src/rcr/bot_hang_doi.py:128` `TRUONG_LUOT` (dùng `:184`, `:217`).
- File lượt: `out/*.luot.json`; tìm file của package từ mốc giờ: `bot_bug_tu_file_luot._file_luot`
  `src/rcr/bot_bug_tu_file_luot.py:24`. Record có `key, tab, verdict, lines[{v,e,r}], loi_chay, actual,
  precondition_thieu, ad_click, khong_on_dinh, thoi_gian_s, may, cham_tay[{dong,v,ly_do,ai,luc}]` (đã soi 258 file thật).
- Lỗi chạy: `run_batch.py:536-537` `error_record(...) + loi_chay=True`, lý do ở `actual` (vd "uiautomator dump that bai",
  "adb ... qua thoi gian cho" `adb_client.py:85`, "device not found").
- Chấm tay: `cham_tay.cham` `src/rcr/cham_tay.py:49`; ghi đè verdict dòng ở `:104-105` → mất verdict tool → thêm `v_truoc`.

## Overview
Ưu tiên P1 của plan. Ghi 3 loại sự kiện, mỗi sự kiện 1 dòng JSON vào `out/tin-hieu-luot.jsonl`. Không gọi Claude, không
mạng. Lỗi ghi chỉ log, không chặn báo kết quả / menu / ping.

## Kiến trúc — lược đồ dòng (ASCII, giới hạn để file không phình)
```
{"loai":"luot","luc":<epoch>,"may_bot":host,"ten_may":"Pixel 4 (ab12)","job":"check|verify|sub|tinh_nang",
 "ma","version","package","sdk","trang_thai","phut","msg_id","so_bug",
 "so_case","dem":{"PASS":n,...},"giay_tb","giay_cham_nhat":[[case,s]x5],
 "can_nguoi":[{case,tab,dong,v,ly_do}]<=60, "cham_tay":[{case,dong,v_truoc,v,ai}]<=60,
 "loi_chay":[{case,loi}]<=30, "blocked":[{case,ly_do}]<=30, "ad_click":[case], "khong_on_dinh":[case]}
{"loai":"menu_bug","luc","msg_id","ma","version","package","sdk","ket":"log|khong_bug",
 "de_xuat":[{case,tab,expected<=200}], "chon":[case]}
{"loai":"verify","luc","msg_id","ma","version","package","dong":[{key,case,ket,ly_do}]}
```
`ly_do`/`loi` cắt 200 ký tự. Nguồn `can_nguoi`: dòng có `v` ∈ NEEDS_HUMAN/NOT_VERIFIABLE (`verdict_levels.py:14-15`)
ở bản ghi cuối mỗi case.

## Related code files
Tạo: `src/rcr/tin_hieu_luot.py` (~150 dòng): `FILE="tin-hieu-luot.jsonl"`, `ghi(out, dong)`, `dong_luot(job, kq, out)`,
`dong_menu(c, chon, ket)`, `dong_verify(job, dong)`, `ghi_an_toan(out, ham, *a)` (try/except + log.warning).
Sửa:
- `bot_job_check.py:161-168` — thêm khối `if not job.get("da_tin_hieu")` gọi `tin_hieu_luot.ghi_an_toan(...)` rồi
  `cap_nhat(job, da_tin_hieu=True)` (+5 dòng, file 182 → ~187).
- `bot_job_verify.py` sau `:251` — tương tự với `dong_verify` + `dong_luot` (+5 dòng; file đã 267, không tách thêm ở phase này).
- `bot_nut_bam.py:173` (khongbug) và sau `:225` (log xong) — 1 dòng mỗi chỗ `tin_hieu_luot.ghi_an_toan(out, dong_menu, ...)`.
- `bot_hop_thu_bug.py:47` `gan_bug` — thêm `"luc_menu": time.time()` (time đã import `:21`).
- `bot_hang_doi.py:128` — thêm `"da_tin_hieu"` vào `TRUONG_LUOT` (job xếp lại từ tin cũ không mang cờ → lượt mới vẫn ghi).
- `cham_tay.py:104-108` — ghi `"v_truoc": lines[n-1]["v"]` (đọc TRƯỚC `update`) vào mỗi phần tử `cham_tay`.
- `bot_bug_tu_file_luot.py:24` — thêm tên công khai `file_luot = _file_luot` để module mới không gọi hàm `_`.

## Implementation steps
1. Viết `tin_hieu_luot.py`: đọc file lượt qua `file_luot(out, package, job["bat_dau"])`, lấy bản ghi mới nhất theo `key`
   (giống `bug_tu_file_luot` `:51-70`), build dòng; không thấy file lượt → dòng `luot` chỉ có meta + `so_case=0`.
2. `append` mở `"a"` UTF-8, `json.dumps(ensure_ascii=False)` + `\n`; một lần write để dòng không vỡ.
3. Móc 4 chỗ ở trên; mọi lời gọi qua `ghi_an_toan`.
4. Comment code tiếng Việt không dấu giải thích VÌ SAO (vd "ghi sau khi bao ket qua: loi file khong duoc chan menu bug").

## Todo
- [ ] `tin_hieu_luot.py` + test
- [ ] móc `bot_job_check`, `bot_job_verify`, `bot_nut_bam`
- [ ] `luc_menu` ở `gan_bug`; `da_tin_hieu` ở `TRUONG_LUOT`; `v_truoc` ở `cham_tay`
- [ ] chạy toàn bộ test

## Tests (`tests/test_tin_hieu_luot.py`, `tests/test_cham_tay_v_truoc.py`)
- Unit: `dong_luot` từ file lượt giả (2 bản ghi cùng key → lấy bản sau; loi_chay; cham_tay có v_truoc; cắt list 60).
- Unit: `dong_menu` "khong_bug" → `chon=[]`; "log" → đúng case theo index; index ≥ 25 vẫn đúng.
- Unit: `ghi_an_toan` khi thư mục chỉ đọc → không raise.
- Integration: `bao_ket_qua` với bot giả (mẫu `tests/test_bot_nut_bam_chi_chu_bot.py`) gọi 2 lần (gửi lại sau mất mạng)
  → đúng 1 dòng `luot`.
- `cham`: dòng NEEDS_HUMAN chấm PASS → `cham_tay[-1].v_truoc == "NEEDS_HUMAN"`; test cũ `cham_tay` vẫn xanh.

## Success criteria
1 lượt = 1 dòng `luot`; 1 lần bấm = 1 dòng `menu_bug`; test cũ không đổi.

## Risk
| Rủi ro | Khả năng×Tác động | Giảm |
|---|---|---|
| Ghi file lỗi làm hỏng báo kết quả | Thấp×Cao | `ghi_an_toan` + đặt SAU `da_bao`; test chỉ-đọc |
| Đọc file lượt lớn chậm event loop | TB×TB | gọi qua `asyncio.to_thread` |
| Lượt máy phụ ghi vào `out/` máy phụ | Cao×Thấp | chấp nhận v1 (ghi rõ docs) |
| jsonl phình | Thấp×Thấp | giới hạn list; ~5 KB/lượt |

## Security
Không ghi token / nội dung tin Discord; chỉ dữ liệu tool + Expected từ sheet TC.

## Rollback
Revert commit; file jsonl để nguyên vô hại.
