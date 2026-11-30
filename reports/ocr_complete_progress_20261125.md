# OCR hoàn tất: ghi chú tiến độ (tạm dừng giữa chừng, 2026-11-25 ~13:10)

Task: hoàn tất OCR thô 100% + đóng gói cho nhóm (spec dán vào ngày 25/11). Nhánh `feat/ocr-complete` (tách từ
`fix/clean-han-vie-streams` @ dd14c40), CHƯA push. `git status` lúc bắt đầu:
`scratchpad/git_status_start.txt` (209 dòng; xoá sẵn có: `data/CPO_18/04..07`, `data/CPO_19/04..05`, `src.zip`).

## Commit đã có (test: 323 passed; 7 fail + 4 error vẫn là đúng nhóm có từ trước)
1. `58df306` fix(script_filter): bỏ dòng lời dẫn tiếng Anh của Qwen khỏi vie (CPO_20 tr.97, 121)
2. `ba0b88e` feat(ocr): khối `ocr.streams` trong config (pages, paddlevl_orientation, engines, check); `--pages auto`;
   pipeline bỏ qua khoá `streams`; nguồn PDF CPO_19 trỏ vào `data/CPO_19/01_sources` (cùng SHA)
3. `6a1df4e` fix(paddlevl): `ink_mask` không còn bỏ trắng trang thưa mực (ADAPTER_VERSION 5). Lỗi làm CPO_19 tr.41, 111
   (trang thơ Hán) ra 0 dòng. Qwen có cùng lỗi, nhưng CHƯA sửa (2 trang đó chỉ có Hán, vie rỗng là hợp lệ) -> đề xuất.
4. `3712edd` feat: `scripts/check_ocr_complete.py` + `src/ocr/ocr_check.py`, `run_quality.py`, `select_run(layer=)`
   (manifest -> run hợp lệ -> mới nhất), `--skip-done`
5. `726b370` feat: `scripts/pack_ocr.py`, `scripts/unpack_ocr.py`, ETA trong log, `--log-file`; `.gitignore` dist/, logs/

## OCR đang chạy nền (hàng đợi 2, chạy tuần tự, log ở `logs/`)
Script: `scratchpad/run_all2.sh` (đường dẫn đầy đủ trong scratchpad của phiên). Tóm tắt các job:
- CPO_19 han `--pages auto --skip-done`: xong (OCR lại tr.41, 111 bằng v5)
- CPO_18 han: xong
- CPO_20 han `--pages auto --skip-done`: ĐANG CHẠY (PID 45260; trang 163-806, ~15-35 s/trang)
- Kế tiếp: CPO_18 vie tr.208 với `QWEN_BAND_INCHES=1.0` (run cũ lặp "？？？" giữa đoạn Việt), rồi CPO_20 vie, CPO_19 vie
  (cả hai đều `--skip-done`). Theo dõi: `logs/ocr_queue2.log`, có dòng ALLDONE khi xong.

Sự cố đã xử lý: `TaskStop` không dừng được hàng đợi cũ (`run_all.sh`), nên nó tự khởi chạy CPO_20 han (lệnh cũ)
song song lúc 12:58. Đã `taskkill` đúng cây tiến trình đó lúc ~13:09; nó đã append thêm run v5 cho khoảng trang
5-21 của CPO_20 (vô hại: append-only, cùng khoá v5).

## Việc còn lại khi tiếp tục
1. Chờ ALLDONE. Nếu phiên mất: chạy lại các lệnh trong `run_all2.sh` (đều resume được).
2. `python -m src.ocr.build_layers --config configs/<W>.json` cho CPO_18/19/20 (CPO_18: han.xml mới, không có legacy
   nên không cần --force; kiểm tra lại), rồi `python scripts/check_ocr_complete.py --work-id <W> --sample 5 --json
   data/<W>/03_ocr/ocr_check.json`. Soát bằng mắt 5 trang mỗi work.
3. Viết `scripts/ocr_work.ps1` + `scripts/ocr_work.sh` (extract nếu thiếu -> han -> vie -> build -> check; `--pages auto
   --skip-done --log-file`; tìm python `.venv-paddle` + `my_nlp`; Poppler = `<my_nlp>/Library/bin`; `HF_HUB_OFFLINE=1`;
   thử lại khi OOM với `PADDLEVL_MAX_PIXELS_TOKENS` / `QWEN_MAX_PIXELS_TOKENS` nhỏ hơn).
4. `docs/ocr_runbook.md`; cập nhật CLAUDE.md và docs/ocr.md (ocr.streams, --skip-done, check, pack).
5. `reports/ocr_inventory_20261125.md` + `reports/ocr_complete_20261125.md`; đóng gói `dist/*.zip`.

## Kiểm kê (đã đo)
| work | PDF | ảnh đã trích | paddlevl lúc đầu | qwen lúc đầu |
|---|---|---|---|---|
| CPO_18 | 565 tr | 205-212 (8) | 8/8 (v4) | 8/8 (tr.205-206 có 2 khoá; tr.208 hỏng) |
| CPO_19 | 850 tr | 15-121 (107) | 20/107 | 107/107 (18 trang có 2 khoá, chỉ khác min_pixels) |
| CPO_20 | 854 tr | 5-806 (802) | 158/802 | 411/802 (5-415) |

Tốc độ đo được: paddlevl trung vị ~15-18 s/trang (trung bình 21); Qwen trung vị ~28 s/trang (trung bình 30-40).

Cần người dùng quyết:
- CPO_18 chỉ trích 205-212 (nội dung còn tiếp sau 212).
- CPO_19 trích 15-121: tr.14 có 小引 (Hán), nội dung còn tiếp sau 121.
- CPO_20 khớp phần Phan Huy Ích (tr.807 sang tác giả khác) -> có vẻ đúng.

Trang vie rỗng (CPO_19 41, 111; CPO_20 36, 40, ...): đã mở ảnh, đều là trang chỉ có Hán -> hợp lệ.
Trang han rỗng đã mở ảnh: đều chỉ có chữ Việt -> hợp lệ.
CPO_20 tr.121: Qwen DỊCH sang tiếng Anh ("The following sentences...") -> đã loại qua bộ lọc lời dẫn;
checker có cảnh báo `vie_english_like`.
