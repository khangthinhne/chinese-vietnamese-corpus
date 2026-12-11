# Trạng thái dự án (cập nhật 2026-12-05)

Đọc file này đầu mỗi phiên làm việc mới. Chi tiết nằm trong các báo cáo ở `reports/`.

## Nhánh và commit
- **Quy ước commit (người dùng, 2026-11-29):** được commit KHÔNG cần chờ duyệt; vẫn KHÔNG push nếu người dùng không yêu
  cầu. Commit gần nhất xem `git log`.
- Nhánh hiện tại: `fix/clean-full`. `origin/main` ở `63e46d0` (xử lý duyệt 1-0, đã push theo yêu cầu). Sau đó chưa
  push: `0e3b06c`, `955de4a`, `2de9568` (han-tho đợt 1-3) và commit kiểm tra xuất file nộp (2026-11-29).
- Trước đó:
  - `a00a0ae`: chạy bertalign trên `data/`, có 3 co-author (Minh Quan, Tien Dat, Yen Nhi);
  - `95c0800`: aligner bertalign, eval theo `eval/gold/`, config han-nghia;
  - `5d49ba6`: người dùng commit dữ liệu sau khi chạy lại pipeline;
  - `8f7f048`: bật cờ clean/segmentation và các ghi đè;
  - `d4ebc58`: vòng clean trên dữ liệu đầy đủ.
- `data/` đã được commit đến `5d49ba6`, gồm cả 16 trang OCR lại.
- `47fcc60` (2026-11-28 01:32): người dùng merge `origin/main` vào nhánh này. Merge mang về các file dóng tay
  `assignment_submission/align50/` và commit `dc05a52` (dóng CPO_19 tr.14–63, sửa `data/CPO_19/07_export/` và
  `05_cleaning/validation_report.json`).
- 69 TXT `ocr_raw_text` (mục 10.5 của báo cáo audit segmentation) đã bị xoá trong commit `5d49ba6`. Không còn thay
  đổi nào đang chờ trong `git status data/`.

## CER / WER và báo cáo (2026-11-30)
- `scripts/eval_ocr_cer.py` -> `reports/ocr_cer_20261130.json`: so văn bản sau OCR + làm sạch với bản hiệu đính tay của
  bộ dóng tay (50 trang/tác phẩm CPO_18–20). Hán CER 6,8%; Việt CER 4,0% / WER 7,8% (chỉ câu khớp chuẩn: Hán 5,0%,
  Việt 2,0% / 5,6%). Đã đưa vào báo cáo mục 5 (vẫn 4 trang). Không khai báo dùng AI (người dùng: không yêu cầu).

## Rà soát cuối và xuất file nộp, 2026-12-06 (nhánh `fix/review-ta`, báo cáo `reports/final_check/README.md`)
- **Ground truth là bản nhóm sửa tay XLSX CPO_19/20 (commit `927cbaf`),** đã chụp thành `07_export/manual/<W>_parallel.tsv`.
  Sửa thêm bằng `reports/final_check/edits.tsv` (118 thao tác: 44 nguồn `nhom`, 7 nguồn `selfcheck` = phần nhóm sửa tay trong XLSX
  ngày 2026-12-06, đã chép thành thao tác), áp bằng
  `python scripts/apply_review_edits.py --stage final --work-id CPO_18,CPO_19,CPO_20`. Tầng `review` (mặc định) từ chối
  ghi khi đã có `manual/`, vì sẽ xoá mất phần nhóm sửa tay. Nhóm sửa tay tiếp trong XLSX thì chép thành thao tác `nhom`
  (số dòng theo `manual/`) rồi so từng ô với file của nhóm, như đã làm ngày 2026-12-06.
- **Xuất:** `python scripts/export_final.py` tạo `dist/final_<ngày>/04_dong_hang/` (CPO_17–20 và CPO_26: nhóm xác nhận
  2026-12-06 là nộp CPO_26) và `notes.xlsx`, rồi kiểm tra. Số hàng: CPO_17 477, CPO_18 1072, CPO_19 3031, CPO_20 1533,
  CPO_26 1958; tổng 8071. Bản mới nhất: `dist/final_20261212/`, có `TU_KIEM_TRA/`. `export_final.py` dừng nếu thư mục đích có file đang mở trong Excel/WPS.
- **`docs/notes.tsv` đổi sang 5 cột theo đề** (Tên tác phẩm | Câu Hán | Câu Việt | Lỗi | Chỉnh sửa). Cột Lỗi mở đầu bằng
  nhãn OMISSION/ADDITION/MISSING; số hàng theo file nộp. Hiện có 143 dòng (10 dòng cuối: đối chiếu nguồn 2026-12-12).
- **Kiểm tay toàn bộ file nộp (2026-12-07/09):** `scripts/review_split_final.py` chia CPO_18–20 thành
  `reports/review_final/{1_Dat,2_Quan,3_Nhi}.xlsx`; 3 thành viên chấm (commit trên `main`, 389 hàng SAI / 5636). Đề xuất
  chuyển thành `reports/review_final/edits.tsv` (424 thao tác), áp bằng tầng mới
  `python scripts/apply_review_edits.py --stage handcheck --work-id CPO_18,CPO_19,CPO_20`: gốc
  `07_export/handcheck/<W>_parallel.tsv` (file nộp sau tầng final), dòng = cột «Hàng (file nộp)». Khi đã có `handcheck/`,
  tầng final từ chối ghi. Không áp 眞→真, 鉢→缽 (ảnh in dị thể). Hàng 233/319 CPO_18: ảnh tr.308/313 cho thấy chữ
  儔/曲 in lệch sang lề trang bên (lỗi OCR, không phải lỗi nguồn) → đã thêm. **Vẫn không thêm chữ Hán khi chỉ có căn cứ
  là âm.** Rà soát cuối (2026-12-09, thêm 433 thao tác cuối `edits.tsv`, tổng 857): chữ giản thể còn sót → phồn thể theo dạng chữ từng tác phẩm (爲 CPO_18/19, 為 CPO_20; không đổi dị thể nét in 内 黄 户 别 吕...); chữ chỉ được đổi khi âm khớp (từ điển Lab) hoặc đã xem ảnh dòng; 58 chữ lệch âm là OCR đọc sai chữ khác → sửa theo ảnh; 11 chữ ảnh mờ giữ nguyên (CPO_19 2665 轨; CPO_20 143 橱, 210 阴, 219 胫, 275 岗, 419 恺, 607 壶, 789 箫箫, 1310 鹈, 1441 难). Thêm: 3 ô Việt mất dấu (CPO_19 258 thơ, 2162 âm; CPO_20 1053 âm), số chú thích/ngoặc thừa; CPO_20 963, 1152, 1153 đã sửa Hán theo ảnh. Còn ngỏ: CPO_19 626 sách in 枢, file ghi 柩 (chưa đổi). Đối chiếu nguồn 2026-12-12 (9 thao tác cuối `edits.tsv`): CPO_20 939–941, 854–855, 1231–1232, 1029–1030 chuyển câu nghĩa về đúng hàng; 940 Hán ——→一 (ảnh tr.319 PDF); 1361 âm bỏ câu OCR sinh thêm «Cô ố vi tân tâm» (ảnh tr.752 PDF); CPO_19 279 xoá câu nghĩa lặp, 678 xoá nguyên chú lọt vào nghĩa. Không sửa: CPO_20 1046 (nguồn không có âm), CPO_19 1971 (sách in 哉), CPO_17 điệp khúc.
- **Tự kiểm tra** (`scripts/self_check_final.py`, `reports/self_check_final/`): 100 hàng mỗi tác phẩm rải đều. Tỉ lệ lỗi
  từng cột từ 0% đến 7%; đã sửa các lỗi trong mẫu (thao tác nguồn `selfcheck`).

## Áp kết quả review toàn bộ, 2026-12-05 (nhánh `fix/review-ta`, báo cáo `reports/review_full/apply_20261205.md`)
- Ghi chú review của 3 thành viên (`reports/review_full/*.xlsx`) đã được kiểm tra và chuyển thành
  `reports/review_full/edits.tsv`, gồm 2146 thao tác (kể cả 89 thao tác rà soát tự động sau đó, có CPO_26) và 165 sửa OCR của Quân bị loại kèm lý do. Script áp là
  `scripts/apply_review_edits.py`. File nộp `07_export/<W>_parallel.{tsv,xlsx}` của CPO_18/19/20 là bản ĐÃ ÁP; bản pipeline
  gốc nằm ở `07_export/pipeline/`. Số hàng: CPO_18 1072, CPO_19 3022, CPO_20 1522; tổng file nộp 8051.
- **Chạy lại `export --pair han-viet` sẽ ghi đè file nộp.** Sau đó phải chép bản mới vào `07_export/pipeline/` rồi chạy
  lại `apply_review_edits.py`.
- Chỗ nguồn tự thiếu (sách in hoặc bản quét): không tự bịa; chữ Hán khuyết đánh `[MASK]`; ghi vào `docs/notes.tsv`.

## Sửa theo nhận xét người kiểm (TA), 2026-12-03 (nhánh `fix/review-ta`, báo cáo `reports/review_ta_20261203.md`)
- TA chấm 14 hàng/work: CPO_19 lỗi 5, CPO_20 lỗi 6 (> 30%). Đã sửa tận gốc 3 chỗ TA chỉ (CPO_18 dòng 73-75, CPO_19
  1131-1132, CPO_20 121-124) và quét lỗi cùng loại trên toàn bộ (`scripts/scan_row_errors.py`: 55 -> 31 hàng gắn cờ).
- Nguyên nhân chung: dòng đầu bài (nhan đề, tiểu đề đánh số, lời chào, tác giả) xử lý khác nhau hai phía + lỗi OCR ở chỗ
  chuyển lớp. Sửa ở `cleaning/metadata.py`, `segmentation/layers.py` (tách chùm thơ, nhan đề âm khớp âm đọc, gỡ nhan
  đề/tiểu sử bài kế ở cuối lớp, `title_next` chỉ mở nghĩa khi phần âm khớp âm đọc), `segmentation/sentences.py`, `ocr/
  script_filter.py` (bính âm Qwen bịa), `ocr/build_layers.py` (lỗi có sẵn: sửa tay dòng Hán không tới segmentation).
- **Neo dóng** `configs/anchors/<W>_han-nghia.tsv` (`--opt anchors=...`, ràng buộc cứng trong DP, có lý do): dùng cho
  CPO_18.005. Sửa tay OCR mới: CPO_18 `han.P0234.S006` (dòng mất `賾。`), CPO_19 `vie.P0112.S012-014` (Qwen bịa).
- Export ghi TSV THÔ (không quoting); export_check so TSV đọc thô với XLSX (trước lệch 335/198/88 ô, nay 0).
- Đã xuất lại `07_export` cả 5 work (CPO_17 chỉ dựng lại TSV, CPO_26 xuất lại): **8.079 hàng** (trước 8.101), 14.661
  ô. Bộ chuẩn: han-nghia 0,922 / 0,936, han-tho 0,960 / 0,951. 3 cổng kiểm toán đạt. Tool Lab chạy lại 03/12
  (match_rate 0,910 / 0,935 / 0,882), có `dich_am_lab` cho cả CPO_18.
- Gói nộp: tên file ASCII, mọi work cùng `01_nguon/02_ocr_tho/03_text_sach/04_dong_hang`, `notes.xlsx` (từ
  `docs/notes.tsv`), `TU_KIEM_TRA/v2/` = `reports/self_check_v2/<W>.xlsx` (50 hàng/work, chấm THEO HÀNG, người kiểm
  khác người làm; **nhóm chưa chấm**).
- Thử không tách câu nghĩa ở `;`: tụt còn ~7.579 hàng, đã bỏ.

## Quyết định đã chốt
- **Định dạng nộp:** một file 4 cột `Hán | Dịch âm | Dịch nghĩa | Dịch thơ` cho mỗi tác phẩm, xuất bằng
  `python -m src.alignment.export --pair han-viet`. File `.tsv` và `.xlsx` phải giống hệt nhau, sheet `DONG_HANG`.
  Text sạch nằm trong `data/<W>/05_cleaning/text/`; khi đóng gói thì chép sang `<MA_DE_TAI>_<W>/03_text_sach/`.
- **Phạm vi trang** (`common.pages` = `ocr.streams.pages`; trang loại trong `clean.common.excluded_pages`):

  | Work | Phạm vi | Loại khi clean | Phụ trách OCR |
  |---|---|---|---|
  | CPO_18 | 205–544, trừ 29 trang ảnh chụp thủ bản | 261-281, 306-307, 327-329, 335, 361-362 | tv1 |
  | CPO_19 | 5–833 | 5–13 (lời giới thiệu), 258–266 (toàn tiếng Việt) | tv2 làm 5–623, tv3 làm 624–833 |
  | CPO_20 | 5–320 và 622–806 | 321–621 (không có bản Hán) | tv4 (người dùng) |

  Chi tiết phân công: `docs/ocr_assignment.md`.
- **Tách lớp:** `segmentation.ocr_streams = "han_vie"` cho cả 3 work. han.xml đến từ paddlevl, vie.xml từ Qwen.
- **Tách câu âm theo cách tách câu Hán:** `sentence.am_follow_han_split = true` cho cả 3 work.
- **`segmentation.am_detection`:**
  - CPO_20: `enabled = true`, ngưỡng 0,35. Bộ nhận diện chuyển phần âm mở ngầm của 12 bài văn xuôi chỉ có dịch nghĩa sang lớp nghĩa.
  - `split_lines = true` cho cả 3 work. CPO_18 và CPO_19 không bật `enabled`.
- **`segmentation.note_entry_ends = ["am","nghia","tho"]`:** chỉ CPO_20.
- **Cờ clean bật cho cả 3 work:** `stream_running_headers`, `stream_note_markers`, `am_markers_extended`,
  `capture_source_lines`, `footnotes.note_entry_markers`. CPO_19 bật thêm `footnotes.note_entries`.
  Segmentation bật thêm `verse_tho_split`.
- **Ghi đè theo bài** (`segmentation.document_overrides`, khoá theo trang bắt đầu, có lý do):
  - CPO_18 .012, .013 (bản dọc của văn bia), .028: loại khỏi lớp dóng;
  - CPO_18 tr.358, tr.359: `continue` (chữ Hán trích trong khảo dị không mở tài liệu mới; thay `notes` .015 cũ);
  - CPO_20 .053 tr.123–134 (văn Nôm, không có chữ Hán đối ứng): loại khỏi lớp dóng.
- **Quy ước chung:**
  - raw OCR chỉ được nối thêm, không sửa;
  - không commit `.env`, `third_party/`, từ điển Lab;
  - không chạy hai mô hình GPU cùng lúc;
  - commit không cần duyệt (người dùng cho phép 2026-11-29); không push nếu không được yêu cầu.

## Kết quả mới nhất (dữ liệu thật, `reports/audit_CPO_*.json`)
Cả 3 work đạt cổng 1–3 (`scripts/audit_segmentation.py`):

| Work | Hán–âm ±10% | Bead han-am hợp lệ | Ghi chú |
|---|---|---|---|
| CPO_18 | 0,877 | 1096 | Trừ tr.402, 523, 528 |
| CPO_19 | 0,874 | 3519 | |
| CPO_20 | 0,865 | 2058 | |

## Tên gói nộp và file dóng hàng (người dùng chốt 2026-11-29)
- Mã đề tài `CV06`; thư mục mỗi tác phẩm `CV06_CPO_xx`; zip `CV06_<MSSV nhóm trưởng>_<MSSV thành viên>.zip`; file dóng hàng `CPO_xx_parallel.tsv/.xlsx`.
- `python scripts/package_submission.py` dựng thư mục `submission/` (gitignore, có PDF > 100 MB) và
  `dist/CV6_submission_<ngày>.zip`. CPO_18–20: `01_nguon/` PDF gốc, `02_ocr_tho/han, viet/` từ
  `03_ocr/ocr_raw_text`, `03_text_sach/` từ `05_cleaning/text`, `04_dong_hang/` từ `07_export`. CPO_17 (web, không
  OCR): `01_nguon/han/han.html`, `01_nguon/viet/viet.html`, `02_text_sach/`, `03_dong_hang/`.
- **Chờ người dùng:** `data/CPO_17/01_sources/viet.html` (chưa có trong repo); có rồi thì chạy lại script đóng gói.
- `common.work_title` trong config giữ tên đầy đủ của tác phẩm; `common.package_dir` = `CV6_CPO_xx`.

## CPO_26 và báo cáo theo nhóm (2026-11-29)
- CPO_26: Cựu Đường thư 卷十一·本紀第十一 代宗, 卷十二·本紀第十二 德宗上; TXT Hán–Việt đã dóng theo đoạn ở
  `data/CPO_26/01_source/`. Nạp bằng `scripts/ingest_parallel_text.py`, dóng Hán–nghĩa bertalign bge-m3 (không cầu
  nối âm), xuất `CPO_26_parallel` 1.958 hàng. Nguồn/người dịch chưa ghi: `[CẦN BỔ SUNG]` trong báo cáo.
- Tổng nhóm: 8.101 hàng (đạt 8.000 khi đếm theo hàng), 14.675 ô dịch có nội dung.
- Báo cáo viết theo nhóm (không chia theo thành viên); gói `submission/` có `CV6_CPO_26`
  (01_nguon/han, viet TXT; 02_text_sach; 03_dong_hang); zip `dist/CV6_submission_20261129.zip` 187,8 MB.

## Báo cáo và gói nộp (2026-11-29)
- Báo cáo: nguồn `docs/report/BAO_CAO.md`, dựng `python scripts/build_report.py` (Word COM) -> `dist/report/BAO_CAO.pdf`
  (4 trang) + `.docx`. Số liệu: `reports/report_stats.json` (`scripts/collect_report_stats.py --eval`); đối chiếu nguồn:
  `reports/report_sources.md` (không đưa vào gói).
- Gói: `python scripts/package_submission.py` -> `dist/HanViet_submission_<ngày>.zip` (187,2 MB, kèm PDF gốc), tự kiểm
  tra sau giải nén. Text sạch `05_cleaning/text` đã sinh lại theo dữ liệu cuối (có cả CPO_17).
- Còn `[CẦN BỔ SUNG]` trong báo cáo: họ tên tv1–tv4, họ tên đầy đủ Đạt, ngày crawl CPO_17, khai báo dùng trợ lý AI,
  tỉ lệ lỗi tự kiểm tra (thành viên chưa điền).

## ĐÃ XUẤT BẢN NỘP (2026-11-29, tag git `nop-20261129`; báo cáo `reports/export_check_20261129.md` mục 4)
- `data/<W>/07_export/<W>_parallel.tsv` + `.xlsx` (4 cột, sheet DONG_HANG) cho CPO_17, CPO_18, CPO_19, CPO_20;
  `<W>_parallel_orphans.tsv` cho CPO_18-20. Commit xuất bản: `git rev-parse nop-20261129` (chưa push).
- CPO_17 là file người dùng cung cấp (đã có trong repo từ `778de23`), chỉ có cột Dịch âm; TSV sinh lại từ DONG_HANG.
- File xuất cũ dóng bằng `length` (`old_length_20261126/`) đã xoá khi dọn repo 2026-11-30; xem lại qua git history.
- **Không hỏi thầy nữa** (người dùng chốt 2026-11-30): giữ định dạng 4 cột hiện tại. Nếu sau này cần đổi: sửa `src/alignment/rows.py` /
  `src/alignment/export.py` rồi chỉ cần chạy lại `python -m src.alignment.export --pair han-viet --work-id <W> --force`
  (CPO_17 chỉ cần `scripts/export_check.py --make-tsv`), không phải chạy lại OCR/segmentation/dóng.
- Phần phát triển (lớp nghĩa/thơ còn tồn, CPO_20 văn xuôi không có âm, ...) để sau.

## Task trước: kiểm tra trước khi xuất file nộp (2026-11-29, báo cáo `reports/export_check_20261129.md`)
- Quy tắc hàng của `export --pair han-viet` đã sửa: mỗi hàng là đoạn Hán nhỏ nhất chứa trọn mọi bead của cả ba cặp
  (`src/alignment/rows.py`); trước đây mỗi câu Hán một hàng và câu Việt của bead nhiều câu Hán bị chép lặp.
- Chạy thử trên bản sao: CPO_18 1081 hàng, CPO_19 3041, CPO_20 1544; không câu Việt nào ở 2 hàng; không hàng ô Hán
  trống; TSV = XLSX. Số liệu theo thành viên trong báo cáo.
- Bảng tự kiểm tra `reports/self_check/<W>_self_check.xlsx` (100 hàng/work, 25 hàng mỗi thành viên, seed 20261129).
- `data/<W>/07_export` thật chưa xuất lại.

## Task trước: han-tho đợt 3 (2026-11-29, báo cáo `reports/han_tho_20261129.md` mục 9)
- Chú thích không số không cắt khối thơ: CPO_20.193 thơ 3 -> 13 dòng; quét cả 3 work chỉ bài này đổi.
- CPO_18: xoá 5 dòng công thức OCR tr.360 (corrections), override `notes` (tiêu đề/lời giới thiệu bài IX khỏi lớp thơ),
  action mới `verse_lines` (tách lời dẫn khỏi câu thơ Hán .014, .015): 8 cặp thơ đều đúng 1-1.
- Aligner `tho`: trần dòng mỗi bead theo bài (CPO_20.164 thơ lẻ 20 -> 10; CPO_20 58 -> 42); đảo câu chỉ xét dòng kề
  (CPO_19 .128, .139 trả về 1-1 sau khi xem ảnh); 8 bead `reordered` còn lại.
- Xuất 4 cột: dòng dịch lẻ 0-1 bỏ nếu là rác (55 dòng, liệt kê trong báo cáo) hoặc gộp vào bead kề
  (`src/alignment/orphans.py`); không còn hàng ô Hán trống. Chưa xuất lại `07_export` thật.
- Gold không đổi: han-tho strict 0,957, han-nghia 0,918; 3 cổng audit đạt; 546 test qua.

## Task trước: bộ dóng han-tho (2026-11-29, báo cáo `reports/han_tho_20261129.md`)
- Aligner `tho` (`src/alignment/tho.py`): số dòng bằng nhau thì 1-1 theo vị trí (cờ `positional`, cầu nối âm từng cặp,
  dòng bị người dịch đảo câu gộp thành bead k-k cờ `reordered`), khác số dòng thì bertalign bge-m3 + cầu nối âm,
  bead tối đa 4 dòng mỗi phía.
- Chấm `scripts/eval_han_nghia.py --pair han-tho` (cột "Dịch thơ"; KHONG_CO = không có cặp; điểm chính trên 33 tài
  liệu chuẩn có thơ): strict F1 0,957 (`length` 0,804); chọn bridge_weight 3 trên nửa tài liệu, nửa còn lại 0,964.
  CPO_19 1,000, CPO_20 0,924.
- Config cả 3 work dùng `tho` w3; đã chạy trên `data/`. Gộp đảo câu: 4 bead CPO_19, 6 bead CPO_20 (báo cáo mục 5);
  chấm lại theo chuẩn không đổi.
- Đối chiếu ảnh (mục 6): CPO_20.193 lớp thơ bị luật chú thích không số cắt còn 3/13 dòng (lỗi segmentation);
  CPO_19.167 dịch thơ đủ, 8 câu Hán lẻ là lời dẫn.
- Mẫu 15/58 dòng thơ lẻ CPO_20 (mục 7): 9 câu thơ thật, 2 dịch nghĩa lọt, 2 chú thích, 2 tên/tiêu đề, 0 rác.
- Không bead nào quá 4 dòng mỗi phía (4 bài phú CPO_20 lớn nhất 1-4).

## Task trước: xử lý duyệt tay 1-0 (2026-11-29, báo cáo `reports/review_1_0_20261129.md`)
- Nguồn: `assignment_submission/han-nghia-review/<W>/` (447 hàng, kết luận tự do, xếp 4 nhóm bằng luật).
- Sửa: vùng tiêu đề Hán theo bbox (`layers.han.title_zone`, CPO_19/20); `running_header_edge_only` (chỉ CPO_19,
  bật chung làm hỏng CPO_18); override `continue` (CPO_18 tr.358-359); 13 hàng sửa tay OCR CPO_20 tr.772 (Qwen bịa).
- Câu Hán 1-0: CPO_18 60 -> 53, CPO_19 72 -> 28, CPO_20 315 -> 275. Gold không đổi (strict 0,918), 3 cổng audit đạt.
- Còn lại chủ yếu là sách không có dịch nghĩa (38 + 15 + 250) và lỗi dóng của aligner (9 + 2 + 13).

## Task trước: đợt 2026-11-28 (báo cáo `reports/batch_20261128.md`)
- **Sửa tay OCR:** `data/<W>/03_ocr/corrections/corrections.tsv`.
  - Chỉ ghi thêm, áp ở `build_layers`; `src/ocr/corrections.py`, `docs/ocr.md` mục 7.7.
  - CPO_18: 20 hàng (tr.212, 353, 402, 523, 528, 531), đều áp được.
  - `CPO_18.0209.002` hoá ra là lỗi OCR mất dòng ở tr.212, đã bổ sung bằng sửa tay.
- **Luật câu tiếng Anh ngắn** `english_function_words`: toàn ASCII, ≥ 3 từ, ≥ 0,5 từ chức năng. Loại đúng 2 dòng
  ("snow does not fall", CPO_18 tr.531). Review log ở `03_ocr/manifests/review_vie.tsv`.
- **Vòng sửa lớp nghĩa/thơ** (mã luôn bật; config chỉ thêm `drop_pattern` dòng ghi nguồn cho CPO_18):
  - tiêu đề dịch viết hoa tới 24 từ, sửa CPO_20.022 = gold tr.46;
  - chú thích "(65)" và chú thích không số (khi thuật ngữ có trong âm; chỉ ở lớp bật `note_entry_ends`);
  - KHẢO DỊ/CHÚ THÍCH đóng mọi lớp Việt; mục khảo dị "a. Bản A.<số>" không tiêu đề;
  - điểm cắt nghia/tho lùi tối đa 2 dòng.
  - Kết quả theo chuẩn: strict 0,913 → 0,918. CPO_20 0,920 → 0,947. Rò rỉ trong nghĩa 74 → 37 (theo phép đo của báo
    cáo).
  - Đã thử bật `note_entry_ends` cho CPO_18/19: làm mất nghĩa thật, nên không dùng.
- **Phân rã câu Hán 1-0** (báo cáo mục 5): CPO_20 có 256/315 câu thuộc 5 bài không có lớp nghĩa.
- **Đã xoá** `E:\claude_scratch\8d960ee1\` (commit của worktree đều đã có trên nhánh).
- Không làm bộ chuẩn thứ hai (quyết định của người dùng).
- `docs/guideline_summary.md` (người dùng cung cấp) là nguồn cho script đóng gói.

## Task trước: bộ dóng han-nghia (commit `95c0800`; đã chạy trên `data/` thật 2026-11-28)
Báo cáo: `reports/han_nghia_20261127.md`. Nhãn rà bằng mắt: `reports/han_nghia_review_20261127.tsv`.
Bộ chuẩn: `eval/gold/` (xem `eval/gold/README.md`).
- **Aligner `bertalign`** (`src/alignment/bertalign.py`, `src/alignment/embeddings.py`):
  - tự cài thuật toán; embedding LaBSE hoặc bge-m3, fp16, cache SQLite theo sha1 câu;
  - bead tối đa 4 câu mỗi phía, 0-1 và 1-0 có cờ `unaligned`;
  - cầu nối âm `bridge_weight` lấy câu âm từ han-am.xml;
  - `prepare()` hiệu chỉnh tỉ lệ độ dài theo work.
- **Đánh giá:** `scripts/eval_han_nghia.py` (độ đồng thuận, chấm theo chuẩn + `--tune`, lấy mẫu rà).
- **Không dùng API CLC** (không được cấp).
- **Kết quả** (bản sao ở `E:\claude_scratch\hn_20261127\`; mô hình ở `E:\claude_scratch\hf\`):
  - đã chấm theo bộ dóng tay `eval/gold/` (báo cáo mục 4a; số liệu ở `reports/han_nghia_gold_20261128.json`);
  - strict F1: `length` 0,62; LaBSE 0,90; BGE-M3 0,90; BGE-M3 + cầu nối w=3 0,91. Ba cấu hình embedding ngang nhau
    (khoảng tin cậy bootstrap chứa 0);
  - w=3 chọn trên dev; trên test row_acc 0,932.
- **Config đã đổi (người dùng duyệt 2026-11-28):** `pairs.han-nghia` của `configs/CPO_18/19/20.json` dùng
  `bertalign` với `model=bge-m3`, `bridge_weight=3`. Cả 3 work dùng chung một cấu hình, vì chênh lệch theo work nằm
  trong nhiễu. `CPO_19_unified.json` không đổi.
  - Chạy cần `HAN_VIET_MODEL_DIR` trỏ vào `E:\claude_scratch\hf` (Python trên máy local lỗi SSL khi tải từ HF).
- **Đã chạy trên `data/` thật (2026-11-28)** bằng `src.pipeline --steps align --pairs han-nghia --force`, lần lượt từng
  work, mất 23 / 21 / 6 s (embedding lấy từ cache `HAN_VIET_EMB_CACHE`).
  - `data/<W>/06_alignment/han-nghia.xml` trùng từng bead với bản `bge_bridge3` đã chấm trên bản sao.
  - Chấm lại trên `data/`: strict F1 0,913, row_acc 0,929.
  - Số bead: CPO_18 1132, CPO_19 3277, CPO_20 1777. Số bead 1-0 / 0-1: CPO_18 59 / 31, CPO_19 79 / 122,
    CPO_20 334 / 106.
- **Chưa làm:** xuất file nộp 4 cột. `07_export` vẫn là bản cũ, dóng nghĩa bằng `length`.
- **Nguồn lỗi lớn nhất:** chú thích, khảo dị, dịch thơ và âm lọt vào lớp nghĩa. Xem báo cáo, mục 6.
- **Lỗi tách lớp mà bộ chuẩn phát hiện:** `CPO_20.0046` (mất lớp nghĩa) và `CPO_18.0209.002` (OCR mất dòng). Cả hai đã
  sửa trong đợt 2026-11-28.
- **Đề xuất bộ chuẩn thứ hai** (người dùng quyết: chưa làm): dóng tay khoảng 50 trang ở nửa sau mỗi cuốn. Bộ hiện tại
  là 50 trang đầu, nơi lớp nghĩa sạch nhất, nên số liệu có thể tốt hơn thực tế.

## Báo cáo chính (`reports/`)
- `export_check_20261129.md`: quy tắc hàng file nộp, chạy thử xuất, thống kê theo thành viên, bảng tự kiểm tra.
- `han_tho_20261129.md`: bộ dóng han-tho (aligner `tho`, chấm theo cột "Dịch thơ", so với `length`).
- `review_1_0_20261129.md`: xử lý duyệt tay câu Hán 1-0 (nguyên nhân, sửa, trước/sau, còn tồn).
- `han_nghia_1_0_20261128.xlsx`: bảng câu Hán 1-0 gửi thành viên duyệt (bản đã điền ở `assignment_submission/`).
- `batch_20261128.md`: sửa tay OCR, luật tiếng Anh, vòng sửa lớp nghĩa/thơ (trước/sau), phân rã 1-0.
- `han_nghia_20261127.md`: aligner bertalign, chấm theo `eval/gold/` (mục 4a).
- `segmentation_audit_20261126.md`: audit segmentation. Mục 9 là vòng 2; mục 10 là ghi đè CPO_18, quét ảo giác Qwen,
  danh sách OCR lại, 69 file bị xoá.
- `clean_full_20261127.md`: vòng clean có cổng chất lượng. Mục 4 là các cờ; mục 7 là các quyết định và kết quả OCR lại.
- `segment_clean_20261126.md`, `clean_round2_20261125.md`, `clean_round3_20261126.md`: các vòng clean trước.
- `review_ocr_CPO_*.xlsx`: dòng nghi lỗi OCR, chia theo khoảng trang của thành viên (chưa commit).
- `blocked_actions.md`: các thao tác từng bị chặn.

## Đang chờ người dùng quyết
1. **Script đóng gói:** viết theo `docs/guideline_summary.md`; mã đề tài = mã tác phẩm, thư mục gói theo
   `common.package_dir` (bảng tên ở trên, chờ người dùng xác nhận 4 tên).
2. **File nộp 4 cột:** đã xuất (tag `nop-20261129`); không hỏi thầy nữa. Bảng tự kiểm tra đã điền đủ 5 tác phẩm.
   CPO_20: 14 bài văn xuôi không có lớp âm (.047–.053, .067, .124–.126, .133, .154, .155) chưa đối chiếu ảnh.
3. **Lớp nghĩa/thơ còn tồn** (báo cáo `batch_20261128.md` mục 4.4):
   - dòng âm trong nghĩa ở CPO_19.050, .162 và CPO_20.134;
   - tiểu sử tác giả trong nghĩa;
   - 5 bài CPO_20 có âm mà không có nghĩa (.123, .153, .164, .186, .205): cần mở ảnh xem sách có in dịch nghĩa không;
   - vùng chú thích chỉ kéo tới hết trang, nên chú thích kéo sang trang sau vẫn lọt.
4. **Câu 1-0 còn tồn sau duyệt** (`reports/review_1_0_20261129.md` mục 4): 11 tiêu đề Hán một dòng cao bình
   thường; điểm cắt CPO_19 tr.79/tr.348; 24 lỗi dóng của aligner (câu cuối bài, tên nhân vật đầu mục dịch CPO_18,
   văn xuôi CPO_20 tr.97-112); ghi chú viết tay CPO_18 tr.501 (nên sửa tay OCR).
5. **Lớp thơ còn tồn** (`reports/han_tho_20261129.md` mục 4, 6, 7; luật segmentation đang đóng băng):
   - dịch nghĩa, chú thích, tên người lọt vào lớp thơ CPO_20 (.058, .087, .153, .164, .108, .132): bị bỏ khi xuất
     (`orphans.py`) nhưng vẫn nằm trong lớp thơ; câu nghĩa CPO_19.161 tr.348 bị cắt sang thơ (cột nghĩa thiếu câu đó);
   - CPO_20.164 còn 10 dòng thơ lẻ (gộp vào bead kề khi xuất).
6. **Sửa tay OCR tiếp:** các trang khác trong `reports/review_ocr_CPO_*.xlsx` có thể nhập vào `corrections.tsv`.
7. **Dữ liệu tạm của Claude:**
   - `E:\claude_scratch\hn_20261127\`: bản sao han-nghia + cache embedding, khoảng 360 MB;
   - `E:\claude_scratch\hf\`: LaBSE + bge-m3, khoảng 4 GB;
   - `E:\claude_scratch\batch_20261128\`: bản sao V1–V6 (đợt 2026-11-28 và duyệt 1-0), có thể xoá.
