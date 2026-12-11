# BÁO CÁO ĐỒ ÁN DÓNG HÀNG HÁN – VIỆT

**Mã đề tài:** CV06 · **Tác phẩm:** CPO_17, CPO_18, CPO_19, CPO_20, CPO_26 · **Ngày:** 09/12/2026 · **Nhóm:** Nguyễn Thị Yến Nhi (24125071), Nguyễn Minh Quân (24125040), Phạm Tiến Đạt (24125027), Nguyễn Khang Thịnh (24125104) (Nhóm trưởng).

## 1. Giới thiệu

Mục tiêu: xây dựng dữ liệu song ngữ Hán–Việt cấp câu/đoạn, mỗi câu Hán gắn với bản **dịch âm** (phiên âm Hán Việt),
**dịch nghĩa** và **dịch thơ** nếu nguồn có. Kết quả mong đợi theo Guideline: tối thiểu 8.000 cặp hợp lệ cho nhóm (tài liệu
PDF scan cần OCR), tỉ lệ lỗi ≤ 30% (mục tiêu nội bộ ≤ 20%), mỗi tác phẩm nộp đồng thời `.tsv` và `.xlsx` giống hệt nhau.

| Mã | Tác phẩm | Nguồn | Phạm vi xử lý |
|---|---|---|---|
| CPO_17 | Chinh phụ ngâm | Wikisource tiếng Việt (HTML) | toàn văn, 477 câu |
| CPO_18 | Sưu tầm và khảo luận tác phẩm chữ Hán của người Việt Nam trước thế kỷ X (Trần Nghĩa) | PDF scan 565 tr. | tr.205–544 (311 tr.) |
| CPO_19 | Ngô Thì Nhậm Toàn tập, tập III | PDF scan 850 tr. | tr.5–833 (820 tr.) |
| CPO_20 | Tổng tập Văn học Việt Nam, tập 8 (Thơ văn Phan Huy Ích) | PDF scan 854 tr. | tr.5–320, 622–806 (501 tr.) |
| CPO_26 | Cựu Đường thư: 卷十一·本紀第十一 代宗 (Bản kỷ đệ thập nhất – Đại Tông), 卷十二·本紀第十二 德宗上 (Bản kỷ đệ thập nhị – Đức Tông thượng) | TXT Hán + TXT dịch, đã dóng theo đoạn, tài liệu cấp thêm | 2 quyển, 324 đoạn |

**Định dạng nộp:** mỗi tác phẩm một file 4 cột `Hán | Dịch âm | Dịch nghĩa | Dịch thơ` (sheet
`DONG_HANG`) để giữ ba loại dịch trên cùng một hàng Hán; cột không có trong nguồn
để trống. Mọi quy tắc kỹ thuật khác (tab, không xuống dòng trong ô, không gộp ô, TSV = XLSX) giữ nguyên.

## 2. Dữ liệu và công cụ

**Kiểm kê nguồn (Guideline bước 2).** CPO_18–20: Hán (phồn thể) và tiếng Việt in chung một quyển, theo từng bài: chữ Hán →
PHIÊN ÂM → DỊCH NGHĨA → DỊCH THƠ (có bài thiếu phần) → chú thích/khảo dị. CPO_17: một trang web chứa chữ Hán và phiên âm.
CPO_26: văn xuôi sử, mỗi đoạn Hán có một đoạn dịch nghĩa, không có phiên âm và dịch thơ.

| Mã | Tên tệp | Định dạng | Số trang (tổng / xử lý) | Trang loại và lý do | SHA-256 (8 ký tự đầu) |
|---|---|---|---|---|---|
| CPO_17 | `Chinh phụ ngâm` (Wikisource, `oldid=119129`), `viet.html` | HTML | – / 477 câu | –  | `85fb4773` |
| CPO_18 | `Sưu tầm và khảo luận tác phẩm chữ Hán của người Việt Nam trước thế kỷ X` | PDF scan | 565 / 311 | 29 trang ảnh chụp thủ bản (tr.261–281, 306–307, 327–329, 335, 361–362) | `02097c62` |
| CPO_19 | `Ngô Thì Nhậm Toàn Tập - 3` | PDF scan | 850 / 820 | tr.5–13 lời giới thiệu; tr.258–266 toàn tiếng Việt | `07b443fd` |
| CPO_20 | `Tổng Tập Văn học Việt Nam 8` | PDF scan | 854 / 501 | tr.321–621 văn xuôi chỉ có tiếng Việt | `1c0845a2` |
| CPO_26 | `Cựu Đường Thư — quyển 11–12` | TXT | 2 quyển / 324 cặp đoạn | – | (xem `nguon.md` trong gói) |

| Bước | Công cụ / mô hình |
|---|---|
| Trích ảnh trang | Poppler `pdftoppm` qua `pdf2image` 1.17.0, 300 dpi, tên trang cố định 4 chữ số |
| OCR chữ Hán | PaddleOCR-VL-1.6 (0,9B), cắt **từng dòng** trước khi nhận dạng; môi trường riêng (torch 2.14.1, transformers 5.24.0) |
| OCR tiếng Việt | Qwen2.5-VL-3B-Instruct lượng tử 4-bit nf4 (bitsandbytes 0.50.2; torch 2.5.1, transformers 4.57.6) |
| Dóng Hán – dịch âm | Tool Levenshtein của Lab + từ điển Lab; tra phồn thể bằng OpenCC 1.4.2 |
| Dóng Hán – dịch nghĩa | BERTAlign tự cài lại, embedding BAAI/bge-m3 + "cầu nối âm" (trùng n-gram âm tiết giữa câu âm và câu dịch; CPO_26 không có âm nên chỉ dùng embedding) |
| Dóng Hán – dịch thơ | Aligner `tho`: số dòng bằng nhau thì 1-1 theo vị trí, ngược lại BERTAlign như trên |
| Thư viện, phần cứng | Python 3.11.18, pandas 3.1.1, openpyxl 3.1.5;|

Lý do chọn: chữ Hán in thưa theo lưới, nhận dạng cả trang bị đọc theo cột nên phải cắt từng dòng; Qwen đọc tiếng Việt có
dấu tốt hơn chữ Hán. CPO_17 và CPO_26 là văn bản sẵn có nên không qua OCR.

## 3. Quy trình thực hiện

| # | Bước | Nội dung chính và quyết định quan trọng |
|---|---|---|
| 1 | Trích trang | PDF → `pages/page_NNN.png`; giữ số trang PDF làm mã truy vết. |
| 2 | OCR hai luồng | Hán bằng PaddleOCR-VL, Việt bằng Qwen, mỗi trang một lần; JSON thô **bất biến**, mọi sửa đổi lưu riêng. 16 trang chất lượng kém được OCR lại bằng Qwen. |
| 3 | Dựng lớp OCR | `han.xml` (chỉ chữ Hán), `vie.xml` (chỉ chữ Latin) + TXT từng trang; lọc theo hệ chữ, loại lời dẫn tiếng Anh do Qwen chèn; **sửa tay OCR** chỉ ghi thêm (`corrections.tsv`, có cột người sửa, ngày): 38 dòng. |
| 4 | Tách bài và tách lớp | Trộn hai luồng theo vị trí; mỗi khối Hán mở một bài; máy trạng thái theo tiêu đề mục (PHIÊN ÂM, DỊCH NGHĨA, DỊCH THƠ, CHÚ THÍCH, KHẢO DỊ; so khớp mờ vì OCR sai tiêu đề); thiếu tiêu đề thì suy ra theo thứ tự in; ghi đè theo bài có lý do trong config. |
| 5 | Làm sạch | Bỏ tiêu đề chạy, số trang, chú thích, dòng ghi nguồn; mọi dòng bị bỏ ghi vào `*.dropped.tsv` kèm lý do. |
| 6 | Tách câu | Hán theo dấu câu, thơ không chấm câu theo dòng; **âm tách theo cách tách của Hán** để dóng âm 1-1. |
| 7 | Dóng 3 cặp | Hán–âm, Hán–nghĩa, Hán–thơ trong từng bài (không bao giờ vượt bài). |
| 8 | Xuất 4 cột | Mỗi hàng là **đoạn Hán nhỏ nhất chứa trọn bản dịch** của cả ba cặp (một câu Việt chỉ ở một hàng); dòng dịch lẻ: rác (chú thích, tên người dịch, dịch nghĩa lọt) bị bỏ và ghi `_orphans.tsv`, câu dịch thật gộp vào hàng kề. |
| 9 | Kiểm tra | Cổng kiểm toán tách lớp, chấm theo bộ dóng tay, kiểm định dạng file nộp. |
| 10 | Hiệu đính và rà soát | Ba thành viên rà từng hàng; mọi sửa được ghi thành thao tác có lý do (`edits.tsv`), áp lại được từ đầu. Nhóm sửa tay trực tiếp trong XLSX. Rà soát cuối trên bản sửa tay. Tự kiểm tra 100 hàng mỗi tác phẩm, sửa lỗi phát hiện trong mẫu. Ba thành viên kiểm tay toàn bộ file nộp CPO_18–20 đối chiếu ảnh trang. |

Nguồn văn bản đi nhánh ngắn: CPO_17 trích HTML Wikisource (mỗi dòng thơ một câu Hán + một câu âm), dóng Hán–âm 1-1.
CPO_26: kiểm hai file Hán/Việt cùng số dòng và dòng trống cùng vị trí, mỗi cặp đoạn thành một "bài", tách câu bằng bộ
tách câu của pipeline (bước 6), dóng Hán–nghĩa bằng BERTAlign trong từng đoạn (bước 7), rồi xuất như bước 8.

## 4. Kết quả đạt được

| | CPO_17 | CPO_18 | CPO_19 | CPO_20 | CPO_26 | Tổng |
|---|---|---|---|---|---|---|
| Trang / đoạn xử lý | – | 311 tr. | 820 tr. | 501 tr. | 324 đoạn | 1.632 tr. |
| Dòng OCR Hán / Việt (sau lọc) | – | 1.351 / 3.148 | 5.189 / 11.426 | 3.070 / 8.342 | – | 9.610 / 22.916 |
| Câu Hán / âm / nghĩa / thơ | 477 / 477 / – / – | 1.180 / 1.197 / 1.168 / 8 | 3.713 / 3.785 / 3.411 / 849 | 2.451 / 2.233 / 1.524 / 1.779 | 2.020 / – / 2.211 / – | 9.841 / 7.692 / 8.314 / 2.636 |
| Bead Hán–âm / nghĩa / thơ | 477 / – / – | 1.138 / 1.125 / 1.180 | 3.701 / 3.212 / 3.712 | 2.482 / 1.627 / 2.461 | – / 1.960 / – | |
| **Hàng file nộp** | 477 | 1.072 | 3.031 | 1.533 | 1.958 | **8.071** |
| Ô có nội dung âm / nghĩa / thơ | 477 / 0 / 0 | 1.072 / 1.005 / 34 | 3.028 / 3.018 / 575 | 1.303 / 1.307 / 933 | 0 / 1.958 / 0 | 5.880 / 7.288 / 1.542 |
| **Ô Việt có nội dung** | 477 | 2.111 | 6.621 | 3.543 | 1.958 | **14.710** |

Cả nhóm có **8.071 hàng** dóng hàng (đạt chỉ tiêu 8.000 cặp khi đếm mỗi hàng là một cặp) và **14.710 ô dịch** có nội dung
(khi đếm mỗi cặp Hán – một loại dịch). Số câu, bead ở các dòng trên là của bước dóng tự động; số hàng và ô là của file nộp
sau hiệu đính. Ô trống phần lớn do nguồn không có loại dịch đó: bài không có dịch thơ, các khối CPO_18 (hàng 133–169,
1029–1058) và CPO_20 (ba khối không có phiên âm, bốn khối không có dịch nghĩa) mà sách chỉ in một loại dịch, CPO_26 chỉ
có dịch nghĩa. Các khối này được xác định bằng tiêu đề mục trên trang và OCR cả sách, và đều ghi trong `notes.xlsx`.

**Sản phẩm (thư mục nộp):** `BAO_CAO.pdf/.docx`; `notes.xlsx` (143 dòng: chỗ bản dịch và bản Hán sai khác, kể cả các chỗ đã đối chiếu nguồn ở lượt cuối; cột Tên tác phẩm |
Câu Hán | Câu Việt | Lỗi | Chỉnh sửa); `TU_KIEM_TRA/` (5 bảng tự kiểm tra); mỗi tác phẩm một thư mục `CV06_CPO_xx/` gồm
`01_nguon/` (PDF gốc hoặc văn bản nguồn, `nguon.md`), `02_ocr_tho/han, viet/` (TXT OCR thô từng trang; CPO_17 và CPO_26 là
nguồn văn bản nên chỉ có README), `03_text_sach/` (`han.txt`, `viet_*.txt`, `mapping.tsv` truy vết về dòng OCR),
`04_dong_hang/` (`CPO_xx_parallel.tsv/.xlsx`; `dich_am_lab/` minh chứng tool Lab).

**Ví dụ (nguyên văn file nộp):**

| Hàng (file nộp) | Hán | Dịch âm | Dịch nghĩa | Dịch thơ |
|---|---|---|---|---|
| CPO_19 hàng 16 (tr.17), thơ 1-1 | 道路見從青草出 | Đạo lộ kiến tòng thanh thảo xuất; | Đường cái đi ra từ đám cỏ biếc; | Đường ra từ bãi cỏ xanh ngát; |
| CPO_19 hàng 39 (tr.24), 2 câu Hán, nghĩa gộp | 路經幕府入馮祥故受降城是故疆 | Lộ kinh mạc phủ nhập Bằng Tường, Cố Thụ Hàng thành thị cố cương. | Đường vào Bằng Tường đi qua mạc phủ, Thành Thụ Hàng xưa thuộc cương giới cũ. | Đường qua mạc phủ tới Bằng Tường, Cương giới năm xưa thành Thụ Hàng. |
| CPO_18 hàng 24 (tr.209), văn xuôi | 貧道言淺辭拙，語不宣心，冀奉見之日，當申之於論難耳。 | Bần đạo ngôn thển từ chuyết, ngữ bất tuyên tâm, ký phụng kiến chi nhật, dương thân chi ư luận nạn nhĩ. | Bần đạo ý nông lời vụng, e nói chưa thật rõ lòng, mong ngày gặp ngài sẽ trao đổi thêm những điều còn khúc mắc. | (không có) |

## 5. Đánh giá và thảo luận

| Tiêu chí | Kết quả | Ghi chú |
|---|---|---|
| OCR + làm sạch: CER / WER so với bản hiệu đính tay (50 trang mỗi tác phẩm CPO_18–20) | Hán CER **6,8%**; Việt CER **4,0%**, WER **7,8%** | chỉ câu khớp chuẩn: Hán 5,0%; Việt 2,0% / 5,6% |
| Hán–nghĩa theo bộ dóng tay (399 bead chuẩn, CPO_18–20) | strict F1 **0,922**, row_acc 0,936 | baseline độ dài `length`: 0,744 / 0,794 |
| Hán–thơ theo bộ dóng tay (336 bead, 33 bài có thơ) | strict F1 **0,960**, row_acc 0,951 | `length`: 0,824 / 0,817 |
| Hán–âm: bead 1-1 có số chữ Hán = số âm tiết | CPO_17 99,8%, CPO_18 89,7%, CPO_19 94,8%, CPO_20 97,1% | |
| Hán–âm: tool Lab, match_rate | CPO_18 0,910; CPO_19 0,935; CPO_20 0,882 | chạy ngày 03/12 trên dữ liệu cuối |
| Cổng kiểm toán tách lớp (chữ sai luồng, mất dòng, rò rỉ lớp ≤ 1%, Hán–âm ±10% ≥ 0,85) | đạt cả CPO_18–20 | Hán–âm ±10%: 0,926 / 0,941 / 0,909 |
| CPO_26 Hán–nghĩa | 1.674/1.960 bead 1-1 | mẫu 12 bead ngẫu nhiên đều đúng |
| Định dạng file nộp (4 cột, đúng 3 TAB mỗi dòng, không ô gộp, không công thức, không hàng trống, TSV = XLSX từng ô) | đạt cả 5 tác phẩm | `scripts/export_final.py` |
| Tự kiểm tra 100 hàng mỗi tác phẩm trên file nộp cuối (nhãn OK/OMISSION/ADDITION/MISSING; tỉ lệ lỗi = ô lỗi / ô kiểm hợp lệ) | âm **4,2%**, nghĩa **2,4%**, thơ **1,2%** | đạt ngưỡng ≤ 30% và mục tiêu nội bộ ≤ 20% ở cả 3 cột |

Bộ dóng tay gồm 50 trang đầu mỗi tác phẩm CPO_18–20 do nhóm dóng; cách chấm: chiếu bộ chuẩn lên ID câu của pipeline,
strict F1 = bead trùng khít, row_acc = tỉ lệ câu Hán nhận đúng tập câu dịch. **Bộ chuẩn đã được dùng trong lúc phát triển**
(chọn tham số, phát hiện lỗi), nên số liệu có thể lạc quan so với phần còn lại của sách.

**CER / WER** (`scripts/eval_ocr_cer.py`): tham chiếu là chữ trong bộ dóng tay, do thành viên đối chiếu PDF và sửa lỗi
OCR, đã bỏ tiêu đề, số trang và chú thích. Giả thuyết là câu cùng lớp sau OCR và làm sạch (đúng phần vào file nộp), so
theo từng bài. Hai phía đều chuẩn hoá NFC, chữ thường, bỏ dấu câu. CER = khoảng cách Levenshtein ký tự / số ký tự
chuẩn. WER tính trên âm tiết, chỉ cho tiếng Việt, vì chữ Hán không có ranh giới từ.

| Tác phẩm | Hán CER | Âm CER / WER | Nghĩa CER / WER | Thơ CER / WER |
|---|---|---|---|---|
| CPO_18 | 7,6% | 3,5% / 9,5% | 4,0% / 5,6% | – |
| CPO_19 | 1,6% | 3,6% / 7,4% | 6,9% / 9,3% | 1,3% / 4,1% |
| CPO_20 | 10,9% | 4,0% / 10,9% | 2,3% / 5,7% | 4,8% / 11,2% |
| **Cả 3** (5.660 chữ Hán; 71.233 ký tự Việt) | **6,8%** | **3,7% / 9,3%** | **4,3% / 6,6%** | **3,4% / 8,3%** |

Số trên gồm cả lỗi tách lớp: chú thích lọt vào nghĩa (CPO_18.001), tiêu đề và rác OCR trong lớp Hán (CPO_20.010). Khi chỉ
giữ câu khớp với chuẩn (gần với lỗi nhận dạng thuần), Hán còn 5,0% và Việt còn 2,0% CER / 5,6% WER. WER âm cao hơn CER
vì sai một dấu thanh là sai cả âm tiết. Bản chuẩn được sửa từ chính văn bản của pipeline, nên lỗi người kiểm bỏ sót
không bị tính: đây là **cận dưới** của tỉ lệ lỗi. CPO_17 và CPO_26 không qua OCR.

**Hiệu đính sau dóng tự động.** Ba thành viên rà toàn bộ các hàng CPO_18–20 và ghi chú lỗi. Mỗi ghi chú được đối
chiếu với ô thực tế và ảnh trang rồi chuyển thành thao tác có lý do (2.146 thao tác: sửa OCR, chuyển vế sang hàng đúng,
bỏ nhan đề hoặc chú thích lẫn vào ô, chia lại ranh giới câu). 165 sửa OCR bị loại vì làm sai âm đọc đúng. Sau đó nhóm sửa
tay trực tiếp trong XLSX, và lần rà soát cuối chạy trên bản sửa tay mà không ghi đè chỗ nào nhóm đã sửa (118 thao tác).
Nguyên tắc: không sửa câu chữ của bản dịch, chỉ sửa lỗi OCR có ảnh trang làm căn cứ và đổi ranh giới hàng/ô. Chữ Hán chỉ sửa khi có ảnh trang làm căn cứ, không
suy ra từ phiên âm. Chữ Hán khuyết thì đánh `[MASK]`; câu Hán mà sách không in thì thêm hàng `[MASK]`. Chỗ nguồn sai
khác hoặc in thiếu thì không điền thêm mà ghi vào `notes.xlsx`.

**Kiểm tay toàn bộ file nộp** (`reports/review_final/`, `scripts/review_split_final.py`). File nộp CPO_18–20 (5.636 hàng) được chia đều cho ba thành viên, không ai kiểm tác phẩm mình làm. Từng hàng được đối chiếu với ảnh trang. Kết quả: 389 hàng có ít nhất một ô sai (6,9%): phần 1 (CPO_18, nửa đầu CPO_20) 122/1.882, phần 2 (nửa sau CPO_20, đầu CPO_19) 168/1.870, phần 3 (phần còn lại CPO_19) 99/1.884. Lỗi chủ yếu là chữ OCR: chữ Hán cuối dòng in lệch sang lề trang bên hoặc xuống dòng nên bị bỏ sót, chữ giản thể, chữ Việt sai dấu; ngoài ra có số chú thích và ghi chú dị bản lẫn vào ô, và vài vế câu nằm lệch hàng. Các đề xuất được chuyển thành 424 thao tác (`reports/review_final/edits.tsv`) áp lên file nộp, số hàng không đổi. Không áp các đề xuất chuẩn hoá dị thể (眞→真), vì ảnh trang in đúng dạng dị thể. 25 chỗ là lỗi của nguồn được ghi thêm vào `notes.xlsx`. Sau đó nhóm rà soát tự động thêm một lượt: chữ giản thể còn sót được đổi về phồn thể theo dạng chữ của từng sách (sách in phồn thể). Một chữ chỉ được đổi khi âm Hán-Việt ở cùng vị trí khớp với từ điển, hoặc khi đã đối chiếu ảnh dòng. Đối chiếu như vậy phát hiện 58 chữ OCR đọc nhầm sang chữ khác (ví dụ 缢將 thay cho 猛將), các chữ này được sửa theo ảnh. Lượt này cũng khôi phục dấu cho 3 ô tiếng Việt và bỏ vài số chú thích sót, tổng cộng 433 thao tác. 11 chữ có ảnh quá mờ được giữ nguyên. Lượt đối chiếu nguồn cuối cùng sửa thêm 7 chỗ ghép lệch (câu nghĩa nằm sai hàng ở CPO_20, một câu nghĩa lặp và một nguyên chú của sách lọt vào ô nghĩa ở CPO_19, một câu âm do OCR sinh thêm ở CPO_20). Các chỗ này chỉ chuyển hoặc xoá đúng đoạn văn, không viết lại, và đều được ghi trong `notes.xlsx`.

**Tự kiểm tra** (bảng trong `TU_KIEM_TRA/`, `scripts/self_check_final.py`). Mẫu gồm 100 hàng mỗi tác phẩm, rút trên file nộp
cuối: chia file thành 100 đoạn bằng nhau, mỗi đoạn rút ngẫu nhiên 1 hàng. Từng ô dịch được đối chiếu với Hán và gắn một
nhãn. Ô mà nguồn không có loại dịch đó là `KHONG_CO`, không tính vào tỉ lệ lỗi. Nhãn ghi tình trạng lúc kiểm.

| Tác phẩm | Dịch âm | Dịch nghĩa | Dịch thơ |
|---|---|---|---|
| CPO_17 | 0/100 (0%) | – | – |
| CPO_18 | 7/100 (7%) | 2/94 (2,1%) | 0/3 |
| CPO_19 | 5/100 (5%) | 2/100 (2%) | 1/24 (4,2%) |
| CPO_20 | 4/85 (4,7%) | 5/87 (5,7%) | 0/58 |
| CPO_26 | – | 0/100 (0%) | – |
| **Cả nhóm** | **16/385 (4,2%)** | **9/381 (2,4%)** | **1/85 (1,2%)** |

Lỗi gặp nhiều nhất ở cột âm là phiên âm có âm tiết mà Hán không có, hoặc ngược lại. Phần lớn đây là sai khác của nguồn,
được giữ nguyên và ghi `notes.xlsx`; khi kiểm tay đối chiếu ảnh, một số chỗ hóa ra là chữ in lệch sang lề trang bên và đã được sửa. Các lỗi ranh giới trong mẫu đã được sửa và rà lỗi
tương tự ở hàng lân cận: câu nghĩa nằm lệch hàng (CPO_20), hai câu dịch thơ bị đảo (CPO_19), một câu nghĩa có trong OCR
nhưng rơi khi tách lớp (CPO_18), và rác OCR trong ô.

| Vấn đề | Hệ quả | Cách xử lý | Còn tồn |
|---|---|---|---|
| Qwen lặp vô hạn, bịa dòng (chữ in thấu mặt sau, trang gần trắng), chèn tiếng Anh | dòng rác cắt đôi bài, sai lớp | OCR lại 16 trang; sửa tay 38 dòng; luật loại câu tiếng Anh | chưa rà tay toàn bộ OCR |
| Chữ Hán dày/chữ to: cắt sai dòng, tiêu đề vỡ thành 2 dòng | tiêu đề lọt vào thân bài | luật vùng tiêu đề theo chiều cao dòng (CPO_19, CPO_20) | 11 tiêu đề lọt |
| Chú thích, khảo dị, tên người dịch lọt vào lớp; thiếu tiêu đề mục | câu sai lớp, câu Hán không có cặp | luật tiêu đề mờ, vùng chú thích, ghi đè theo bài; bỏ rác khi xuất | rò rỉ < 1% mỗi lớp |
| Bản dịch đảo câu, dịch thiếu, sách in thiếu dòng | dóng lệch | gộp hai câu đảo thành bead 2-2; hiệu đính tay; chỗ sách thiếu ghi notes, không điền | |
| Trang chỉ có tiếng Việt; bài chỉ in một loại dịch (CPO_18, CPO_20) | ô trống | loại trang khỏi phạm vi; xác định từng khối theo tiêu đề mục, ghi notes | |
| Chữ giản thể lẫn vào kết quả OCR | tra từ điển âm sai | tra dạng phồn thể bằng OpenCC, không sửa văn bản | |

## 6. Kết luận và hướng phát triển

**Đã hoàn thành:** pipeline tái lập được từ PDF tới file nộp (1.632 trang scan) và nhánh cho nguồn văn bản sẵn có. File 4
cột cho 5 tác phẩm có 8.071 hàng và 14.710 ô dịch có nội dung, đạt các kiểm tra định dạng (TSV = XLSX từng ô). Dịch nghĩa
và dịch thơ vượt rõ baseline trên bộ dóng tay. Toàn bộ hàng được nhóm hiệu đính, mọi sửa đổi đều truy vết được. Tự kiểm
tra 500 hàng trên file cuối cho tỉ lệ lỗi âm 4,2%, nghĩa 2,4%, thơ 1,2%. Ba thành viên kiểm tay toàn bộ 5.636 hàng CPO_18–20 đối chiếu ảnh trang;
389 hàng có lỗi đã được sửa. `notes.xlsx` ghi 143 chỗ: sai khác của nguồn và các chỗ đã đối chiếu, sửa ở lượt cuối.

**Hạn chế:** lỗi OCR trong bản dịch chỉ được sửa ở những chỗ người kiểm đã đối chiếu ảnh, nên vẫn có thể còn sót. Một số chữ Hán OCR còn sai hoặc thiếu
ở những chỗ chưa có ảnh trang để đối chiếu; các chỗ này đã ghi trong notes. CPO_26 chưa có bộ dóng tay để chấm. CER chữ
Hán CPO_20 là 10,9%. CPO_17 chỉ có dịch âm. Sau nhận xét của người kiểm (03/12), đã sửa tận gốc dòng đầu
bài (nhan đề, tiểu đề, lời chào, tên tác giả) cho hai phía nhất quán, tách chùm thơ có tiểu đề, loại bính âm Qwen bịa;
quét toàn bộ còn 31 hàng nghi lệch đầu bài/nhan đề (trước 55), chi tiết trong `reports/review_ta_20261203.md`.

**Hướng phát triển:** bộ dóng tay ở nửa sau mỗi sách và cho CPO_26 để đánh giá khách quan; giao diện hiệu đính OCR và dóng
hàng; bỏ phiếu giữa nhiều engine OCR; bổ sung dịch nghĩa/dịch thơ (bản diễn Nôm) cho CPO_17; khắc phục thiên lệch độ dài của aligner với bản dịch
thoáng (hiện xử lý bằng neo có lý do).
