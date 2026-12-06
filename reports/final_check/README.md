# Rà soát cuối và xuất file nộp – 2026-12-06

## Cách làm

- **Ground truth là bản nhóm sửa tay.** Nhóm sửa trực tiếp trong XLSX của CPO_19 và CPO_20 ở commit `927cbaf` (41 hàng ở
  CPO_19, 6 hàng ở CPO_20). Bản này được chụp một lần thành `data/<W>/07_export/manual/<W>_parallel.tsv` và dùng làm gốc.
  CPO_18 cũng có bản chụp, nhưng ở CPO_18 bản này trùng với file nộp cũ.
- **Mọi sửa của đợt này** nằm trong `reports/final_check/edits.tsv`: 118 thao tác (67 của đợt rà soát; 44 nguồn `nhom`: phần nhóm sửa tay ngày 2026-12-06 và khôi phục CPO_19 hàng 1587; 7 nguồn `selfcheck`: lỗi phát hiện khi tự kiểm tra), mỗi dòng ghi nhãn lỗi và lý do. Lệnh áp:

  ```powershell
  python scripts/apply_review_edits.py --stage final --work-id CPO_18,CPO_19,CPO_20   # áp lên bản sửa tay
  python scripts/export_final.py                                                     # dist/final_<ngày>/04_dong_hang + notes.xlsx + kiểm tra
  ```

  - Số dòng trong `edits.tsv` tính theo hàng Excel của bản sửa tay.
  - Hàng mới chèn đánh số thập phân, ví dụ `212.5`.
  - Tầng `review` cũ giờ từ chối ghi khi đã có `manual/`, nếu không sẽ xoá mất phần nhóm sửa tay.
- **Không hàng nào nhóm đã sửa bị ghi đè.** Không thao tác nào chạm vào 47 hàng nhóm sửa. Ngoài các hàng có thao tác,
  mọi hàng của bản sửa tay vẫn còn nguyên văn trong file nộp (`export_final.py` kiểm, mất 0 hàng).
- **Quy ước học từ bản sửa tay của nhóm, áp sang các hàng còn lại:**
  - bỏ ký hiệu khảo dị/chú thích trong ô;
  - tách câu bị ghép sang hàng riêng;
  - câu Hán nguồn không in thì thêm hàng `[MASK]×7`, các ô dịch giữ nguyên;
  - bỏ nhan đề hoặc tiểu dẫn khỏi ô khi không có câu tương ứng ở vế kia;
  - sửa chữ Hán OCR theo ảnh trang.
- **Không sửa nội dung bản dịch.** Chỉ đổi ranh giới hàng/ô. Riêng các phần không thuộc bản dịch thì được bỏ đi: chú
  thích OCR «Phần 2: (bị cắt)», số thứ tự bài «I.», «II», nhan đề phụ.
- **Phát hiện bằng:**
  - so số chữ Hán với số âm tiết của âm trong từng hàng;
  - tìm ký hiệu chú thích, nhan đề `其二` dính vào ô, và các khối ô trống nằm giữa hai hàng có nội dung;
  - đối chiếu từng chỗ nghi ngờ với ảnh trang `02_extraction/pages/`.

## Kết quả theo tác phẩm

| Tác phẩm | Hàng nộp | Đã kiểm | Thao tác đợt này | Ghi chú trong notes.xlsx |
|---|---|---|---|---|
| CPO_17 | 477 | 477 cặp Hán–âm (chưa có nghĩa, thơ) | 0 | 2 |
| CPO_18 | 1072 | 1072 | 6 | 8 |
| CPO_19 | 3031 (bản sửa tay 3027) | 3027 | 35 + 6 của nhóm | 49 |
| CPO_20 | 1533 (bản sửa tay 1524) | 1524 | 26 + 37 của nhóm | 33 |
| CPO_26 | 1958 | 1958 cặp Hán–nghĩa | 0 | 1 |

`export_final.py` cho cả 5 file:
- TSV giống XLSX từng ô, số dòng bằng nhau;
- mỗi dòng TSV đúng 3 TAB, không có tab hay xuống dòng trong ô;
- không ô gộp, không công thức, không hàng trống, không ô Hán trống;
- CPO_17 giữ sheet `REVIEW`, sheet `DONG_HANG` không đổi.

Tổng số hàng chính thức (CPO_17–20 và CPO_26) là **8071**.

### CPO_17
- Cặp Hán–âm: số chữ Hán khớp số âm tiết ở cả 477 hàng. Không có ô âm trống.
- Hai chỗ dị bản của nguồn (到, 漢/thán) vẫn giữ trong notes.

### CPO_18
- **Sửa cột Hán theo ảnh:**
  - hàng 162: 慈悲正印學道大通;
  - hàng 329: thêm chữ 至;
  - hàng 434: thêm 又云：, 工 → 王.
- **Bỏ khỏi cột Hán:** ghi chú dị bản (一作秋), (一作涯) ở hàng 1046–1047.
- **Bỏ khỏi ô âm:** ký hiệu `(?){2}` ở hàng 137.
- **Khối nghĩa trống** ở hàng 133–169 và 1029–1058: sách chỉ in phiên âm (và dịch thơ). Giữ trống và ghi vào notes.

### CPO_19
Các số hàng dưới đây là số trước khi nhóm tách hàng 1330 ngày 2026-12-06 (từ 1331 trở đi nay cộng 1; `docs/notes.tsv`
dùng số mới). So với bản nhóm sửa tay, số hàng lệch +3 đến +4: đợt này chèn thêm 4 hàng và xoá 1 hàng nhan đề.

- **Chèn hàng `[MASK]×7`** cho những câu Hán mà nguồn không in, tách âm/nghĩa của các câu đó sang hàng mới: 213 (龍門…),
  584 (Sất mã quân vương…), 595 (Mạn đạo Uyên Minh…).
- **Thêm chữ Hán OCR bỏ sót theo ảnh:** 君不見 (51), 古語云： (719), 恭審： (1741), 祺不一。 (1979), 之久睽。 (2072).
- **Bỏ nhan đề dính đầu ô Hán:** 267, 996, 1137.
- **Chép lại chữ Hán OCR rác theo ảnh:** 585 (dòng in hỏng, một chữ để `[MASK]`), 726–728 (bài kệ), 931.
- **Sửa ranh giới:**
  - 582–583;
  - 722–724 (然則, tách câu kệ);
  - nhan đề bài 92 bị tách thành hàng riêng: đã xoá hàng đó và gộp nghĩa «Vượt Hoàng Hà! Vượt Hoàng Hà!» về hàng 653.
- **Các dòng nhóm nêu:**
  - 1577 → hàng 1580 (âm bị cắt);
  - 1583 → hàng 1587 (âm thiếu đoạn, trang 490);
  - 1868 → hàng 1872 (âm bị cắt).

  Cả ba đã ghi trong notes là «lỗi nguồn, nhóm đã xác nhận», không điền thêm.
- **Lỗi nguồn mới ghi vào notes:**
  - Hán in thiếu ở hàng 387 (đoạn 回雁之峰…), 2297 (爲荷) và 2834 (戴之至);
  - âm in thiếu ở hàng 818–819 và 1808;
  - nghĩa in thiếu ở hàng 1167–1168.

### CPO_20
- **Thêm vào cột Hán:** 大抵： (971).
- **Chép lại chữ Hán OCR rác theo ảnh:** 972, 1178, 1348.
- **Bỏ khỏi cột Hán:**
  - rác OCR: 982, 986, 1205;
  - nhan đề: 1344, 1372, 1474 (其二).
- **Sửa ranh giới:** 964–966, 1254–1255, 1262–1263.
- **Chèn hàng `[MASK]×7`:** 1416 (人道人生如蜉蝣, nguồn không in).
- **Bỏ phần không thuộc bản dịch:**
  - «Phần 2: (bị cắt)» (1062);
  - nhan đề phụ (癸丑年二月初九日) (1123);
  - số thứ tự bài «I.», «II» (1469, 1474).
- **Bảy khối ô trống được xác định là do nguồn không có loại dịch đó:**
  - âm: 202–326, 745–803, 1006–1043;
  - nghĩa: 636–744, 977–1005, 1071–1104, 1245–1297.

  Căn cứ: tiêu đề mục trên các trang, và việc OCR toàn sách không có phiên âm tương ứng. Tất cả đã ghi vào notes.

### CPO_26
- Chỉ kiểm cặp Hán–nghĩa: không có ô nghĩa trống, không có hàng nào lệch bất thường về độ dài.
- Nhóm xác nhận ngày 2026-12-06: **CPO_26 nộp chính thức**, nằm cùng thư mục `04_dong_hang/` với các tác phẩm khác.

## Nhóm sửa tay 2026-12-06 (sau commit 6ef4f0b)

Nhóm sửa trực tiếp trong XLSX của bản xuất. Các sửa này được chép thành thao tác nguồn `nhom` trong `edits.tsv`, nên
chạy lại `--stage final` vẫn ra đúng bản của nhóm (đã so từng ô với file Excel của nhóm). Số hàng theo file nộp mới.

- CPO_19 hàng 1330–1331: tách 王者植有禮…順其自然。 / 本國自丁氏…; bổ sung âm «thuận kỳ tự nhiên.» theo ảnh.
- CPO_19 hàng 2179: bổ sung âm «nguyện dã.» (OCR cắt, không phải lỗi nguồn).
- CPO_20 hàng 252: nhóm xác nhận sách không in dịch nghĩa câu này – lỗi nguồn, giữ trống.
- CPO_20 hàng 266–268: tách 使斯心不越於矩绳。 / 而無憶乎衿影。 / 是吾盧為養真底安宅也。
- CPO_20 hàng 270–280: tách khối 揚庸楣間 … 今遭值盛時 (5 hàng cũ) thành 11 hàng theo câu, sửa dấu câu Hán cho khớp.
- CPO_20 hàng 252: sửa dấu câu Hán (，→。). Hàng 265 (保其固有。勉其未能。) nhóm để nguyên một hàng.
- Các số hàng CPO_20 ở mục CPO_20 phía trên là số cũ: từ hàng 266 trở đi nay cộng 8.
- Số hàng trong `docs/notes.tsv` đã cập nhật theo các lần tách này.

## Điểm chưa chắc, cần nhóm đối chiếu ảnh gốc

1. ~~CPO_19 hàng 1586~~ (nay 1587): nhóm quyết khôi phục; đã thêm lại 自乂安發行，前往昇龍拜迎. Ghi chú cũ: Bản sửa tay của nhóm đã xoá đoạn Hán 自乂安發行，前往昇龍拜迎 và để lại
   «，，». Ảnh trang 488 vẫn in đủ đoạn này, và âm, nghĩa cũng có. Theo nguyên tắc không đảo lại chỗ nhóm sửa, nên chưa
   khôi phục.
2. **CPO_19 hàng 585.** Chữ thứ 6 của dòng in hỏng đang để `[MASK]`; theo âm thì có thể là 神.
3. ~~CPO_19 hàng 1330 và 2178~~: nhóm đã đối chiếu và sửa (xem mục trên).
4. **CPO_19 hàng 1263.** Thiếu «Kỳ tụng từ viết:». Sách có in, nhưng OCR bỏ sót; theo quy tắc không điền thêm.
5. ~~CPO_20 hàng 252~~: nhóm xác nhận lỗi nguồn.
6. **CPO_20 hàng 551** (số cũ 543). Ô âm trống, dù sách có phiên âm hai câu đầu bài. Đây không phải lỗi nguồn; chưa điền.
7. **Lỗi OCR trong bản dịch** (ví dụ CPO_18 hàng 690 «dịcử», CPO_20 hàng 504 «I am hà thủy») được giữ nguyên theo quy
   tắc không sửa bản dịch.

## Tự kiểm tra 100 hàng mỗi tác phẩm (2026-12-06)

`python scripts/self_check_final.py` tạo `reports/self_check_final/<W>_TU_KIEM_TRA.xlsx`, với 3 sheet HUONG_DAN,
TU_KIEM_TRA và TONG_HOP.
- Mẫu gồm 100 hàng: chia file nộp thành 100 đoạn bằng nhau, mỗi đoạn rút ngẫu nhiên 1 hàng (seed 20261206).
- Từng cặp Hán–âm, Hán–nghĩa, Hán–thơ được đối chiếu tay. Hán–âm được kiểm thêm bằng cách so số chữ Hán với số âm tiết.
- Nhãn nằm ở `labels.tsv` và ghi tình trạng **lúc kiểm**. Các lỗi đã sửa được ghi «đã sửa» và có thao tác nguồn
  `selfcheck` trong `edits.tsv`. Lỗi thuộc bản dịch, hoặc âm có chữ mà Hán không có, thì không sửa mà ghi vào
  `docs/notes.tsv` (thêm 15 dòng).

| Tác phẩm | Âm: lỗi/hợp lệ | Nghĩa: lỗi/hợp lệ | Thơ: lỗi/hợp lệ |
|---|---|---|---|
| CPO_17 | 0/100 (0%) | – | – |
| CPO_18 | 7/100 (7%) | 2/94 (2,1%) | 0/3 (0%) |
| CPO_19 | 5/100 (5%) | 2/100 (2%) | 1/24 (4,2%) |
| CPO_20 | 4/85 (4,7%) | 5/87 (5,7%) | 0/58 (0%) |
| CPO_26 | – | 0/100 (0%) | – |

Đã sửa:
- CPO_18 hàng 920: chép lại câu nghĩa từ OCR trang 503;
- CPO_19 hàng 891–892: hai câu dịch thơ bị đảo;
- CPO_20 hàng 970–972 và 1037–1039: sửa ranh giới;
- CPO_20 hàng 943: xoá rác OCR.

Không thêm chữ vào Hán khi chỉ có căn cứ là âm. Lần đầu tôi đã thêm 曲, 耳, 矣, 葵心, 天聽, 一 theo âm, nhưng nhóm xác
nhận ở CPO_18 hàng 233 và 319 rằng Hán gốc không có chữ đó, nên đã bỏ cả 6 chỗ và ghi vào notes. Còn cần xem ảnh:
CPO_18 hàng 822, 906; CPO_19 hàng 1722, 1871, 2314; CPO_20 hàng 329, 435, 963, 1152.
