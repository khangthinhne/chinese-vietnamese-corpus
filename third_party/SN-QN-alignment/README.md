# Căn chỉnh Hán Nôm – dịch âm Quốc ngữ

`align_texts.py` căn chỉnh từng ký tự Hán Nôm với từng tiếng Quốc ngữ bằng Levenshtein và từ điển phiên âm. Mỗi dòng CSV là một câu hoặc một vùng văn bản (box). Chương trình không đọc ảnh, không tự chạy OCR và không dịch nghĩa.

## 1. Thiết lập môi trường

Mở terminal tại thư mục `SinoNom-alignment`. Cần Python 3 và pip; Python 3.10 trở lên là lựa chọn đề xuất. Các dependency hiện chưa được khóa phiên bản.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Windows PowerShell

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Các thư viện cần dùng: `pandas`, `numpy`, `PyYAML` (import bằng tên `yaml`) và `XlsxWriter`.

## 2. Các lệnh chạy

### Chạy chương trình

Cú pháp chung, sau khi kích hoạt môi trường Python:

```text
python align_texts.py <đường_dẫn_file_config.yaml>
```

Thay toàn bộ `<đường_dẫn_file_config.yaml>` bằng đường dẫn đến file YAML của bạn, không nhập dấu `<` và `>`. Chạy lệnh tại thư mục `SinoNom-alignment`.

Ví dụ dùng cấu hình mẫu:

```bash
python align_texts.py configs/alignment_configs/sample-config.yaml
```

Trên Windows, nếu chưa kích hoạt môi trường, dùng trực tiếp Python trong `.venv`:

```text
.venv\Scripts\python.exe align_texts.py <đường_dẫn_file_config.yaml>
```

### Sao chép cấu hình (tùy chọn)

Chỉ cần sao chép nếu muốn tạo cấu hình riêng từ mẫu. Sau khi sao chép, chỉnh đường dẫn dữ liệu và tùy chọn trong file mới, rồi truyền đường dẫn file đó vào lệnh chạy ở trên.

macOS/Linux:

```bash
cp configs/alignment_configs/sample-config.yaml configs/alignment_configs/my_alignment.yaml
```

Windows PowerShell:

```powershell
Copy-Item configs/alignment_configs/sample-config.yaml configs/alignment_configs/my_alignment.yaml
```

### Các lệnh hỗ trợ

Xem hướng dẫn dòng lệnh:

```bash
python align_texts.py --help
```

Kiểm tra đã cài đủ thư viện:

```bash
python -c "import pandas, numpy, yaml, xlsxwriter; print('Dependencies OK')"
```

Thoát môi trường ảo nếu đã kích hoạt:

```bash
deactivate
```

## 3. Dữ liệu đầu vào

Input văn bản hiện là **CSV**, kể cả khi output là TSV hoặc Excel. Ví dụ:

```csv
ID,HanNom,DichAm,Fallback,Bbox
001,漢字,hán tự,漢字,"[10, 20, 110, 60]"
002,漢文,hán tự,漢字,"[10, 70, 110, 110]"
003,漢[MASK],hán tự,"[10, 120, 110, 160]"
```

| Cột mặc định | Bắt buộc | Ý nghĩa |
| --- | --- | --- |
| `HanNom` | Có | Chuỗi Hán Nôm đã làm sạch; một câu hoặc một box mỗi dòng. |
| `DichAm` | Có | Phiên âm Quốc ngữ có dấu tương ứng, các tiếng cách nhau bằng khoảng trắng. |
| `Fallback` | Không | Chuỗi dự phòng; code thử chữ cùng vị trí khi chữ chính không khớp. |
| `Bbox` | Không | Tọa độ vùng văn bản, giữ nguyên theo ảnh nguồn. |
| `ID` | Không | Mã dòng do người dùng cung cấp; được giữ dưới dạng chuỗi, gồm cả số 0 đầu. |

`Bbox` chỉ được lưu và xuất lại, không kiểm tra hay chuyển đổi hệ tọa độ. Nếu giá trị chứa dấu phẩy, phải đặt trong dấu nháy kép theo cú pháp CSV. Ví dụ trên dùng `[x_min, y_min, x_max, y_max]`; code không bắt buộc kiểu tọa độ này.

Code chỉ bỏ khoảng trắng đầu/cuối và chuyển Quốc ngữ thành chữ thường khi tra từ điển. Không tự tách câu, bỏ dấu câu, bỏ khoảng trắng bên trong Hán Nôm hay chuẩn hóa Unicode. Cần chuẩn bị dữ liệu trước khi chạy. Giữ dấu thanh tiếng Việt trong `DichAm`.

File [sample-data.csv](data/sample-data.csv) có 21 dòng minh họa: câu dài, chữ thiếu/thừa, chữ không khớp, `[MASK]`, mask liên tiếp và Fallback để trống. Dòng `ID=021` dùng `漢乯` ↔ “hán tự”, không có Fallback: chữ `乯` được thay bằng `字` qua từ điển tương tự và tô xanh dương. Đây là dữ liệu minh họa tổng hợp, không phải bộ chuẩn đánh giá. Cấu hình mẫu đặt `quick_test: false` để chạy toàn bộ 21 dòng.

## 4. Cấu hình YAML và các tên có thể đổi

Tham khảo [cấu hình mẫu](configs/alignment_configs/sample-config.yaml). Giữ nguyên tên các khóa YAML như `sinonom_column`; thay đổi **giá trị bên phải** theo dữ liệu của bạn.

### Tên cột

```yaml
dataset:
  name: du_lieu_cua_toi
  input_file: SinoNom-alignment/data/sample-data.csv
  columns:
    encoding: utf-8-sig
    sinonom_column: HanNom
    quocngu_column: DichAm
    fallback_column: Fallback
    id_column: ID
```

| Cấu hình | Có thể thay đổi |
| --- | --- |
| `dataset.name` | Tên bộ dữ liệu hiển thị khi chạy. |
| `dataset.input_file` | Đường dẫn file CSV. |
| `sinonom_column` | Tên cột Hán Nôm trong CSV; mặc định `HanNom`. |
| `quocngu_column` | Tên cột phiên âm; mặc định `DichAm`. |
| `fallback_column` | Tên cột dự phòng; mặc định `Fallback`. Đặt `null` để tắt. |
| `id_column` | Tên cột định danh; mặc định `ID`. Đặt `null` để bỏ khỏi output. |
| `encoding` | Encoding khi đọc file; mặc định `utf-8-sig`, hỗ trợ UTF-8 có/không BOM. |

Ví dụ CSV có cột `chu_nom` và `phien_am` thì đặt `sinonom_column: chu_nom`, `quocngu_column: phien_am`. Output dùng đúng tên đã khai báo. Cột tùy chọn không có trong CSV sẽ không được tự tạo.

### Quy tắc đường dẫn

Code hiện dùng hai gốc đường dẫn khác nhau:

| Đường dẫn | Nếu là đường dẫn tương đối thì tính từ |
| --- | --- |
| File YAML truyền trên dòng lệnh | Thư mục terminal hiện tại. |
| `dataset.input_file`, các đường dẫn trong `dictionary` | Thư mục cha của thư mục chứa `align_texts.py`. |
| `output.directory` | Thư mục chứa `align_texts.py`. |

Vì vậy, với cấu trúc hiện tại, input dùng `SinoNom-alignment/data/sample-data.csv`, còn output dùng `outputs`. Có thể dùng đường dẫn tuyệt đối cho input, từ điển và thư mục output để tránh phụ thuộc tên thư mục dự án. Các đường dẫn này không được tính từ thư mục chứa YAML.

### Từ điển

```yaml
dictionary:
  translation_dict: SinoNom-alignment/dict/QuocNgu_SinoNom_TongHop3.csv
  similarity_dict: SinoNom-alignment/dict/SinoNom_Similar_Dic_v2.csv
  encoding: utf-8-sig
```

- Đổi được đường dẫn và tên file từ điển.
- Từ điển phiên âm bắt buộc có cột `QuocNgu` và `SinoNom`; tên hai cột này cố định, độc lập với tên cột dữ liệu input.
- Từ điển tương tự có cột `Input Character` và `Top 20 Similar Characters`. Cột thứ hai chứa danh sách dạng `['字', '子']`.
- Để tắt từ điển tương tự, bỏ khóa `similarity_dict`. Nếu đường dẫn không tồn tại, code cảnh báo rồi tiếp tục không dùng từ điển này.
- Không dùng `QuocNgu_SinoNom_TongHop3_dict.csv` thay từ điển mẫu: file đó không có định dạng header mà loader yêu cầu.

### Ký hiệu chữ hư và chi phí

```yaml
alignment:
  damaged_tokens:
    - "[MASK]"
    - "[UNK]"
  costs:
    match: 0
    mismatch: 1
    insertion: 1
    deletion: 1
```

Đổi được các ký hiệu trong `damaged_tokens`. Mỗi ký hiệu được giữ nguyên thành một phần tử trong `HanNom` và `Fallback`: `漢[MASK]字` → `['漢', '[MASK]', '字']`. Nếu các ký hiệu chồng tiền tố, code ưu tiên ký hiệu dài hơn. Ký hiệu không được rỗng hoặc có khoảng trắng đầu/cuối.

Ký hiệu chữ hư không tự được coi là khớp; vẫn áp dụng tra từ điển và fallback. Nếu không khai báo, `[MASK]` sẽ bị tách thành các ký tự riêng.

Các chi phí có thể khai báo trong YAML, nhưng nên giữ bộ `0/1/1/1` hiện tại: code chưa nhân chi phí insertion/deletion khi khởi tạo biên DP và ma trận đang dùng số nguyên. Chi phí khác 1 hoặc số thập phân có thể cho kết quả không đúng kỳ vọng.

### Thư mục và tên file output

```yaml
output:
  directory: outputs
  filename: ket_qua.tsv
  statistics_filename: statistic.json
  color_mapping:
    match:
      hex: "000000"
    mismatch:
      hex: "FF0000"
    ocr_fallback:
      hex: "008000"
    similarity:
      hex: "0000FF"
```

- `directory`: đổi được thư mục lưu; code tự tạo nếu chưa có.
- `filename`: đổi được tên gốc, có đuôi `.tsv` hoặc không có đuôi. Không chứa đường dẫn thư mục.
- `statistics_filename`: đổi được tên file thống kê, phải có đuôi `.json`, không chứa đường dẫn thư mục.
- Đuôi `.xlsx` và hậu tố `_color` được tạo tự động, hiện không cấu hình riêng.
- Có thể đổi mã màu `hex`, đặt trong dấu nháy kép. Giữ nguyên các khóa `match`, `mismatch`, `ocr_fallback`, `similarity`.
- Nếu bỏ `filename`, code dùng tên input cộng `suffix` (mặc định `_align`) và `.tsv`. Nếu có `filename`, `suffix` không được sử dụng.
- Nếu bỏ `directory`, kết quả được lưu cạnh CSV input. File trùng tên sẽ được ghi đè.

### Chạy thử và chạy toàn bộ

```yaml
processing:
  verbose: true
  show_progress: true

quick_test: true
test_limit: 10
```

`quick_test: true` chỉ căn chỉnh `test_limit` dòng đầu. Đặt `quick_test: false` để chạy toàn bộ bằng cùng lệnh. `verbose` bật log; `show_progress` bật thông tin từng dòng khi `verbose` cũng bật.

Trong chế độ chạy thử, output vẫn chứa tất cả dòng của input: các dòng ngoài giới hạn giữ văn bản gốc và được đánh dấu `not_processed` trong JSON.

## 5. Kết quả xuất ra

Với `filename: ket_qua.tsv`, thư mục output có:

| File | Nội dung |
| --- | --- |
| `ket_qua.tsv` | Kết quả thường, phân cách bằng tab, encoding UTF-8 có BOM. |
| `ket_qua.xlsx` | Cùng dữ liệu ở định dạng Excel, không tô trạng thái căn chỉnh. |
| `ket_qua_color.xlsx` | Cùng dữ liệu, tô màu từng vị trí trong hai cột văn bản chính. |
| `statistic.json` | Định nghĩa chỉ số, tổng hợp và thống kê từng dòng. |

Các bảng chỉ chứa cột có trong input, theo thứ tự: `ID`, `HanNom`, `DichAm`, `Fallback`, `Bbox` (hoặc tên cột đã cấu hình). Không thêm cột mã màu hay số lỗi vào bảng.

Tên cột được giữ nguyên; nội dung hai cột chính có thể được căn chỉnh:

```text
Trước: HanNom = 漢    ; DichAm = hán tự
Sau:   HanNom = 漢_   ; DichAm = hán tự
```

`_` biểu thị thiếu phần tử ở phía đó. Chữ chính có thể được thay bằng chữ từ Fallback hoặc từ điển tương tự. `ID`, `Fallback`, `Bbox` được giữ lại.

| Màu mặc định | Ý nghĩa |
| --- | --- |
| Đen | Chữ chính khớp từ điển. |
| Đỏ | Chưa khớp hoặc có khoảng trống `_`. |
| Xanh lá | Thay chữ thành công nhờ Fallback. |
| Xanh dương | Thay chữ thành công nhờ danh sách chữ tương tự. |

JSON gồm `definitions`, `summary`, `rows`. Các chỉ số chính:

| Khóa | Ý nghĩa |
| --- | --- |
| `alignment_positions` | Số vị trí sau căn chỉnh, gồm cả khoảng trống. |
| `primary_match_count` | Số vị trí chữ chính khớp. |
| `fallback_count` | Số vị trí khớp nhờ Fallback. |
| `similarity_count` | Số vị trí khớp nhờ chữ tương tự. |
| `hannom_error_count` | Số vị trí còn sai/thiếu/thừa sau khi thử sửa. |
| `fallback_error_count` | Số lỗi khi căn chỉnh riêng Fallback với dịch âm, có dùng similarity; `null` nếu không có dữ liệu Fallback. |
| `match_count`, `match_rate` | Số vị trí khớp và tỷ lệ khớp, tính cả vị trí sửa thành công. |
| `mismatch_rate` | Tỷ lệ vị trí chưa khớp, trong `summary` và từng dòng đã xử lý. |

`summary` còn có số dòng input, số dòng được xét/đã xử lý/bỏ qua/chưa xử lý. Mỗi phần tử `rows` có `row_index` bắt đầu từ 0, `ID` (hoặc tên đã cấu hình) và `Bbox` nếu có. Trạng thái: `processed`, `skipped_empty` (thiếu văn bản), `not_processed` (ngoài giới hạn chạy thử).

Tên khóa thống kê như `hannom_error_count` là cố định, không đổi theo tên cột YAML. Tỷ lệ khớp là mức khớp từ điển sau sửa, không phải độ chính xác OCR gốc được kiểm chứng độc lập.

## 6. Cách chọn chữ thay thế và giới hạn

Sau khi Levenshtein chọn đường căn chỉnh, với mỗi cặp chữ–tiếng:

1. Chữ chính khớp từ điển → giữ nguyên.
2. Nếu không, thử chữ cùng chỉ số trong Fallback → thay nếu khớp.
3. Nếu vẫn không, tìm chữ tương tự chữ chính có phiên âm phù hợp → thay nếu tìm thấy.
4. Nếu không có lựa chọn, giữ chữ chính và đánh dấu không khớp.
