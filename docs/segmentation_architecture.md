# Kiến trúc Phân đoạn 3 Cấp (3-Level Segmentation Architecture)

## 1. Tổng quan kiến trúc

Kiến trúc xử lý corpus Hán - Việt được cấu trúc thành ba cấp phân đoạn độc lập, hỗ trợ cả luồng **Single-Stream Qwen VLM** (khuyến nghị) lẫn luồng Dual-Stream truyền thống:

1. **Phân đoạn Tài liệu (Document Segmentation)**
2. **Phân đoạn Lớp / Đoạn (Layer / Paragraph Segmentation)**
3. **Phân đoạn Câu (Sentence Segmentation)**

Quy trình dữ liệu chuẩn cho Single-Stream:

```
OCR Unified XML (03_ocr/ocr_raw/raw.xml)
   │
   ▼
[1] Document Segmentation (src/segmentation/documents.py)
   │ ──▶ 04_segmentation/documents.xml
   │
   ▼
[2] Layer Segmentation - State Machine (src/segmentation/layers.py)
   │ ──▶ 04_segmentation/layers/<layer>.xml (han, am, nghia, tho)
   │ ──▶ 04_segmentation/section_headings.xml (các dòng tiêu đề mục)
   │
   ▼
[3] Structural Cleaning (src/cleaning/pipeline.py --structural-only)
   │ ──▶ 05_cleaning/structural/<layer>.xml
   │ ──▶ 05_cleaning/cleaning_audit.xml, footnotes.xml...
   │
   ▼
[4] Sentence Segmentation (src/segmentation/sentences.py)
   │ ──▶ 04_segmentation/sentences/<layer>.xml (bản ghi câu độc lập)
   │
   ▼
[5] Sentence-level Cleaning (src/cleaning/sentence_cleaner.py)
   │ ──▶ 05_cleaning/<layer>.xml
   │ ──▶ 05_cleaning/<layer>.txt
   │
   ▼
[6] Validation (src/validation/validate.py)
   │ ──▶ 05_cleaning/validation_report.json
   │
   ▼
[7] Alignment (src/alignment/align.py)
   │ ──▶ 06_alignment/<pair>.xml
   │
   ▼
[8] Export (src/alignment/export.py)
     ──▶ 07_export/*.tsv, *.xlsx
```

---

## 2. Chi tiết phân đoạn Single-Stream

### Cấp 1: Phân đoạn Tài liệu Single-Stream (Document Segmentation)
- **Module**: `src/segmentation/documents.py` (`load_unified_stream`, `segment_documents_unified`)
- **Nguyên tắc**: Đọc luồng dòng duy nhất từ `03_ocr/ocr_raw/raw.xml`. Không cần phân tách primary/secondary writing system (`chi_tra` vs `vie`).
- **Nhận diện ranh giới**:
  - Dựa trên quy ước tiêu đề đánh số `numbered_heading` (ví dụ: `^\\s*(\\d{1,3})\\s*[.．﹒·。]\\s+`).
  - Hoặc danh sách regex `segmentation.document.start_patterns`.
  - Hỗ trợ tài liệu kéo dài nhiều trang và nhiều tài liệu trên cùng một trang.
  - Phân biệt chính xác giữa tiêu đề tài liệu và số thứ tự của chú thích dưới chân trang (`numbered footnotes`).
- **Đầu ra**: `04_segmentation/documents.xml` (danh sách tài liệu, `document_id` ổn định, ví dụ `CPO_19.001`).

### Cấp 2: Phân đoạn Lớp Tuần Tự (Sequential Layer Segmentation State Machine)
- **Module**: `src/segmentation/layers.py` (`assign_document_unified`)
- **Nguyên tắc**: Trong một tài liệu, các lớp nội dung xuất hiện theo thứ tự cấu trúc logic:
  1. `han`: Nội dung Hán văn nguyên bản (mở đầu tài liệu, không phụ thuộc tiêu đề).
  2. `am`: Phiên âm Hán - Việt, mở đầu bằng tiêu đề mục `PHIÊN ÂM`.
  3. `nghia`: Dịch nghĩa, mở đầu bằng tiêu đề mục `DỊCH NGHĨA`.
  4. `tho`: Dịch thơ (tùy chọn), mở đầu bằng tiêu đề mục `DỊCH THƠ`.
  5. `end_patterns`: Ví dụ `CHÚ THÍCH` đóng lớp thơ hoặc nghĩa.
- **Tách Tiêu Đề Mục (Section Headings Separation)**:
  - Khi một dòng khớp với tiêu đề của lớp có `heading_mode=True` (như `am`, `nghia`, `tho`), dòng đó được tách riêng vào `04_segmentation/section_headings.xml`.
  - Nội dung của lớp chỉ chứa các câu văn thực tế, không bị nhiễm các từ khoá tiêu đề.
  - Đối với lớp `han` (không bật `heading_mode`), các dòng chữ Hán của văn bản được giữ nguyên vẹn.
- **Đầu ra**:
  - `04_segmentation/layers/han.xml`
  - `04_segmentation/layers/am.xml`
  - `04_segmentation/layers/nghia.xml`
  - `04_segmentation/layers/tho.xml` (tùy chọn)
  - `04_segmentation/section_headings.xml`
  - `04_segmentation/review_required.tsv` (các dòng nghi vấn hoặc chưa phân lớp)

---

## 3. Lược Đồ XML & Truy Vết Nguồn Dòng Gốc (Provenance)

### 3.1. Phân đoạn Lớp (`04_segmentation/layers/<layer>.xml`)
Mỗi đoạn văn bản mang định danh truy vết trực tiếp về dòng OCR thô:

```xml
<?xml version='1.0' encoding='utf-8'?>
<root>
    <FILE ID="CPO_19">
        <LAYER NAME="han">
            <SEGMENT ID="CPO_19.001.P0015.S001" DOCUMENT_ID="CPO_19.001" PAGE="15" BBOX="272,887,2200,920" CONFIDENCE="0.95" SOURCE_IDS="P0015.L001">夫道至虚，四大理，而有法门，妙群域。</SEGMENT>
            <SEGMENT ID="CPO_19.001.P0015.S002" DOCUMENT_ID="CPO_19.001" PAGE="15" BBOX="272,930,2200,965" CONFIDENCE="0.98" SOURCE_IDS="P0015.L002">若其巧能利物，度脱无量，何吕不见真形耶？</SEGMENT>
        </LAYER>
    </FILE>
</root>
```

### 3.2. Tiêu Đề Mục Được Tách Riêng (`04_segmentation/section_headings.xml`)
```xml
<?xml version='1.0' encoding='utf-8'?>
<root>
    <FILE ID="CPO_19">
        <HEADING ID="CPO_19.001.P0015.H001" DOCUMENT_ID="CPO_19.001" LAYER="am" PAGE="15" BBOX="272,1400,1000,1430" SOURCE_IDS="P0015.L005">PHIÊN ÂM</HEADING>
        <HEADING ID="CPO_19.001.P0015.H002" DOCUMENT_ID="CPO_19.001" LAYER="nghia" PAGE="15" BBOX="272,1700,1000,1730" SOURCE_IDS="P0015.L012">DỊCH NGHĨA</HEADING>
    </FILE>
</root>
```

### 3.3. Phân đoạn Câu (`04_segmentation/sentences/<layer>.xml`)
```xml
<?xml version='1.0' encoding='utf-8'?>
<root>
    <FILE ID="CPO_19">
        <LAYER NAME="am">
            <SENTENCE ID="CPO_19.am.00001" DOCUMENT_ID="CPO_19.001" PAGES="15" SEGMENT_IDS="CPO_19.001.P0015.S003" SOURCE_IDS="P0015.L006" FLAGS="">Phù Đạo chí hư, tứ đại lý thường...</SENTENCE>
        </LAYER>
    </FILE>
</root>
```

Chế độ tách câu (`--split`, mặc định theo lớp):
- `han`: `auto`. Theo từng `DOCUMENT_ID`: tài liệu có < 1 dấu kết câu (`。！？；`) mỗi 4 dòng (thơ không
  chấm câu) thì mỗi dòng là một câu; ngược lại tách theo dấu câu. Không có `auto`, thơ Hán bị gộp cả bài
  thành một câu trong khi phiên âm tách theo câu thơ, nên dóng `han-am` hỏng.
- `tho`: `line`; các lớp khác: `punct`. `punct`/`line` vẫn chọn tay được cho mọi lớp.
- Khi tách xong `han` hoặc `am` mà lớp kia đã có, tài liệu có số câu han/am lệch > 30% bị ghi cảnh báo
  (và vào `stats.han_am_mismatch_documents` trong metadata).

Bước dóng hàng tra từ điển âm Hán-Việt: chữ KHÔNG có trong từ điển (thường là giản thể OCR đọc nhầm) được
thử lại ở dạng phồn thể (OpenCC `s2t`, `pip install opencc`). Chỉ dùng khi tra; văn bản xuất ra không đổi.

### Hai luồng han.xml / vie.xml (`segmentation.ocr_streams = "han_vie"`)
Bật trong config (hoặc `--ocr-streams han_vie`); mặc định tắt, chế độ raw.xml và chi_tra.xml/vi.xml không đổi.
`src/segmentation/streams.py`:
1. Đọc `03_ocr/ocr_raw/han.xml` (paddlevl) và `vie.xml` (qwen); source_id `han.P0015.L003` / `vie.P0015.L003`.
   Dòng Hán dùng `RAW_TEXT` (giữ "1." của tiêu đề có số) nếu dòng gốc không có chữ cái Latin.
2. Trộn theo trang rồi theo MÉP TRÊN bbox (merge ổn định, mỗi luồng giữ thứ tự riêng). Không dùng tâm bbox:
   Qwen gộp nhiều dòng in vào một dòng cao, tâm rơi xuống dưới tiêu đề Hán đứng sau.
3. Ranh giới tài liệu: mỗi khối Hán >= `document.min_han_block_lines` (2) dòng đứng sau phần Việt mở tài liệu
   (`document.start_on_han_block`, mặc định true; false = chỉ start_patterns, vẫn giới hạn ở dòng đầu khối
   Hán). Khối Hán 1 dòng (chữ Hán trích trong chú thích) không mở tài liệu. Tiêu đề chạy (lặp >= 3 trang) bị bỏ qua.
4. Gán lớp bằng máy trạng thái unified, thêm:
   - lớp han chỉ nhận dòng luồng han, am/nghia/tho chỉ nhận dòng luồng vie (lọc TRƯỚC khi trích metadata);
   - `implicit_after_han` ("am"): phần Việt ngay sau khối Hán mà không có tiêu đề mục là phiên âm;
   - `implicit_title_next` ({"am": "nghia"}): tiêu đề viết hoa toàn bộ sau khi âm đã có dòng nội dung (có
     chữ thường) mở nghĩa, khi OCR làm mất chữ "DỊCH NGHĨA";
   - `notes_after_attribution` (mặc định []; CPO_20 dùng ["am"]): sau dòng nguồn "Trích ..." là chú thích.
   Mọi chuyển lớp ngầm ghi review `implicit_layer_start`.
   - `am_detection` (mặc định tắt; CPO_20 bật): phần am MỞ NGẦM mà không khớp cách đọc Hán–Việt của chữ Hán
     (`src/segmentation/am_detect.py`, `min_match` 0,35) chuyển sang nghia; phần sau tiêu đề PHIÊN ÂM tường minh
     giữ nguyên. Review `am_reassigned_to_nghia`.
   - `document_overrides` action `verse_lines` (`verse_prefix`, tuỳ chọn `count`): bài có lời dẫn văn xuôi rồi bài thơ
     không chấm câu cuối dòng; các dòng Hán từ `verse_prefix` có cờ `verse_line`, bước tách câu tách riêng từng dòng
     đó (lời dẫn vẫn theo dấu câu), câu giữ cờ; aligner `tho` dóng phần thơ theo vị trí (CPO_18 .014, .015).
   - `document_overrides`: ghi đè theo TRANG BẮT ĐẦU của tài liệu, bắt buộc có `reason`
     (`src/segmentation/overrides.py`): `exclude` (ra khỏi lớp dóng) / `notes` (vùng chú thích), tuỳ chọn
     `layers`, `implicit_am_only`, `han_prefix`. Mỗi dòng bị gỡ có review `override_excluded`/`override_note`;
     ghi đè không khớp tài liệu nào thì log cảnh báo. Action `continue` (bắt buộc `han_prefix`): khối Hán bắt đầu
     ở trang đó KHÔNG mở tài liệu mới, dòng của nó thuộc tài liệu trước (chữ Hán trích trong khảo dị >= 2 dòng;
     CPO_18 tr.358-359 từng tách DỊCH NGHĨA/DỊCH THƠ của Đề lữ sấn sang tài liệu khác). Áp ở bước tìm ranh giới
     (`overrides.suppressed_starts`), review `document_override`.
   - `running_header_edge_only` (mặc định false; CPO_19 bật): dòng lặp >= 3 trang chỉ là tiêu đề chạy khi nằm trong
     2 dòng đầu/cuối trang. CPO_19 in "LẠI MỘT ĐẠO(1)" giữa trang ở đầu phần dịch của nhiều bức thư; coi là tiêu đề
     chạy thì không mở được nghĩa khi thiếu "DỊCH NGHĨA" (CPO_19.189 tr.442). Không bật cho CPO_18: tên tác giả viết
     hoa lặp giữa trang ("LÝ MIỄU") khi đó mở nhầm lớp nghĩa (gold CPO_18 0,862 -> 0,763).
   - `am_detection.split_lines` (mặc định tắt): phần DỊCH dính vào cuối lớp am khi OCR mất nhãn "Dịch nghĩa:" ->
     nghia (`am_detect.split_point`: 2 dòng liền >= 6 âm tiết khớp cách đọc Hán–Việt < 0,55, đã đủ 80% số chữ Hán,
     phần trước khớp >= 0,6; bỏ qua tiêu đề chạy, mục chú thích). Review `am_tail_split_to_nghia`.
   - `verse_tho_split` (mặc định tắt): bài thơ không có lớp tho mà nghia >= 1,6 x số dòng thân am và phần đuôi là câu
     thơ ngắn (<= 12 âm tiết) -> phần đuôi sang tho. Review `nghia_tail_split_to_tho`. Điểm cắt lùi tối đa 2 dòng khi
     dòng ngay trước có số âm tiết thuộc khuôn của phần thơ (một dòng OCR nghĩa chứa hai câu dịch, CPO_20 tr.42).
   - Chú thích không số KHÔNG cắt khối thơ (`layers.in_verse_block`, 2026-11-29): dòng "Thuật ngữ: ..." chỉ là mục chú
     thích khi lớp đang mở chưa ở trong khối thơ (>= 2 dòng gần nhất <= 12 âm tiết và dòng này trùng số âm tiết một
     trong 4 dòng gần nhất) hoặc lớp đã đủ số dòng Hán của bài. CPO_20.193 tr.753 "Tú phu: người trung thần," từng cắt
     10/13 dòng thơ. Review `unnumbered_note_in_verse_kept`.
   - `note_entry_ends` (mặc định []; CPO_20 dùng ["am", "nghia", "tho"]): mục chú thích cuối trang kết thúc lớp tới
     hết trang. Nhận "1. Thuật ngữ: ...", "(65) Thuật ngữ: ...", và mục KHÔNG số "Thuật ngữ: ..." khi thuật ngữ dài
     2-6 từ và đã xuất hiện trong lớp âm trước đó của tài liệu. Review `unnumbered_note_entry`.
   - Tiêu đề khối ghi chú (KHẢO DỊ/CHÚ THÍCH/NGUYÊN CHÚ) kết thúc mọi lớp Việt đang mở, kể cả lớp không có nó trong
     `end_patterns` (CPO_19 tr.79-80: mất "DỊCH NGHĨA", khảo dị từng bị gán vào am rồi sang nghia). Review
     `note_heading_closed_layer`.
   - Tiêu đề viết hoa mở lớp ngầm dài tối đa 24 từ (`UPPER_TITLE_MAX_WORDS`; trước đây 12 từ làm mất cả lớp nghĩa
     của CPO_20.022 có tiêu đề dịch 19 từ).
5. Cảnh báo: hai luồng khác phạm vi trang, tài liệu có Hán mà không có âm (và ngược lại), dòng han nằm ngoài
   khoảng trang của tài liệu (`metadata.json` -> `segmentation.ocr_streams`).

Metadata lớp han: dòng trông như tiêu đề mà dòng kế tiếp cũng vậy và cùng số chữ Hán (4..7) là câu thơ, không
gom vào tiêu đề (thơ không chấm câu).

Vùng tiêu đề Hán theo bbox (`segmentation.layers.han.title_zone`, vd `{"thin_ratio": 0.75, "tall_ratio": 1.3}`;
CPO_19, CPO_20 bật, CPO_18 không): tiêu đề in chữ to bị paddlevl đọc thành một dòng CAO (> 1,3 x trung vị chiều cao
dòng Hán của tài liệu) hoặc xẻ một dòng in thành hai dòng OCR chồng mép, ít nhất một dòng MỎNG (< 0,75 x trung vị),
chữ thường là rác ("4 谒關留贈潘御史" + ".边陲田相相何又"). Các dòng liên tiếp từ đầu tài liệu thoả điều kiện (tối đa
4) là tiêu đề bắt buộc (`layers.han_title_zone` -> `classify_leading_block(forced_title_ids=...)`): không bị
`_limit_han_title` trả về chính văn, không bị coi là câu thơ, không làm tác giả. Review `han_title_zone_line`.
Trước đây (duyệt 1-0, 2026-11-28) 33/34 dòng tiêu đề lọt thân bài của CPO_19 và 34/44 của CPO_20 thuộc loại này.
Không bật cho CPO_18 (văn xuôi, dòng mỏng ở đầu bài là chữ thật). Tách câu `am` mặc định `auto`: văn vần (>= 75% dòng <= 12 âm tiết có dấu
cuối dòng) tách theo dòng, văn xuôi theo dấu câu.

### 3.4. Bảng Thuộc Tính Chuẩn

| Thuộc tính | Ý nghĩa | Ví dụ Single-Stream | Ví dụ Legacy Dual-Stream |
|---|---|---|---|
| `ID` | Định danh bản ghi | `CPO_19.am.00001` | `CPO_18.am.00001` |
| `DOCUMENT_ID` | Mã tài liệu cha | `CPO_19.001` | `CPO_18.001` |
| `SOURCE_IDS` | ID dòng OCR thô ban đầu | `P0015.L001` | `chi_tra.P205.L004`, `vie.P205.L005` |
| `SEGMENT_IDS` | ID phân đoạn đóng góp | `CPO_19.001.P0015.S001` | `CPO_18.001.P205.S002` |
| `PAGES` | Trang nguồn | `15` | `205` |

---

## 4. Cấu Hình State Machine Trong Pipeline

Cấu hình mẫu trong tệp JSON:
```json
{
  "segmentation": {
    "document": {
      "numbered_heading": {
        "enabled": true,
        "pattern": "^\\s*(\\d{1,3})\\s*[.．﹒·。]\\s+"
      }
    },
    "layers": {
      "han": {
        "description": "Nội dung Hán văn chính"
      },
      "am": {
        "heading_mode": true,
        "start_patterns": ["^[lI|]?\\s*PHIÊN ÂM"],
        "end_patterns": ["^[lI|]?\\s*DỊCH NGHĨA", "^[lI|]?\\s*DỊCH THƠ", "^[lI|]?\\s*CHÚ THÍCH"]
      },
      "nghia": {
        "heading_mode": true,
        "start_patterns": ["^[lI|]?\\s*DỊCH NGHĨA"],
        "end_patterns": ["^[lI|]?\\s*DỊCH THƠ", "^[lI|]?\\s*CHÚ THÍCH"]
      },
      "tho": {
        "optional": true,
        "heading_mode": true,
        "start_patterns": ["^[lI|]?\\s*DỊCH THƠ"],
        "end_patterns": ["^[lI|]?\\s*CHÚ THÍCH"]
      }
    }
  }
}
```
