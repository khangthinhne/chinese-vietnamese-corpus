# Kiểm tra trước khi xuất file nộp 4 cột (2026-11-29)

Chạy thử `export --pair han-viet` trên bản sao `E:\claude_scratch\tho2\S4\data` (dóng giống hệt `data/` thật ở commit
`2de9568`). `data/<W>/07_export` thật CHƯA xuất lại. Lệnh tái lập:

```
python scripts/export_check.py --data-root <bản sao> --json out.json --self-check reports/self_check
python -m src.alignment.export --pair han-viet --work-id CPO_19 --data-root <bản sao> --force
```

## 1. Quy tắc hàng

Đã sửa (`src/alignment/rows.py`, dùng trong `src/alignment/export.py`). Trước đây mỗi câu Hán là một hàng và bead nhiều
câu Hán (vd nghĩa 2-1) bị CHÉP câu Việt vào mọi hàng Hán của nó. Nay mỗi hàng là đoạn câu Hán liên tiếp NHỎ NHẤT mà mọi
bead của cả ba cặp han-am, han-nghia, han-tho nằm trọn trong đó (ranh giới hàng chỉ ở chỗ cả ba cùng có ranh giới), đúng
bước 1 của sheet HUONG_DAN trong mẫu dóng 50 trang. Ô dịch = nối câu đích các bead của hàng theo thứ tự; một câu Việt chỉ
ở một hàng; ô chỉ trống khi không bead nào của hàng có câu đích. Dòng dịch lẻ 0-1 xử lý trước (bỏ rác / gộp vào bead kề,
`src/alignment/orphans.py`). Tên file mặc định đổi thành `<W>_parallel.tsv` / `.xlsx`.

Test (`tests/test_export_rows.py`): âm 1-1 x4, nghĩa 2-1 x2, thơ theo cặp câu (2-2) -> 2 hàng, mỗi câu Việt xuất hiện
đúng một lần; ranh giới chỉ ở chỗ cả ba đồng ý (nghĩa gộp 1-2, thơ gộp 2-3 -> một hàng 3 câu); nguyên nhân ô trống; không
vượt tài liệu.

## 2. Chạy thử trên bản sao

| Work | Hàng | Câu Hán | Hàng gộp nhiều câu Hán | Hàng ô Hán trống | Câu Việt ở 2 hàng | Dòng lẻ 0-1 xử lý | Tự kiểm tra |
|---|---|---|---|---|---|---|---|
| CPO_18 | 1081 | 1178 | 74 | 0 | 0 | 36 | 100 (tr.205–542) |
| CPO_19 | 3041 | 3712 | 638 | 0 | 0 | 206 | 100 (tr.14–825) |
| CPO_20 | 1544 | 2453 | 821 | 0 | 0 | 189 | 100 (tr.5–802) |

TSV và XLSX (sheet DONG_HANG) giống hệt nhau ở cả 3 work (bước tự kiểm tra của export và so lại từng ô).

Theo thành viên (trang bắt đầu của hàng). Ô trống ghi `sách không có loại dịch / bead 1-0`: `no_layer` = bài không có
lớp dịch đó; `bead_1_0` = bài có lớp nhưng câu Hán không có câu dịch.

| Thành viên | Khoảng | Hàng | Câu Hán | Hàng gộp | Ô âm | Ô nghĩa | Ô thơ | Âm trống | Nghĩa trống | Thơ trống |
|---|---|---|---|---|---|---|---|---|---|---|
| tv1 | CPO_18 tr.205–544 | 1081 | 1178 | 74 | 1072 | 1035 | 4 | 0 / 9 | 1 / 45 | 1069 / 8 |
| tv2 | CPO_19 tr.5–623 | 2152 | 2735 | 552 | 2102 | 2128 | 594 | 0 / 50 | 0 / 24 | 1545 / 13 |
| tv3 | CPO_19 tr.624–833 | 889 | 977 | 86 | 889 | 888 | 0 | 0 / 0 | 0 / 1 | 889 / 0 |
| tv4 | CPO_20 (cả cuốn) | 1544 | 2453 | 821 | 1303 | 1297 | 928 | 229 / 12 | 223 / 24 | 609 / 7 |

Ghi chú:
- Thơ trống `no_layer` là bài không có dịch thơ (văn xuôi, thư từ; CPO_19 tr.624–833 không có bài nào có thơ).
- CPO_20 âm trống `no_layer` (229 hàng) ở các bài văn xuôi .047–.053 (biểu, ký tr.97–112), .067, .124–.126, .133,
  .154, .155: không có lớp âm trong segmentation (audit ghi `han_without_am`); CHƯA đối chiếu ảnh để xác nhận sách không
  in phiên âm. CPO_20 nghĩa trống `no_layer` (223 hàng) là 4 bài phú .123, .153, .164, .186 (sách không có dịch nghĩa,
  đã duyệt 1-0). CPO_18 nghĩa `no_layer` 1 hàng: .064.
- CPO_20 có nhiều hàng gộp (821/1544) vì dịch nghĩa thường gộp cả cặp câu thơ thành một câu (bead nghĩa 2-1).

## 3. Bảng tự kiểm tra

`reports/self_check/<W>_self_check.xlsx` (CPO_18, CPO_19, CPO_20): 100 hàng mỗi work, rút phân tầng theo thứ tự trang (100
tầng đều nhau, mỗi tầng một hàng, seed 20261129), chia lần lượt cho 4 thành viên (sheet TV1..TV4, mỗi sheet 25 hàng trải
đều cả work; hàng k thuộc TV(k mod 4 + 1)). Cột: ID (`<W>.<trang 4 số>.<thứ tự>`), Trang, Hán, Dịch âm, TT âm, Dịch nghĩa,
TT nghĩa, Dịch thơ, TT thơ, Ghi chú. TT điền sẵn KHONG_CO khi bài không có loại dịch đó; các TT khác để trống cho người
kiểm (OK / OMISSION / ADDITION / MISSING / KHONG_CO, giải thích ở sheet HUONG_DAN). Ghi chú điền sẵn mã bài, số câu Hán
gộp, ô trống do bead 1-0.

File mẫu `mau_dong_hang_50_trang.xlsx` không có trong máy / repo; thứ tự cột lấy theo yêu cầu, giá trị TT và quy tắc hàng
theo sheet HUONG_DAN của các file chuẩn `eval/gold/*.xlsx` (dựng từ mẫu đó; mẫu có thêm cột "Kiểu dóng", bảng tự kiểm tra
không dùng).

Hiểu yêu cầu "100 hàng mỗi work, chia 25 hàng mỗi thành viên": mỗi thành viên kiểm 25 hàng của MỖI work (75 hàng tổng),
không chỉ work mình phụ trách. Nếu ý là mỗi người chỉ kiểm work của mình, chia lại bằng `scripts/export_check.py`.

## 4. Bản nộp đã xuất (2026-11-29, tag git `nop-20261129`)

`python -m src.alignment.export --pair han-viet --work-id <W> --force` trên `data/` thật -> `data/<W>/07_export/<W>_parallel.tsv`,
`.xlsx` (sheet DONG_HANG 4 cột + REVIEW) và `<W>_parallel_orphans.tsv`. File xuất cũ dóng nghĩa/thơ bằng `length`
(`<W>_han-nghia_parallel.*`, `<W>_han-tho_parallel.*`) chuyển vào `07_export/old_length_20261126/`; file xuất cặp han-am
cũ, `han-am/` (tool Lab) và `align50_CPO_19_dryrun.xlsx` giữ nguyên.

CPO_17: `CPO_17_parallel.xlsx` là file đã có trong repo (commit `778de23`), giữ nguyên nội dung; `CPO_17_parallel.tsv`
sinh lại từ sheet DONG_HANG (`scripts/export_check.py --make-tsv`; bản cũ khác ở xuống dòng CRLF). File này chỉ có cột
Dịch âm (477/477); Dịch nghĩa và Dịch thơ trống toàn bộ.

Kiểm tra (`python scripts/export_check.py --data-root data --check-files --self-check reports/self_check`): đủ 4 cột,
không tab/xuống dòng trong ô, không ô gộp, không hàng ô Hán trống, TSV = XLSX từng ô.

| Work | Hàng | Ô âm | Ô nghĩa | Ô thơ | Kiểm file | Câu Việt (theo ID) ở 2 hàng |
|---|---|---|---|---|---|---|
| CPO_17 | 477 | 477 | 0 | 0 | đạt | không kiểm được (chỉ có file) |
| CPO_18 | 1081 | 1072 | 1035 | 4 | đạt | 0 |
| CPO_19 | 3041 | 2991 | 3016 | 594 | đạt | 0 |
| CPO_20 | 1544 | 1303 | 1297 | 928 | đạt | 0 |

Ô Việt trùng chữ ở nhiều hàng (vd "Khâm thử!", "Cẩn bạch.", "Nàng hãy xem, nàng hãy xem!", điệp khúc Chinh phụ ngâm) là
văn bản lặp thật trong sách, không phải câu bị chép lặp.

Theo thành viên (tv3 gồm CPO_19 tr.624–833 và CPO_17):

| Thành viên | Work | Hàng | Ô âm | Ô nghĩa | Ô thơ |
|---|---|---|---|---|---|
| tv3 | CPO_17 | 477 | 477 | 0 | 0 |
| tv1 | CPO_18 | 1081 | 1072 | 1035 | 4 |
| tv2 | CPO_19 | 2152 | 2102 | 2128 | 594 |
| tv3 | CPO_19 | 889 | 889 | 888 | 0 |
| tv4 | CPO_20 | 1544 | 1303 | 1297 | 928 |
| **tv1** | tổng | 1081 | 1072 | 1035 | 4 |
| **tv2** | tổng | 2152 | 2102 | 2128 | 594 |
| **tv3** | tổng | 1366 | 1366 | 888 | 0 |
| **tv4** | tổng | 1544 | 1303 | 1297 | 928 |

Bảng tự kiểm tra CPO_17: `reports/self_check/CPO_17_self_check.xlsx` (100 hàng rút phân tầng theo thứ tự hàng, 4 sheet
TV1..TV4 x 25; ID `CPO_17.R<số hàng>` vì nguồn web không có trang; TT không điền sẵn).
