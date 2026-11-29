# Nguồn số liệu của BAO_CAO (không đưa vào gói nộp)

Số liệu lấy từ `reports/report_stats.json`, sinh bằng:

```
python scripts/collect_report_stats.py --eval --work-dir <thư mục tạm> --out reports/report_stats.json
```

Script chỉ đọc `data/` và `configs/` (dữ liệu ở tag `nop-20261129` + text sạch sinh lại cùng commit báo cáo). Đường dẫn
khoá JSON viết dạng `works.CPO_18.export.rows`.

| Mục báo cáo | Số liệu | Nguồn |
|---|---|---|
| Trang đầu | mã đề tài CV6 | quyết định người dùng 2026-11-29 (`docs/STATUS.md`); báo cáo viết theo nhóm, không chia theo thành viên |
| 1, 2 | tên tác phẩm | `configs/<W>.json` `common.work_title`; CPO_18 theo trang bìa PDF (trang 1); CPO_17 `<title>` của `data/CPO_17/01_sources/han.html` |
| 1, 2 | tổng trang PDF 565 / 850 / 854, SHA-256 | `works.<W>.source.total_pages`, `.sha256` (← `data/<W>/02_extraction/metadata.json` `layers.pages`) |
| 1, 2 | trang xử lý 311 / 820 / 501, phạm vi | `works.<W>.source.pages_processed`, `.pages_spec` (← `configs/<W>.json` `common.pages`) |
| 2 | trang loại và lý do | `configs/<W>.json` `clean.common.excluded_pages`; lý do: `docs/STATUS.md` "Phạm vi trang", `docs/ocr_assignment.md` |
| 2 | CPO_17 URL `oldid=119129`, ngày trích 09/11/2026 | `works.CPO_17.source.url`, `.extracted_at` (← `metadata.json` `layers.han.run_at`); ngày crawl không có trong repo |
| 2 | mô hình | `src/ocr/engines/paddle_ocr.py` `MODEL_ID`, `src/ocr/engines/qwen.py` `MODEL_ID` + `BitsAndBytesConfig`, `src/alignment/embeddings.py` |
| 2 | phiên bản thư viện, GPU | `environment.*` (importlib.metadata trong môi trường `my_nlp`; dist-info trong `.venv-paddle`; `nvidia-smi`) |
| 2 | 300 dpi | `metadata.json` `layers.pages.parameters.dpi` |
| 3 | 16 trang OCR lại | `reports/clean_full_20261127.md` mục 7 "Tốt hơn rõ (16 trang)"; `works.<W>.ocr.reocr_pages` |
| 3 | sửa tay OCR 25 / 13 dòng (tổng 38) | `works.<W>.ocr.corrections_rows` (← `data/<W>/03_ocr/corrections/corrections.tsv`) |
| 4 | dòng OCR sau lọc | `works.<W>.ocr.han.lines_kept`, `.vie.lines_kept` (← `03_ocr/manifests/build_<han|vie>.json` `totals.n_kept`) |
| 4 | số bài | `works.<W>.segmentation.documents` (← `04_segmentation/documents.xml`) |
| 4 | câu theo lớp | `works.<W>.segmentation.sentences` (← `05_cleaning/<lớp>.xml`) |
| 4 | bead mỗi cặp | `works.<W>.alignment.<cặp>.beads`, `.kinds` (← `06_alignment/<cặp>.xml`) |
| 4 | hàng, hàng gộp, ô có nội dung, ô trống theo nguyên nhân | `works.<W>.export.rows`, `.multi_han_rows`, `.filled`, `.empty` (← `data/<W>/07_export/<W>_parallel.xlsx`; CPO_18–20 dựng lại từ `06_alignment` và so khớp với file: `export.rebuilt_equals_file` = true) |
| 4 | tổng nhóm, hai cách đếm | `totals.rows` 8.101, `totals.viet_cells` 14.675, `totals.han_sentences` 9.840, `totals.filled`; chỉ tiêu `targets` (← `docs/guideline_summary.md` mục 1) |
| 1, 2, 4 | CPO_26: tên quyển, tệp, 324 cặp đoạn, câu, bead, hàng | tên quyển do người dùng cung cấp (configs/CPO_26.json `work_title`); `works.CPO_26.source` (← `data/CPO_26/02_extraction/metadata.json` `layers.ingest`, `scripts/ingest_parallel_text.py`); `works.CPO_26.segmentation.sentences`, `.alignment.han-nghia`, `.export` |
| 5 | CPO_26 mẫu 12 bead đúng | rà tay trong phiên làm việc 2026-11-29 (seed 26), không lưu bảng |
| 4 | ví dụ | `data/CPO_19/07_export/CPO_19_parallel.xlsx`, `data/CPO_18/07_export/CPO_18_parallel.xlsx`; ID theo `scripts/export_check.py` `row_ids` (`<W>.<trang>.<thứ tự hàng trong trang>`) |
| 5 | strict F1 / row_acc hiện tại và baseline `length` | `evaluation.han-nghia`, `evaluation.han-tho` (`scripts/eval_han_nghia.py --gold`; baseline dóng lại bằng `--method length` trên bản sao trong `--work-dir`) |
| 5 | CPO_19 1,000 / CPO_20 0,924 (han-tho theo work) | `reports/han_tho_20261129.md` mục 9 (chạy `eval_han_nghia.py --pair han-tho --work-id <W>`) |
| 5 | Hán–âm 1-1 số chữ = số âm tiết | `works.<W>.alignment.han-am.one_one_equal_han_syllables` |
| 5 | match_rate tool Lab, ngày file | `works.<W>.alignment.lab_tool` (← `07_export/han-am/statistic.json`, mtime 2026-11-26) |
| 5 | cổng kiểm toán, Hán–âm ±10% | `evaluation.audit` (`scripts/audit_segmentation.py --json`) |
| 5 | định dạng file nộp | `works.<W>.export.files` (`scripts/export_check.check_files`) |
| 5 | tự kiểm tra (tỉ lệ lỗi từng cột) | `self_check.group`, `self_check.works.*.error_rate` (← `reports/self_check/*.xlsx`, CPO_18–20 nhóm kiểm, CPO_17/26 Claude kiểm theo văn bản) |
| 5 | CER / WER | `reports/ocr_cer_20261130.json` (`scripts/eval_ocr_cer.py`): `export.*` (số chính), `matched.*` (chỉ câu khớp chuẩn) |
| 5 | 11 tiêu đề lọt; rò rỉ < 1% | `reports/review_1_0_20261129.md` mục 4; cổng 2 của audit (`leak_share` ≤ 0,01) |
| 6 | các hạn chế | `docs/STATUS.md` "Đang chờ người dùng quyết" |

**Khác với báo cáo cũ:** baseline `length` của han-nghia là 0,740 strict F1 trên dữ liệu hiện tại, khác 0,62 trong
`reports/han_nghia_20261127.md` (đo trên dữ liệu 27/11, trước các vòng sửa tách lớp). match_rate tool Lab vẫn là số ngày
26/11 (chưa chạy lại trên dữ liệu cuối). Số hàng file nộp trùng `reports/export_check_20261129.md` mục 2 và 4
(1.081 / 3.041 / 1.544).
