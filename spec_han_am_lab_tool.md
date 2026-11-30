# Spec: dóng chữ Hán ↔ âm tiết (dịch âm) bằng tool của Lab (SN-QN-alignment)

> **ĐIỀU KIỆN BẮT ĐẦU — đọc trước tiên.**
> Chỉ bắt đầu task này sau khi MỌI task hiện tại đã xong hẳn: (1) 3 lỗi pipeline (tách câu Hán theo dòng, `length` aligner không raise khi một phía rỗng, OCR không bị chặn vì cache `raw/*.json`), (2) lần chạy end-to-end KHÔNG `--force` trên scratchpad đã báo số liệu trước/sau, (3) test đã qua. Nếu bất kỳ cái nào chưa xong hoặc còn shell đang chạy, dừng và báo lại, không làm task này.
> Làm việc trên bản sao trong scratchpad trước; chỉ ghi vào `data/` thật khi các tiêu chí nghiệm thu bên dưới đã đạt và người dùng đồng ý. Chưa commit nếu chưa được yêu cầu. Không đọc, không in `.env`.

## 1. Mục tiêu
Theo hướng dẫn đồ án: tài liệu dịch âm (Hán–Âm HV) phải dóng bằng Levenshtein của Lab, tức repo `SN-QN-alignment` cùng hai từ điển. Công cụ này chỉ dóng từng chữ Hán với từng âm tiết trong MỘT cặp câu đã ghép sẵn. Nó không đọc ảnh, không OCR, không dịch nghĩa, không tách câu.

Pipeline mới cho cặp `han-am`:
```
05_cleaning/han.xml + am.xml
  -> (đã có) 06_alignment/han-am.xml   # ghép cặp câu bằng aligner 'levenshtein' (từ điển Unihan)
  -> [MỚI] xuất CSV: ID, HanNom, DichAm, Fallback
  -> [MỚI] chạy align_texts.py của Lab bằng config YAML sinh tự động
  -> [MỚI] đọc kết quả, hợp nhất, báo cáo chất lượng, đóng gói bàn giao
```
Aligner `levenshtein` của repo (Unihan) chỉ dùng để GHÉP CẶP CÂU. Kết quả dóng chữ cuối cùng của phần dịch âm là của tool Lab.

## 2. Tài nguyên (do người dùng chuẩn bị, agent KHÔNG tự tải)
Vị trí cố định trong repo:
```
third_party/SN-QN-alignment/            # giải nén từ SN-QN-alignment-main.zip, giữ nguyên code, KHÔNG sửa align_texts.py
  align_texts.py, requirements.txt, configs/, data/sample-data.csv
  dict/QuocNgu_SinoNom_TongHop3.csv     # từ dict.zip, tên đúng như config
  dict/SinoNom_Similar_Dic_v2.csv       # từ dict.zip
```
- Nếu thiếu thư mục hoặc thiếu 1 trong 2 file CSV: dừng, báo rõ file nào thiếu và đặt ở đâu. Không tự tạo, không tải từ mạng.
- Thêm `third_party/SN-QN-alignment/dict/` và `outputs/` vào `.gitignore` (dict ~5 MB, chưa rõ giấy phép phân phối). Ghi nguồn và cách lấy dict vào `docs/han_am_lab_tool.md`.
- Môi trường: tool cần `pandas`, `numpy`, `PyYAML`, `XlsxWriter`. Kiểm tra có sẵn trong môi trường `my_nlp`; nếu thiếu, đề xuất thêm vào `requirements.txt` của repo (không cài đè thư viện đang chạy ổn). Python ≥ 3.10.

## 3. Hành vi của tool Lab (đã kiểm chứng bằng chạy mẫu: 139 ký tự, khớp 96,4%)
- Chạy: `python align_texts.py <config.yaml>`.
- Đường dẫn trong config được hiểu theo thư mục cha của repo tool, nên mẫu `SinoNom-alignment/data/...` dễ báo `Input file not found`. QUY ƯỚC BẮT BUỘC: config sinh tự động dùng ĐƯỜNG DẪN TUYỆT ĐỐI cho `input_file`, `translation_dict`, `similarity_dict`, `output.directory`.
- Khóa config cần dùng (giữ nguyên tên khóa, các khóa khác để mặc định như `configs/alignment_configs/sample-config.yaml`):
  `dataset.input_file`, `dataset.columns.{encoding: utf-8-sig, sinonom_column: HanNom, quocngu_column: DichAm, fallback_column: Fallback|null, id_column: ID}`,
  `dictionary.{translation_dict, similarity_dict, encoding: utf-8-sig}`, `alignment.damaged_tokens: ["[MASK]"]`, `alignment.costs`, `output.{directory, filename, statistics_filename}`, `quick_test: false`.
- Output sinh ra cùng stem: `<filename>.tsv`, `.xlsx`, `_color.xlsx`, và `statistic.json`.
- Ý nghĩa: ký tự `_` đánh dấu vị trí thiếu (thiếu chữ Hán so với số âm tiết, hoặc ngược lại). Màu trong `_color.xlsx`: đen = khớp từ điển; đỏ = không khớp hoặc có `_`; xanh lá = thay bằng Fallback; xanh dương = thay bằng chữ tương tự trong từ điển.
- `statistic.json` có `definitions`, `summary` (tổng dòng, dòng xử lý/bỏ qua, số vị trí, số lỗi, số lần fallback/similarity, `match_rate`, `mismatch_rate`) và `rows` (theo từng dòng, có `row_index`, `ID`). Các chỉ số chính: `primary_match_count`, `fallback_count`, `similarity_count`, `hannom_error_count`, `fallback_error_count`.

## 4. Input CSV (module mới `src/alignment/lab_han_am.py`, hàm thuần dễ test)
Đọc `06_alignment/han-am.xml` (mỗi bead có `src_text`, `tgt_text`, `src_ids`, `tgt_ids`, `document_id`, `kind`, `score`, `flags`, `pages`). Sinh `06_alignment/lab/han-am_input.csv` (utf-8-sig), các cột: `ID,HanNom,DichAm,Fallback,Bbox`.
- Mỗi dòng CSV = một bead có cả hai phía. ID = id của bead (ví dụ `CPO_19.han-am.00012`), duy nhất, ổn định.
- Bead `unaligned` (một phía rỗng) KHÔNG đưa vào CSV; đếm và ghi vào báo cáo.
- `HanNom` là chuỗi liền, KHÔNG phải mảng ký tự. Bỏ khoảng trắng và mọi dấu câu không tham gia đối sánh: Hán `，。、；：！？「」『』（）《》〈〉·`, Latin `, . ! ? ; : " ' ( ) [ ]` và dấu gạch ngang. KHÔNG xoá `[MASK]`.
- `DichAm`: các âm tiết cách nhau đúng một dấu cách, bỏ dấu câu, giữ nguyên chữ có dấu (NFC), giữ số/viết tắt như nguồn (không tự "sửa" bản phiên âm).
- Chuẩn hoá giản→phồn bằng OpenCC (đã có trong `requirements.txt`) CHỈ trên cột `HanNom` đưa cho tool; từ điển của Lab dựa trên chữ Hán/Nôm phồn thể. Lưu cặp (text gốc, text đã chuẩn hoá, danh sách ký tự bị đổi) vào `han-am_input_original.csv` để truy vết và hoàn nguyên; không bao giờ ghi đè text gốc ở `05_cleaning`.
- `Fallback`: để trống/`null` trong config (không có nguồn Hán dự phòng). Nếu sau này có bản Hán thứ hai thì sẽ bổ sung, ngoài phạm vi task này.
- Bead dạng 1-n/n-1/n-m: nối các câu theo thứ tự (Hán nối liền; âm nối bằng một dấu cách). Cảnh báo (không dừng) nếu số chữ Hán và số âm tiết lệch nhiều (> 20%), vì đó thường là lỗi ghép cặp ở bước trước.
- Giới hạn và tiền kiểm: nếu số bead `unaligned` > 30% tổng bead han-am, hoặc `han-am.xml` rỗng, dừng và báo (nguyên nhân gần như chắc chắn là tách câu Hán sai ở bước trước, đừng cố chạy tiếp).

## 5. Chạy tool
- Sinh `06_alignment/lab/han-am_config.yaml` từ mẫu của Lab, đường dẫn tuyệt đối, `output.directory = <work>/06_alignment/lab/out`, `filename = <MA_TAC_PHAM>_parallel.tsv`.
- Gọi bằng `subprocess` với Python hiện tại (`sys.executable`), `cwd` = thư mục tool, bắt stdout/stderr vào log, kiểm tra exit code và sự tồn tại đủ 4 file output. KHÔNG sửa code của tool; nếu cần vá, báo cho người dùng.
- CLI mới: `python -m src.alignment.lab_han_am --work-id CPO_19 [--data-root data] [--tool-dir third_party/SN-QN-alignment] [--quick N] [--force]`. `--quick N` chỉ xử lý N dòng đầu (dùng `quick_test`/`test_limit`). Có `--dry-run` chỉ sinh CSV + config rồi in lệnh.
- Tôn trọng cơ chế cache/dependency hiện có (`deps.check_fresh`): input CSV không đổi và output đã có thì bỏ qua; `--force` để chạy lại.

## 6. Hậu xử lý và báo cáo chất lượng
1. Đọc `statistic.json`; gộp vào `02_extraction/metadata.json` (`layers["han-am_lab_alignment"]`: đường dẫn output, phiên bản/commit hoặc hash `align_texts.py`, hash hai từ điển, `summary`).
2. Tạo `06_alignment/lab/han-am_review.xlsx`: mọi dòng có `_` hoặc `mismatch`, kèm text gốc, trang (`pages`), `score` của bead và `src_ids`/`tgt_ids`, sắp xếp theo `mismatch_rate` giảm dần. Đây là danh sách cho người rà soát.
3. Cảnh báo (log + báo cáo): `mismatch_rate` toàn tài liệu > 10%; dòng có > 30% vị trí lỗi; dòng bị tool bỏ qua; số dòng đưa vào ≠ số dòng tool xử lý.
4. Gợi ý sửa lỗi OCR: từ `statistic.json` và `_color.xlsx`, lập `06_alignment/lab/han-am_ocr_suggestions.xlsx` gồm mọi vị trí tool thay bằng chữ tương tự (xanh dương) hoặc Fallback (xanh lá): ID dòng, chỉ số ký tự, chữ OCR, chữ đề xuất, âm tương ứng, trang, `src_ids`. TUYỆT ĐỐI không tự ghi đè `han.xml` hay `05_cleaning`; đây chỉ là danh sách để người rà soát quyết định, vì chữ Hán cùng âm có thể khác nghĩa.
5. Tạo mẫu `notes.xlsx` (cột: tên tác phẩm, câu Hán, câu Việt, lỗi, chỉnh sửa) chỉ khi có bead nghi bản dịch khác bản Hán; ghi ĐỀ XUẤT, không bao giờ sửa nội dung bản dịch.

## 7. Bàn giao (không ghi đè export Hán–Việt hiện có)
Sao chép kết quả của tool vào `07_export/han-am/`:
`<MA_TAC_PHAM>_parallel.tsv`, `<MA_TAC_PHAM>_parallel.xlsx` (sheet `DONG_HANG`, cột tối thiểu `HanNom`, `DichAm`), `<MA_TAC_PHAM>_parallel_color.xlsx`, `statistic.json`, cùng `han-am_review.xlsx`. TSV phải giữ đúng một TAB giữa các cột, một cặp mỗi dòng vật lý; `.tsv` và `.xlsx` phải cùng nội dung. Không đụng vào `07_export/*_parallel.tsv/xlsx` của cặp Hán–Việt đang có. (Quyết định chưa chắc: file nộp cuối cho dịch âm là output này hay gộp vào file chung; ghi câu hỏi này vào báo cáo cho người dùng, không tự quyết.)

## 8. Kiểm thử và nghiệm thu
- Unit test (không cần tool thật): làm sạch dấu câu, chuẩn hoá giản→phồn có hoàn nguyên, `[MASK]` được giữ, bead `unaligned` bị loại, ID duy nhất, ghép bead n-m, sinh config đường dẫn tuyệt đối.
- Regression với dữ liệu mẫu của chính repo Lab (`data/sample-data.csv`): chạy qua wrapper phải cho cùng kết quả khi chạy tay: 139 ký tự, 134 khớp, match_rate 96,40%, mismatch_rate 3,60%.
- End-to-end trên bản sao scratchpad của CPO_18, CPO_19, CPO_20 (10 trang đầu mỗi work): báo bảng gồm số bead han-am, số bead đưa vào CSV, số `unaligned`, số vị trí căn chỉnh, `match_rate`, `mismatch_rate`, số dòng cần rà soát. Báo rõ work nào không đạt tiền kiểm ở mục 4 và vì sao.
- Chạy lại `--dry-run` của pipeline cho cả ba config: không đổi so với trước task.
- Cập nhật `CLAUDE.md` (lệnh mới, vị trí tool/dict, quy ước đường dẫn tuyệt đối) và tạo `docs/han_am_lab_tool.md`.

## 9. GIAI ĐOẠN 2 — nâng aligner `levenshtein` của repo theo hướng của Lab
Chỉ làm sau khi giai đoạn 1 (mục 1–8) đã nghiệm thu. Mục đích: bước ghép cặp câu Hán–Âm chính xác hơn, vì từ điển Unihan thiếu chữ biến thể và chữ Nôm, còn từ điển của Lab phủ rộng hơn và có thêm tập chữ tương tự hình dáng để chịu lỗi OCR.

Thay đổi trong `src/alignment/aligners.py` (class `LevenshteinAligner`, không phá API cũ):
- Thêm tuỳ chọn `lab_translation_dict` (đường dẫn `QuocNgu_SinoNom_TongHop3.csv`, utf-8-sig, cột `QuocNgu`,`SinoNom`) và `lab_similarity_dict` (`SinoNom_Similar_Dic_v2.csv`, cột `Input Character`, `Top 20 Similar Characters`; cột sau là chuỗi danh sách kiểu Python, parse bằng `ast.literal_eval`, bắt lỗi từng dòng).
- Đảo `TongHop3` thành `chữ -> tập âm` (NFC, lowercase) để dùng cùng giao diện với `load_reading_dict`. Gộp với từ điển Unihan nếu có `reading_dict` (hợp của hai tập âm), để không mất phủ cũ.
- Chi phí thay thế trong `sub(ch, syl)`: âm đúng 0; âm đúng khi bỏ dấu `bare_cost`; chưa khớp nhưng có chữ trong tập tương tự của `ch` mà âm của chữ đó chứa `syl` -> `similar_cost` (mặc định 0.2, có thể chỉnh); còn lại như cũ. Thêm `similar_cost` vào `options`.
- Log độ phủ từ điển (đã có) tách riêng: Unihan, Lab, hợp của hai.
- Giữ nguyên ngưỡng cảnh báo phủ < 90%. Cho phép chạy không có `reading_dict` nếu có `lab_translation_dict`.
- Không thay đổi hành vi mặc định khi không truyền tuỳ chọn mới; thêm test với từ điển nhỏ giả lập, và test hồi quy: kết quả với từ điển Unihan-only phải y như trước.

Đánh giá (báo cáo, không tự đổi mặc định): chạy `han-am` trên 10 trang đầu của CPO_18/19/20 với ba cấu hình (Unihan, Lab, hợp) và so sánh số bead `unaligned`, số bead `low_score`, điểm trung bình, và `match_rate` sau khi qua tool Lab ở mục 5. Đề xuất cấu hình tốt nhất kèm số liệu; người dùng quyết định.

Ghi chú: giai đoạn này chỉ cải thiện bước GHÉP CẶP. Bản nộp dịch âm vẫn là output của tool Lab (mục 5–7), vì hướng dẫn đồ án yêu cầu dùng code của Lab. Không sao chép code của tool Lab vào repo; chỉ dùng từ điển và ý tưởng (tập giao S1 ∩ S2). Nếu nhóm muốn thay hẳn tool Lab bằng cài đặt riêng thì cần hỏi thầy trước, không tự làm.

## 10. Ngoài phạm vi
Không làm dịch nghĩa/dịch thơ (dùng API CLC ở task riêng). Không OCR lại. Không tự chỉnh bản phiên âm hay bản dịch. Không sửa code của tool Lab.

## 11. Báo cáo khi xong
Danh sách file thêm/sửa, lệnh chạy, bảng kết quả mục 8 (và bảng so sánh ba cấu hình ở mục 9 nếu đã làm giai đoạn 2), các cảnh báo chất lượng, và mọi chỗ bạn quyết định khác với spec này (kèm lý do).
