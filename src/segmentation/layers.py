"""Gán dòng của MỘT tài liệu vào các lớp (han/am/nghia) bằng state machine cấu hình.

- `segmentation.layers.<layer>.source`: writing system nguồn (chi_tra|vie).
- `start_patterns` / `end_patterns`: heading mở/đóng đoạn; heading KHÔNG vào dòng chính
  nhưng được giữ trong `section_headings` (metadata) cùng source_ids/pages.
- Không cấu hình pattern cho system chỉ có một lớp -> toàn bộ system thuộc lớp đó
  (`han` mặc định chi_tra; `am`/`nghia` mặc định vie).
- Dòng không gán được, thiếu heading, chồng lấn -> review; không đoán lặng lẽ.
- Metadata tiêu đề/tác giả/quy trách chạy SAU khi gán lớp, trên dòng đầu của từng lớp,
  dùng lại `src.cleaning.metadata.classify_leading_block` (một nguồn logic duy nhất).
"""

from __future__ import annotations

import re
import unicodedata

from src.cleaning.metadata import classify_leading_block
from src.cleaning.model import MetadataConfig, RawLine
from src.segmentation.documents import review_row
from src.segmentation.model import Document, DocumentLayers, LayerLine, OcrLine
from src.segmentation.overrides import VERSE_LINE_FLAG
from src.segmentation.patterns import (
    DEFAULT_HEADING_PREFIX,
    Matcher,
    compile_matcher,
    compile_patterns,
    matched_labels,
    matches,
)

DEFAULT_SOURCE = {"han": "chi_tra", "am": "vie", "nghia": "vie", "tho": "vie"}

# Mục chú thích đầu dòng: "1. Nguyên dẫn: ...", "2) Y đài: ...", "(65) Dư Nhượng: ..." (số 1-3 chữ số có dấu chấm/
# ngoặc đóng hoặc nằm trong ngoặc, thuật ngữ ngắn, dấu hai chấm). Dạng "(65)" là cách in chú thích của CPO_18.
NOTE_ENTRY_RE = re.compile(r"^\s*(?:\(\s*\d{1,3}\s*\)|\d{1,3}\s*[.)])\s*[^\d\s][^:：]{0,40}[:：]\s*\S")

# Mục chú thích KHÔNG có số (OCR làm mất "1." hoặc sách không đánh số, CPO_20 tr.86/236/634):
# "Lương triều: Hai triều; ...", "Đinh Hồ long khứ: Vua Hoàng Đế ...". Chỉ nhận khi thuật ngữ 2..6 từ, viết hoa chữ
# đầu, không phải lời dẫn ("... nói rằng:"), và ĐÃ XUẤT HIỆN trong lớp PHIÊN ÂM trước đó của tài liệu (chú thích
# giải nghĩa từ của nguyên văn). Chỉ so với âm, không so với nghĩa: "Ngươi chẳng thấy: ..." lặp lại trong lớp nghĩa
# của bài hành (CPO_19) không bao giờ bị tính. "Đáp: ..." (1 từ), "Kính thấy ... đài hạ: ..." (> 6 từ) cũng không.
NOTE_TERM_RE = re.compile(r"^\s*([^\W\d_][^:：.;!?()\"“”]{1,60}?)\s*[:：]\s*\S")
# Mục khảo dị khi OCR mất tiêu đề "KHẢO DỊ:" (CPO_19 tr.64, 121): "a. Bản A.117c/1: Nguyên cương.",
# "Bản A.1579: Động nguyên.". Ký hiệu thư viện "A.<số>"/"AVHv.<số>" rất đặc thù, nên luôn áp cho mọi lớp Việt
# (không cần note_entry_ends): dòng này và phần còn lại của trang không gán lớp.
KHAO_DI_ENTRY_RE = re.compile(r"^\s*(?:[a-zđ]\s*[.)]\s*)?Bản\s+(?:A|AVHv|VHv|AHN)\s*\.\s*\d")
NOTE_TERM_MIN_WORDS = 2
NOTE_TERM_MAX_WORDS = 6
_NOTE_TERM_SPEECH_RE = re.compile(r"\b(?:rằng|nói|hỏi|đáp|viết|chép|có câu|thơ|bảo|thưa|tâu|kính)\b", re.IGNORECASE)


def fold_latin(text: str) -> str:
    """Bỏ dấu, chữ thường, đ->d, gộp khoảng trắng: để so thuật ngữ chú thích với văn bản bất chấp lỗi dấu của OCR."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", text))


def unnumbered_note_term(text: str, seen_folded: str) -> str | None:
    """Thuật ngữ nếu dòng là mục chú thích không số mà thuật ngữ đã có trong `seen_folded` (văn bản trước đó, đã
    fold_latin), ngược lại None."""
    m = NOTE_TERM_RE.match(text)
    if not m:
        return None
    term = m.group(1).strip()
    words = term.split()
    if not (NOTE_TERM_MIN_WORDS <= len(words) <= NOTE_TERM_MAX_WORDS) or not term[0].isupper():
        return None
    if _NOTE_TERM_SPEECH_RE.search(term):
        return None
    folded = fold_latin(term)
    return term if folded and f" {folded} " in f" {seen_folded} " else None


VERSE_MAX_SYLLABLES = 12                         # dòng thơ dịch <= 12 âm tiết
VERSE_RECENT_LINES = 4                           # khuôn thơ = số âm tiết của tối đa 4 dòng gần nhất của lớp
VERSE_MIN_RECENT = 2


def syllable_count(text: str) -> int:
    return len(re.findall(r"[^\W\d_]+", text))


def in_verse_block(text: str, recent: list[int], n_layer: int | None = None, n_han: int | None = None) -> bool:
    """Dòng nằm trong khối thơ đang chạy: lớp đã có >= 2 dòng gần nhất đều <= 12 âm tiết, số âm tiết của dòng này
    trùng một trong các dòng đó, và (khi biết) lớp chưa đủ số dòng Hán của bài (`n_layer` < `n_han`: bản dịch chưa hết
    bài; đủ rồi thì dòng "Thuật ngữ: ..." sau đó là chú thích, vd CPO_20.114 "Lạp Đinh: Tên núi thuộc Nghệ An,").
    Dùng để chặn luật chú thích không số cắt câu thơ dạng "Tú phu: người trung thần," (CPO_20.193 tr.753, thuật ngữ
    "Tú Phu" có trong lớp âm)."""
    if n_layer is not None and n_han is not None and n_layer >= n_han:
        return False
    tail = recent[-VERSE_RECENT_LINES:]
    if len(tail) < VERSE_MIN_RECENT or any(n > VERSE_MAX_SYLLABLES for n in tail[-VERSE_MIN_RECENT:]):
        return False
    return syllable_count(text) in set(tail)


# Tiêu đề khối ghi chú kết thúc lớp nghia, so khớp mờ theo lỗi OCR thường gặp: KHẢO DỊ / KHÁO DỊ / KHAO DI /
# KHẢO DỊC (CPO_19), NGUYÊN CHÚ, CHÚ THÍCH; phải theo sau là ':' hoặc hết dòng, được phép có nội dung cùng dòng
# ("KHẢO DỊC: a. Bản A.404: ..."). Tắt bằng `segmentation.layers.nghia.note_heading_end: false`.
NOTE_HEADING_RE = re.compile(
    r"^(?:[lI|]\s+)?(?:KH[ẢAÁÃẠÀ]O\s*D[ỊIÍÌĨ]C?|NGUY[ÊEỀẾ]N\s+CH[ÚUÙỦ]|CH[ÚUÙ]\s+TH[ÍIÌ]CH)\s*(?:[:：]|$)",
    re.IGNORECASE)


class _NoteHeadingMatcher(Matcher):
    """end_patterns của lớp nghia + NOTE_HEADING_RE (không đòi heading đứng một mình)."""

    def __init__(self, base: Matcher):
        self.base = base
        self.patterns = list(base.patterns) + [NOTE_HEADING_RE]
        self.heading, self.prefix = base.heading, base.prefix

    def __len__(self) -> int:              # "có end_patterns cấu hình không" giữ nguyên nghĩa cũ (luật review)
        return len(self.base)

    def matches_probe(self, probe: str) -> bool:
        return (self.base.matches_probe(probe) or bool(NOTE_HEADING_RE.match(probe))
                or fuzzy_note_heading(probe))


# So khớp mờ tiêu đề mục (OCR hay sai: "DỊCH THOẠI:", "DỊCH NHĨA:", "Phần âm:", "CHÚ TÍCH:"): sau khi bỏ dấu, khoảng
# cách sửa tới tiêu đề chuẩn <= 2 (tiêu đề >= 8 chữ cái) hoặc <= 1. Chỉ xét dòng <= 3 từ và kết thúc bằng ":" hoặc viết
# hoa toàn bộ, để câu thân văn ngắn ("Đích thị") không bị coi là tiêu đề. "Dịch phú" là tiêu đề hợp lệ của lớp tho.
SECTION_HEADINGS = {"am": ("phien am",), "nghia": ("dich nghia",), "tho": ("dich tho", "dich phu")}
NOTE_HEADINGS = ("chu thich", "khao di", "nguyen chu")
FUZZY_HEADING_MAX_WORDS = 3


def _fold_heading(text: str) -> str | None:
    t = unicodedata.normalize("NFC", text).strip()
    colon = t.endswith((":", "："))
    t = t.rstrip(":： .")
    letters = [c for c in t if c.isalpha()]
    if not letters or len(t.split()) > FUZZY_HEADING_MAX_WORDS or not (colon or all(c.isupper() for c in letters)):
        return None
    t = unicodedata.normalize("NFD", t.lower().replace("đ", "d"))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", t)).strip() or None


def _edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _fuzzy_match(text: str, canon: dict[str, tuple[str, ...]]) -> str | None:
    folded = _fold_heading(text)
    if not folded:
        return None
    scored = sorted((_edit_distance(folded, c), key) for key, cs in canon.items() for c in cs
                    if _edit_distance(folded, c) <= (2 if len(c.replace(" ", "")) >= 7 else 1))
    if not scored or (len(scored) > 1 and scored[0][0] == scored[1][0] and scored[0][1] != scored[1][1]):
        return None
    return scored[0][1]


def fuzzy_section_layer(text: str, layers) -> str | None:
    """Lớp (am/nghia/tho) mà dòng là tiêu đề mục mở lớp, theo so khớp mờ; None nếu không phải."""
    canon = {k: v for k, v in SECTION_HEADINGS.items() if k in layers}
    return _fuzzy_match(text, canon) if canon else None


def fuzzy_note_heading(text: str) -> bool:
    """Dòng là tiêu đề khối ghi chú (CHÚ THÍCH/KHẢO DỊ/NGUYÊN CHÚ) theo so khớp mờ."""
    return _fuzzy_match(text, {"note": NOTE_HEADINGS}) is not None


def _compile_layer_matcher(layer_cfg: dict, kind: str, name: str):
    matcher = _compile_layer_matcher_base(layer_cfg, kind, name)
    if kind == "end_patterns" and name.endswith(".nghia.end_patterns") and layer_cfg.get("note_heading_end", True):
        return _NoteHeadingMatcher(matcher)
    return matcher


def _compile_layer_matcher_base(layer_cfg: dict, kind: str, name: str):
    case_sensitive = bool(layer_cfg.get("case_sensitive", False))
    mode = layer_cfg.get("heading_mode")
    heading = bool(mode) if not isinstance(mode, dict) else mode.get("enabled", True)
    if not heading:
        return compile_matcher(layer_cfg.get(kind), name, case_sensitive)
    prefix = layer_cfg.get("heading_prefix_pattern", DEFAULT_HEADING_PREFIX)
    if isinstance(mode, dict) and "prefix_pattern" in mode:
        prefix = mode["prefix_pattern"]
    return compile_matcher(layer_cfg.get(kind), name, case_sensitive,
                           heading=True, prefix_pattern=prefix or None)


def metadata_config(layer: str, layer_cfg: dict, meta_cfg: dict) -> MetadataConfig:
    merged = {k: v for k, v in (meta_cfg or {}).items()
              if k not in ("enabled", "exclude_from_main_text", "layers")}
    merged = {**merged, **(meta_cfg or {}).get("layers", {}).get(layer, {})}
    local = layer_cfg.get("metadata") if isinstance(layer_cfg.get("metadata"), dict) else {}
    merged = {**merged, **local}
    for key in ("title_patterns", "author_patterns", "attribution_patterns",
                "author_max_tokens", "author_max_len", "exclude_from_main_text"):
        if key in layer_cfg:
            merged[key] = layer_cfg[key]
    enabled = (meta_cfg or {}).get("enabled", True) and layer_cfg.get("enabled", True)
    enabled = enabled and layer_cfg.get("metadata", True) is not False
    return MetadataConfig(
        enabled=bool(enabled),
        exclude_from_main_text=merged.get("exclude_from_main_text",
                                          (meta_cfg or {}).get("exclude_from_main_text", True)),
        title_patterns=list(merged.get("title_patterns") or []),
        author_patterns=list(merged.get("author_patterns") or []),
        attribution_patterns=list(merged.get("attribution_patterns") or []),
        author_max_tokens=int(merged.get("author_max_tokens", 4)),
        author_max_len=int(merged.get("author_max_len", 24)),
    )


def _heading(work_id: str, doc: Document, layer: str, kind: str, line: OcrLine) -> dict:
    return {"work_id": work_id, "document_id": doc.id, "layer": layer, "kind": kind,
            "text": line.text, "page": line.page, "bbox": line.bbox,
            "writing_system": line.writing_system,
            "source_ids": [line.source_id]}


def assign_document(work_id: str, doc: Document, layer_cfg: dict, meta_cfg: dict
                    ) -> DocumentLayers:
    review: list[dict] = []
    headings: list[dict] = []
    grouped: dict[str, list[OcrLine]] = {}
    sources = {name: (lc.get("source") or DEFAULT_SOURCE.get(name, "vie"), lc)
               for name, lc in layer_cfg.items()}
    by_system: dict[str, list[str]] = {}
    for name, (ws, _) in sources.items():
        by_system.setdefault(ws, []).append(name)

    for ws, names in by_system.items():
        lines = doc.lines.get(ws, [])
        if not lines:
            continue
        starts = {n: _compile_layer_matcher(
            layer_cfg[n], "start_patterns", f"segmentation.layers.{n}.start_patterns")
                  for n in names}
        ends = {n: _compile_layer_matcher(
            layer_cfg[n], "end_patterns", f"segmentation.layers.{n}.end_patterns")
                for n in names}
        default = names[0] if len(names) == 1 and not starts[names[0]] else None
        current: str | None = None
        started: set[str] = set()
        for ln in lines:
            starts_hit = matched_labels(starts, ln.text)
            ends_hit = matched_labels(ends, ln.text)
            if len(starts_hit) > 1:
                review.append(review_row(work_id, doc.id, ws, "layer_overlap",
                                         [ln.page], ln.text, [ln.source_id]))
            if starts_hit:
                target = starts_hit[0]
                if ends_hit:
                    for n in ends_hit:
                        if n != target:
                            headings.append(_heading(work_id, doc, n, "end", ln))
                    if current not in (None, target) and current not in ends_hit:
                        review.append(review_row(work_id, doc.id, current,
                                                 "missing_end_heading", [ln.page], ln.text,
                                                 [ln.source_id]))
                elif current and current != target:
                    review.append(review_row(work_id, doc.id, current,
                                             "missing_end_heading", [ln.page], ln.text,
                                             [ln.source_id]))
                current = target
                started.add(target)
                headings.append(_heading(work_id, doc, target, "start", ln))
                continue
            if ends_hit:
                target = current if current in ends_hit else ends_hit[0]
                if current is None:
                    review.append(review_row(work_id, doc.id, target,
                                             "missing_start_heading", [ln.page], ln.text,
                                             [ln.source_id]))
                headings.append(_heading(work_id, doc, target, "end", ln))
                if current in ends_hit:
                    current = None
                continue
            target = current or default
            if target is None:
                review.append(review_row(work_id, doc.id, ws, "unassigned_line",
                                         [ln.page], ln.text, [ln.source_id]))
                continue
            grouped.setdefault(target, []).append(ln)
        for n in names:
            optional = bool(layer_cfg[n].get("optional"))
            if starts[n] and n not in started and not optional:
                review.append(review_row(work_id, doc.id, n, "missing_heading",
                                         doc.pages, ""))
            if ends[n] and n in started and current == n and not optional:
                review.append(review_row(work_id, doc.id, n, "missing_end_heading",
                                         doc.pages, ""))

    for name, (ws, _) in sources.items():
        optional = bool(layer_cfg[name].get("optional"))
        if ws not in doc.lines:
            if not optional:
                review.append(review_row(work_id, doc.id, name, "missing_source", doc.pages, ws))
        elif name not in grouped and not optional:
            review.append(review_row(work_id, doc.id, name, "missing_layer", doc.pages, ""))

    lines_by_layer: dict[str, list[LayerLine]] = {}
    for layer, items in grouped.items():
        prefix = "S" if layer == "han" else "L"
        ordered = sorted(items, key=lambda x: (x.page, x.index))
        rows = []
        for seq, ln in enumerate(ordered, 1):
            rows.append(LayerLine(
                id=f"{doc.id}.P{ln.page:03d}.{prefix}{seq:03d}", document_id=doc.id,
                layer=layer, page=ln.page, text=ln.text, bbox=ln.bbox,
                confidence=ln.confidence, writing_system=ln.writing_system,
                source_ids=[ln.source_id]))
        lines_by_layer[layer] = rows

    metadata_rows: list[dict] = []
    uncertain: list[dict] = []
    for layer, rows in list(lines_by_layer.items()):
        cfg = metadata_config(layer, layer_cfg[layer], meta_cfg or {})
        raw = [RawLine(id=x.id, page=x.page, text=x.text, raw_text=x.text,
                       source_ids=list(x.source_ids), document_id=x.document_id) for x in rows]
        kept, md = classify_leading_block(raw, cfg, layer, doc.id)
        kept_ids = {r.id for r in kept}
        lines_by_layer[layer] = [x for x in rows if x.id in kept_ids]
        if not lines_by_layer[layer]:
            del lines_by_layer[layer]
        row = md.to_row(work_id, layer)
        metadata_rows.append(row)
        for u in row.get("uncertain", []):
            uncertain.append(u)
            review.append(review_row(work_id, doc.id, layer,
                                     "metadata_uncertain", u.get("pages", []),
                                     u.get("text", ""), u.get("source_ids", [])))

    return DocumentLayers(lines=lines_by_layer, headings=headings,
                          metadata_rows=metadata_rows, uncertain=uncertain, review=review)


# --- UNIFIED (Single-stream) LAYER SEGMENTATION ---

_TITLE_SUFFIX_RE = re.compile(r"\s*[\(\[]\s*\w{1,3}\s*[\)\]]\s*$")


# Tiêu đề dịch viết hoa dài nhất đã gặp: 19 từ ("HỌA TIỂN QUÁN THỊ LÀNG BỘ HÌNH ... Ở HÒA NGHĨA", CPO_20.022); giới
# hạn cũ 12 từ làm mất cả lớp nghĩa của bài đó.
UPPER_TITLE_MAX_WORDS = 24
# Lớp Việt: tiêu đề khối ghi chú (KHẢO DỊ/CHÚ THÍCH/NGUYÊN CHÚ) kết thúc lớp nào đang mở trong số này.
VIE_LAYERS = frozenset({"am", "nghia", "tho"})
SEEN_TEXT_MAX = 200_000                          # giới hạn văn bản tích luỹ để dò thuật ngữ chú thích (tài liệu dài)


def is_upper_title(text: str) -> bool:
    """Dòng tiêu đề Việt viết hoa toàn bộ (vd "LÊN NÚI MẪU TỬ (1)", "THỜ MÙNG MƯA"): >= 2 chữ cái Latin, không
    chữ thường, <= UPPER_TITLE_MAX_WORDS từ, không kết thúc bằng dấu phẩy/chấm phẩy (câu thơ viết hoa nhầm)."""
    probe = _TITLE_SUFFIX_RE.sub("", text.strip())
    letters = [c for c in probe if c.isalpha() and unicodedata.name(c, "").startswith("LATIN")]
    if len(letters) < 2 or any(c.islower() for c in letters):
        return False
    return len(probe.split()) <= UPPER_TITLE_MAX_WORDS and not probe.endswith((",", ";"))


def assign_document_unified(work_id: str, doc: Document, layer_cfg: dict, meta_cfg: dict,
                            keep_line=None, dropped: dict[str, int] | None = None,
                            implicit_next: dict[str, str] | None = None,
                            is_header=None, title_next: dict[str, str] | None = None,
                            notes_after_attribution: set[str] | frozenset[str] = frozenset(),
                            note_entry_ends: set[str] | frozenset[str] = frozenset(),
                            am_detector=None, overrides=(), verse_tho: bool = False) -> DocumentLayers:
    """Gán dòng của MỘT tài liệu vào các lớp (han/am/nghia/tho) từ stream OCR duy nhất.

    - Không phụ thuộc vào 'source' (chi_tra/vie).
    - Duyệt tuần tự các dòng theo thứ tự đọc ban đầu bằng state machine.
    - Tách riêng dòng heading vào `section_headings`.
    - Hỗ trợ các lớp tuỳ chọn (optional: true) và bắt lỗi dòng không gán được vào review.
    - `keep_line(layer, line) -> bool` (tuỳ chọn): bỏ dòng đã gán lớp nhưng không thuộc lớp đó (vd chữ Hán trong
      khảo dị khi chạy hai luồng han/vie), TRƯỚC khi trích metadata; số dòng bỏ cộng vào `dropped[layer]`.
    - `implicit_next` (tuỳ chọn, cần `keep_line`): vd {"han": "am"}. Đang ở lớp han mà gặp dòng không thuộc
      han nhưng thuộc am, và am CHƯA bắt đầu trong tài liệu -> coi như mở lớp am không có tiêu đề mục (sách in
      phần phiên âm ngay sau chữ Hán, không có chữ "PHIÊN ÂM"). Ghi review `implicit_layer_start`.
    - `title_next` (tuỳ chọn), vd {"am": "nghia"}: đang ở am (hoặc vừa rời am để vào chú thích), am đã có ít nhất
      một dòng nội dung KHÔNG viết hoa, gặp dòng tiêu đề viết hoa toàn bộ -> mở lớp kế tiếp (sách in tiêu đề dịch
      "LÊN NÚI MẪU TỬ" mà OCR làm mất chữ "DỊCH NGHĨA"). Review `implicit_layer_start`.
    - `notes_after_attribution` (tuỳ chọn), vd {"am"}: trong lớp đó, sau dòng khớp `attribution_patterns` (dòng
      nguồn "Trích ..."), các dòng tiếp theo là chú thích: không gán lớp cho tới tiêu đề/tiêu đề viết hoa kế tiếp.
    - `note_entry_ends` (tuỳ chọn), vd {"am", "nghia", "tho"}: trong các lớp đó, dòng mục chú thích "1. Thuật ngữ: ..."
      (`NOTE_ENTRY_RE`) mở vùng chú thích cuối trang: nó và các dòng sau trên CÙNG TRANG không gán lớp; sang trang
      mới mà chưa gặp tiêu đề thì lớp cũ chạy tiếp (CPO_20 in chú thích cuối trang không có tiêu đề CHÚ THÍCH,
      audit 2026-11-26). Cũng nhận "(65) Thuật ngữ: ..." và mục KHÔNG số "Thuật ngữ: ..." khi thuật ngữ (2-6 từ) đã có
      trong lớp am trước đó của tài liệu (`unnumbered_note_term`, review `unnumbered_note_entry`).
    - Tiêu đề khối ghi chú (KHẢO DỊ/CHÚ THÍCH/NGUYÊN CHÚ, `NOTE_HEADING_RE`) kết thúc mọi lớp Việt đang mở, kể cả
      lớp không liệt kê nó trong end_patterns (review `note_heading_closed_layer`).
    - Tiêu đề mục tường minh đặt lại số dòng nội dung của lớp đó; dòng `is_header` (tiêu đề chạy, dòng Việt nhiễu)
      không tính là dòng nội dung (CPO_18.005: rác + tiêu đề chạy làm "PHIÊN ÂM:" rồi tiêu đề bài mở nhầm nghia).
    - Dòng bị `keep_line` loại được ghi review `dropped_cross_stream` (từng dòng), không mất dấu.
    - `am_detector` (tuỳ chọn, `src.segmentation.am_detect.AmDetector`): lớp am được MỞ NGẦM (không có tiêu đề
      PHIÊN ÂM) mà không khớp cách đọc Hán–Việt của chữ Hán -> chuyển sang nghia, review `am_reassigned_to_nghia`.
    - `overrides` (tuỳ chọn): ghi đè của config cho tài liệu này (`src.segmentation.overrides`), áp dụng sau cùng.
    """
    review: list[dict] = []
    headings: list[dict] = []
    grouped: dict[str, list[OcrLine]] = {}

    all_lines = doc.all_lines if hasattr(doc, "all_lines") else (
        doc.lines if isinstance(doc.lines, list) else
        sorted([ln for lns in doc.lines.values() for ln in lns], key=lambda x: (x.page, x.index))
    )

    if not all_lines:
        return DocumentLayers(lines={}, headings=[], metadata_rows=[], uncertain=[], review=[])

    names = list(layer_cfg.keys())
    starts = {n: _compile_layer_matcher(
        layer_cfg[n], "start_patterns", f"segmentation.layers.{n}.start_patterns")
        for n in names}
    ends = {n: _compile_layer_matcher(
        layer_cfg[n], "end_patterns", f"segmentation.layers.{n}.end_patterns")
        for n in names}

    # Lớp khởi đầu mặc định: lớp đầu tiên không có start_patterns bắt buộc (thường là 'han')
    default_start = None
    for n in names:
        if not starts[n]:
            default_start = n
            break
    if default_start is None and names:
        default_start = names[0]

    current: str | None = default_start
    started: set[str] = {default_start} if default_start else set()
    body_lines: dict[str, int] = {}              # số dòng nội dung không viết hoa đã gán cho mỗi lớp
    notes_page: int | None = None                # trang đang có chú thích cuối trang (note_entry_ends)
    implicit_started: set[str] = set()           # lớp được mở ngầm sau khối Hán (không có tiêu đề mục)
    am_implicit_run = False                      # lớp am hiện đang chạy từ lần mở ngầm (chưa gặp tiêu đề PHIÊN ÂM)
    implicit_am: list[OcrLine] = []              # dòng am gán trong lúc đó (bộ nhận diện chỉ xét/chuyển các dòng này)
    last_layer: str | None = current             # lớp nội dung gần nhất (để thoát khỏi đoạn chú thích)
    seen_folded = ""                             # văn bản lớp am đã gán (fold_latin), để nhận chú thích không số
    recent_syllables: dict[str, list[int]] = {}  # số âm tiết các dòng nội dung gần nhất của từng lớp (khuôn thơ)
    attribution = {n: compile_patterns(layer_cfg[n].get("attribution_patterns"),
                                       f"segmentation.layers.{n}.attribution_patterns", False)
                   for n in notes_after_attribution if n in layer_cfg}

    heading_layers = [n for n in names if layer_cfg.get(n, {}).get("heading_mode")]
    for ln in all_lines:
        starts_hit = matched_labels(starts, ln.text)
        ends_hit = matched_labels(ends, ln.text)
        if not starts_hit and heading_layers:
            fuzzy = fuzzy_section_layer(ln.text, heading_layers)
            if fuzzy:
                starts_hit = [fuzzy]
                review.append(review_row(work_id, doc.id, fuzzy, "fuzzy_section_heading",
                                         [ln.page], ln.text, [ln.source_id]))

        if len(starts_hit) > 1:
            review.append(review_row(work_id, doc.id, "", "layer_overlap",
                                     [ln.page], ln.text, [ln.source_id]))

        if starts_hit:
            target = starts_hit[0]
            is_heading = bool(layer_cfg.get(target, {}).get("heading_mode", False))
            if is_heading:
                if current and current != target:
                    for n in ends_hit:
                        if n != target:
                            h_info = _heading(work_id, doc, n, "end", ln)
                            h_info["heading_id"] = f"{doc.id}.P{ln.page:04d}.H{len(headings) + 1:03d}"
                            headings.append(h_info)
                current = target
                started.add(target)
                body_lines[target] = 0           # tiêu đề tường minh: nội dung của lớp tính lại từ đây
                if target == "am":
                    am_implicit_run = False
                h_info = _heading(work_id, doc, target, "start", ln)
                h_info["heading_id"] = f"{doc.id}.P{ln.page:04d}.H{len(headings) + 1:03d}"
                headings.append(h_info)
                continue
            else:
                current = target
                started.add(target)
                # Dòng nội dung (như tiêu đề thơ Hán không dùng heading_mode): giữ trong lớp
                grouped.setdefault(target, []).append(ln)
                continue

        if ends_hit:
            target = current if current in ends_hit else ends_hit[0]
            if current is None:
                review.append(review_row(work_id, doc.id, target,
                                         "missing_start_heading", [ln.page], ln.text,
                                         [ln.source_id]))
            h_info = _heading(work_id, doc, target, "end", ln)
            h_info["heading_id"] = f"{doc.id}.P{ln.page:04d}.H{len(headings) + 1:03d}"
            headings.append(h_info)
            if current in ends_hit:
                current = None
            elif current in VIE_LAYERS and NOTE_HEADING_RE.match(ln.text.strip()):
                # KHẢO DỊ/CHÚ THÍCH/NGUYÊN CHÚ kết thúc MỌI lớp Việt đang mở, không chỉ lớp liệt kê nó trong
                # end_patterns (CPO_19 tr.79-80: mất "DỊCH NGHĨA" nên vẫn ở am, khảo dị bị gán vào am rồi sang nghia).
                review.append(review_row(work_id, doc.id, current, "note_heading_closed_layer",
                                         [ln.page], ln.text, [ln.source_id]))
                current = None
            continue

        if (implicit_next and keep_line is not None and current in implicit_next
                and not keep_line(current, ln) and not (is_header and is_header(ln))):
            nxt = implicit_next[current]
            if nxt not in started and keep_line(nxt, ln):
                review.append(review_row(work_id, doc.id, nxt, "implicit_layer_start",
                                         [ln.page], ln.text, [ln.source_id]))
                current = nxt
                started.add(nxt)
                implicit_started.add(nxt)
                am_implicit_run = am_implicit_run or nxt == "am"

        if title_next and is_upper_title(ln.text) and not (is_header and is_header(ln)):
            prev = current or last_layer
            nxt = title_next.get(prev or "")
            if (nxt and nxt not in started and body_lines.get(prev, 0) > 0
                    and (keep_line is None or keep_line(nxt, ln))
                    and am_body_is_reading(prev, grouped, am_detector)):
                review.append(review_row(work_id, doc.id, nxt, "implicit_layer_start",
                                         [ln.page], ln.text, [ln.source_id]))
                current = nxt
                started.add(nxt)

        if notes_page is not None and ln.page != notes_page:
            if current is None and last_layer:   # chú thích cuối trang đã hết: nội dung lớp chạy tiếp sang trang mới
                current = last_layer
            notes_page = None
        if current in VIE_LAYERS and KHAO_DI_ENTRY_RE.match(ln.text):
            review.append(review_row(work_id, doc.id, current, "khao_di_entry_without_heading",
                                     [ln.page], ln.text, [ln.source_id]))
            last_layer = current
            current = None                       # khảo dị không tiêu đề: hết lớp tới cuối trang
            notes_page = ln.page
        if current in note_entry_ends and (keep_line is None or keep_line(current, ln)):
            term = None if NOTE_ENTRY_RE.match(ln.text) else unnumbered_note_term(ln.text, seen_folded)
            n_han = sum(1 for x in grouped.get("han", []) if keep_line is None or keep_line("han", x))
            if term is not None and in_verse_block(ln.text, recent_syllables.get(current, []),
                                                   body_lines.get(current, 0), n_han):
                review.append(review_row(work_id, doc.id, current, "unnumbered_note_in_verse_kept",
                                         [ln.page], ln.text, [ln.source_id]))
                term = None                      # câu thơ dạng "Thuật ngữ: ..." trong khối thơ: không phải chú thích
            elif term is not None or NOTE_ENTRY_RE.match(ln.text):
                if term is not None:
                    review.append(review_row(work_id, doc.id, current, "unnumbered_note_entry",
                                             [ln.page], ln.text, [ln.source_id]))
                last_layer = current
                current = None                   # mục chú thích "1. Thuật ngữ: ...": hết lớp tới cuối trang
                notes_page = ln.page
        target = current
        if target is None:
            review.append(review_row(work_id, doc.id, "", "unassigned_line",
                                     [ln.page], ln.text, [ln.source_id]))
            continue
        grouped.setdefault(target, []).append(ln)
        if target == "am" and len(seen_folded) < SEEN_TEXT_MAX:
            seen_folded += " " + fold_latin(ln.text)
        if target == "am" and am_implicit_run:
            implicit_am.append(ln)
        last_layer = target
        # dòng nội dung = có chữ thường (tiêu đề viết hoa nhiều dòng, kể cả dòng kết thúc bằng dấu phẩy, không tính)
        if (any(c.islower() for c in ln.text) and (keep_line is None or keep_line(target, ln))
                and not (is_header and is_header(ln))):
            body_lines[target] = body_lines.get(target, 0) + 1
            recent = recent_syllables.setdefault(target, [])
            recent.append(syllable_count(ln.text))
            del recent[:-VERSE_RECENT_LINES]
        if (target in attribution and body_lines.get(target, 0) > 0
                and matches(attribution[target], ln.text)):
            current = None                       # sau dòng nguồn: chú thích, không gán lớp

    if keep_line is not None:
        for layer in list(grouped):
            kept = [ln for ln in grouped[layer] if keep_line(layer, ln)]
            if dropped is not None and len(kept) != len(grouped[layer]):
                dropped[layer] = dropped.get(layer, 0) + len(grouped[layer]) - len(kept)
            for ln in grouped[layer]:
                if not keep_line(layer, ln):
                    review.append(review_row(work_id, doc.id, layer, "dropped_cross_stream",
                                             [ln.page], ln.text, [ln.source_id]))
            if kept:
                grouped[layer] = kept
            else:
                del grouped[layer]

    kept_ids = {id(x) for x in grouped.get("am", [])}
    implicit_am = [x for x in implicit_am if id(x) in kept_ids]       # bỏ dòng đã bị loại khác luồng
    if am_detector is not None and implicit_am and grouped.get("han"):
        # Chỉ phần am MỞ NGẦM; phần sau tiêu đề PHIÊN ÂM tường minh giữ nguyên (CPO_20.053: tựa dịch nghĩa mở
        # ngầm, rồi "Phiên âm:" một bài chiếu Nôm ở tr.126-134).
        move, why = am_detector.decide(min(doc.pages) if doc.pages else 0,
                                       [x.text for x in grouped["han"]], [x.text for x in implicit_am])
        if move:
            moved = {id(x) for x in implicit_am}
            am_lines = implicit_am
            rest = [x for x in grouped.pop("am") if id(x) not in moved]
            if rest:
                grouped["am"] = rest
            grouped["nghia"] = am_lines + grouped.get("nghia", [])
            started.add("nghia")
            review.append(review_row(work_id, doc.id, "nghia", "am_reassigned_to_nghia",
                                     sorted({x.page for x in am_lines}), why, [am_lines[0].source_id]))

    if am_detector is not None and getattr(am_detector, "split_lines", False) and grouped.get("am") \
            and grouped.get("han"):
        am_sorted = sorted(grouped["am"], key=lambda x: (x.page, x.index))
        k = am_detector.split([x.text for x in grouped["han"]], [x.text for x in am_sorted],
                              [bool(is_header and is_header(x)) for x in am_sorted])
        if k:
            tail = am_sorted[k:]
            grouped["am"] = am_sorted[:k]
            grouped["nghia"] = tail + grouped.get("nghia", [])
            started.add("nghia")
            review.append(review_row(work_id, doc.id, "nghia", "am_tail_split_to_nghia",
                                     sorted({x.page for x in tail}), tail[0].text, [tail[0].source_id]))

    reading_path = getattr(am_detector, "path", None) or DEFAULT_READING_PATH

    def _finish(doc_id: str, doc_pages: list[int], grouped: dict[str, list[OcrLine]],
                implicit_am: list[OcrLine], forced_lines: set[int]) -> DocumentLayers:
        """Phần cuối cho MỘT bài: tách dịch thơ, ghi đè, dựng LayerLine, metadata tiêu đề/tác giả.
        `forced_lines`: id() các OcrLine chắc chắn là tiêu đề / tiểu đề (mốc đánh số, nhan đề chung chùm thơ)."""
        forced_sources = {x.source_id for lines in grouped.values() for x in lines if id(x) in forced_lines}
        for layer in ("am", "nghia", "tho"):
            tail = trailing_title_lines(grouped.get(layer, []))
            if tail:                              # nhan đề / tác giả của BÀI KẾ lọt vào cuối lớp Việt của bài này
                drop = {id(x) for x in tail}
                grouped[layer] = [x for x in grouped[layer] if id(x) not in drop]
                for x in tail:
                    review.append(review_row(work_id, doc_id, layer, "trailing_title_dropped", [x.page], x.text,
                                             [x.source_id]))
        if verse_tho and "tho" not in grouped and grouped.get("am") and grouped.get("nghia"):
            from src.segmentation.am_detect import verse_tho_split
            ng = sorted(grouped["nghia"], key=lambda x: (x.page, x.index))
            am_body = [x.text for x in sorted(grouped["am"], key=lambda x: (x.page, x.index))
                       if id(x) not in forced_lines]
            ng_body = [x for x in ng if id(x) not in forced_lines]
            k = verse_tho_split(am_body, [x.text for x in ng_body])
            k = ng.index(ng_body[k]) if k is not None else None
            if k:
                grouped["nghia"], grouped["tho"] = ng[:k], ng[k:]
                started.add("tho")
                review.append(review_row(work_id, doc_id, "tho", "nghia_tail_split_to_tho",
                                         sorted({x.page for x in ng[k:]}), ng[k].text, [ng[k].source_id]))

        whole_excluded = False
        if overrides:
            from src.segmentation.overrides import apply_overrides
            review.extend(apply_overrides(work_id, doc_id, grouped, implicit_am, list(overrides)))
            whole_excluded = not grouped        # cả tài liệu bị gỡ: không báo thiếu lớp
        verse_ids: set[str] = set()
        if overrides and grouped.get("han"):
            from src.segmentation.overrides import verse_line_ids
            han_sorted = sorted(grouped["han"], key=lambda x: (x.page, x.index))
            verse_ids, verse_review = verse_line_ids(work_id, doc_id, han_sorted, list(overrides))
            review.extend(verse_review)

        for n in names:
            optional = bool(layer_cfg[n].get("optional")) or whole_excluded
            if starts[n] and n not in started and not optional:
                review.append(review_row(work_id, doc_id, n, "missing_heading",
                                         doc_pages, ""))
            elif n not in grouped and not optional:
                review.append(review_row(work_id, doc_id, n, "missing_layer", doc_pages, ""))

        lines_by_layer: dict[str, list[LayerLine]] = {}
        for layer, items in grouped.items():
            prefix = "S" if layer == "han" else "L"
            ordered = sorted(items, key=lambda x: (x.page, x.index))
            rows = []
            for seq, ln in enumerate(ordered, 1):
                rows.append(LayerLine(
                    id=f"{doc_id}.P{ln.page:04d}.{prefix}{seq:03d}", document_id=doc_id,
                    layer=layer, page=ln.page, text=ln.text, bbox=ln.bbox,
                    confidence=ln.confidence, writing_system=ln.writing_system,
                    source_ids=[ln.source_id],
                    flags=[VERSE_LINE_FLAG] if layer == "han" and ln.source_id in verse_ids else []))
            lines_by_layer[layer] = rows

        metadata_rows: list[dict] = []
        uncertain: list[dict] = []
        han_title_text = ""
        for layer, rows in sorted(lines_by_layer.items(), key=lambda kv: kv[0] != "han"):   # han trước am
            cfg_meta = metadata_config(layer, layer_cfg.get(layer, {}), meta_cfg or {})
            raw = [RawLine(id=x.id, page=x.page, text=x.text, raw_text=x.text,
                           source_ids=list(x.source_ids), document_id=x.document_id) for x in rows]
            forced: frozenset[str] = frozenset(x.id for x in rows if x.source_ids and
                                               x.source_ids[0] in forced_sources)
            if layer == "am":                      # nhan đề âm kiểu Title Case: khớp âm đọc nhan đề Hán cùng bài
                forced = forced | frozenset(rows[i].id for i in am_title_lines([x.text for x in rows],
                                                                                  han_title_text, reading_path))
            zone_cfg = layer_cfg.get(layer, {}).get("title_zone") if layer == "han" else None
            if zone_cfg:
                forced = forced | frozenset(rows[i].id for i in han_title_zone(rows, **zone_cfg))
                for x in rows:
                    if x.id in forced:
                        review.append(review_row(work_id, doc_id, layer, "han_title_zone_line", [x.page], x.text,
                                                 list(x.source_ids)))
            kept, md = classify_leading_block(raw, cfg_meta, layer, doc_id, forced)
            kept_ids = {r.id for r in kept}
            lines_by_layer[layer] = [x for x in rows if x.id in kept_ids]
            if not lines_by_layer[layer]:
                del lines_by_layer[layer]
            if layer == "han":
                han_title_text = "".join(o.text for o in md.fields if o.field in ("title", "author"))
            row = md.to_row(work_id, layer)
            metadata_rows.append(row)
            for u in row.get("uncertain", []):
                uncertain.append(u)
                review.append(review_row(work_id, doc_id, layer,
                                         "metadata_uncertain", u.get("pages", []),
                                         u.get("text", ""), u.get("source_ids", [])))
            by_id = {x.id: x for x in rows}
            for ln, _ in md.restored:
                src = by_id.get(ln.id)
                review.append(review_row(work_id, doc_id, layer, "han_title_line_restored", [ln.page], ln.text,
                                         list(src.source_ids) if src else []))
        suspect = han_title_suspect(metadata_rows)
        if suspect:
            review.append(review_row(work_id, doc_id, "han", "han_title_suspect", suspect["pages"], suspect["text"]))

        return DocumentLayers(lines=lines_by_layer, headings=headings,
                              metadata_rows=metadata_rows, uncertain=uncertain, review=review)

    parts = cluster_parts(grouped)
    if parts:
        children = []
        for k, part in enumerate(parts, 1):
            child_id = f"{doc.id}.{k}"
            pages = sorted({x.page for lines in part.values() for x in lines})
            ids = {id(x) for lines in part.values() for x in lines}
            review.append(review_row(work_id, child_id, "", "cluster_split", pages,
                                     next((x.text for x in part.get("han", []) if subtitle_number("han", x.text)),
                                          ""), []))
            children.append((child_id, pages, part, [x for x in implicit_am if id(x) in ids]))
        forced_all = set()
        for _cid, _pages, part, _imp in children:
            forced_all |= subtitle_lines(part, first_part=_cid.endswith(".1"))
        main_review, out = review, []
        for child_id, pages, part, imp in children:
            review = []
            res = _finish(child_id, pages, part, imp, forced_all)
            res.document_id, res.pages, res.headings = child_id, pages, []
            out.append(res)
        redistribute_tho(out, [c[2] for c in children], forced_all, main_review, work_id)
        return DocumentLayers(lines={}, headings=headings, metadata_rows=[], uncertain=[], review=main_review,
                              children=out)
    return _finish(doc.id, doc.pages, grouped, implicit_am, subtitle_lines(grouped, first_part=False))


TITLE_ZONE_MAX_ROWS = 4
TITLE_ZONE_MIN_ROWS = 4                          # cần đủ dòng để trung vị chiều cao có nghĩa



# --------------------------------------------------------------------------- #
# Tiểu đề đánh số và chùm thơ (nhận xét TA 2026-12-03, CPO_20.026 tr.57-59)
# --------------------------------------------------------------------------- #
HAN_SUBTITLE_MARK_RE = re.compile(r"^\s*[（(]\s*([一二三四五六七八九十]+)\s*[）)]")
AM_SUBTITLE_MARK_RE = re.compile(r"^\s*[(（]\s*(nhất|nhị|tam|tứ|ngũ|lục|thất|bát|cửu|thập)\s*[)）]\s*$",
                                 re.IGNORECASE)
ROMAN_SUBTITLE_MARK_RE = re.compile(r"^\s*(I|II|III|IV|V|VI|VII|VIII|IX|X)\s*\.?\s*$")
_HAN_NUM = {c: i for i, c in enumerate("一二三四五六七八九十", 1)}
_AM_NUM = {w: i for i, w in enumerate(("nhất", "nhị", "tam", "tứ", "ngũ", "lục", "thất", "bát", "cửu", "thập"), 1)}
_ROMAN_NUM = {r: i for i, r in enumerate(("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"), 1)}
SUBTITLE_MAX_WORDS = 12
TRANSLATOR_LINE_RE = re.compile(r"^[^.,;:!?]{2,40}\s+dịch\s*\.?\s*$")
DEFAULT_READING_PATH = "resources/han_viet.tsv"
AM_TITLE_MAX_LINES = 4
AM_TITLE_MIN_COVER = 0.6


def subtitle_number(layer: str, text: str) -> int | None:
    """Số thứ tự của dòng mốc tiểu đề: Hán "（一）題天行圖", âm "(Nhất)", nghĩa/thơ "VI". Không phải mốc -> None."""
    text = unicodedata.normalize("NFC", text)
    if layer == "han":
        m = HAN_SUBTITLE_MARK_RE.match(text)
        return _HAN_NUM.get(m.group(1)) if m and len(m.group(1)) == 1 else None
    m = AM_SUBTITLE_MARK_RE.match(text)
    if m:
        return _AM_NUM.get(m.group(1).lower())
    m = ROMAN_SUBTITLE_MARK_RE.match(text)
    return _ROMAN_NUM.get(m.group(1)) if m else None


def _title_like(text: str) -> bool:
    probe = text.strip()
    return (bool(probe) and len(probe.split()) <= SUBTITLE_MAX_WORDS
            and not re.search(r"[.,;:!?…]\s*$", probe) and not NOTE_ENTRY_RE.match(probe))


def _ordered(lines):
    return sorted(lines, key=lambda x: (x.page, x.index))


def cluster_parts(grouped: dict[str, list]) -> list[dict[str, list]] | None:
    """Chùm thơ có tiểu đề đánh số ở MỌI lớp (Hán （一）（六）, âm (Nhất)(Lục), nghĩa I/VI) -> mỗi bài một phần.
    Chỉ tách khi lớp Hán có >= 2 mốc khác nhau và mọi lớp am/nghia đang có đều mang ĐÚNG dãy số đó (thiếu hay lệch
    là không tách, giữ nguyên như cũ). Dòng trước mốc đầu (nhan đề chung) thuộc phần 1; lớp khác (tho) để ở phần cuối,
    `redistribute_tho` chia lại sau."""
    han = _ordered(grouped.get("han", []))
    marks = {layer: [(i, subtitle_number(layer, x.text)) for i, x in enumerate(_ordered(grouped.get(layer, [])))
                     if subtitle_number(layer, x.text)] for layer in ("han", "am", "nghia")}
    nums = [n for _, n in marks["han"]]
    if len(nums) < 2 or len(set(nums)) != len(nums) or not han:
        return None
    for layer in ("am", "nghia"):
        if grouped.get(layer) and [n for _, n in marks[layer]] != nums:
            return None
    parts: list[dict[str, list]] = [{} for _ in nums]
    for layer, lines in grouped.items():
        ordered = _ordered(lines)
        if layer in marks:
            idx = [i for i, _ in marks[layer]]
            for k, begin in enumerate(idx):
                stop = idx[k + 1] if k + 1 < len(idx) else len(ordered)
                parts[k][layer] = ordered[0 if k == 0 else begin:stop]
        else:
            parts[-1][layer] = ordered
    return parts


def subtitle_lines(grouped: dict[str, list], first_part: bool) -> set[int]:
    """id() các dòng chắc chắn là tiêu đề của một bài: dòng mốc tiểu đề ở đầu lớp và dòng tiêu đề ngay sau nó (lớp
    Việt), cộng các dòng trước mốc (nhan đề chung) ở phần đầu của chùm thơ. Cả hai phía cùng vào metadata."""
    out: set[int] = set()
    for layer in ("han", "am", "nghia"):
        ordered = _ordered(grouped.get(layer, []))
        for i, x in enumerate(ordered[:AM_TITLE_MAX_LINES + 2]):
            if layer == "han" and (len(x.text.strip()) > 16 or re.search("[，。！？；：]", x.text)):
                continue                                  # mốc Hán phải là dòng tiêu đề ngắn, không phải thân văn
            if subtitle_number(layer, x.text):
                if first_part:
                    out |= {id(y) for y in ordered[:i]}
                out.add(id(x))
                if layer != "han" and i + 1 < len(ordered) and _title_like(ordered[i + 1].text):
                    out.add(id(ordered[i + 1]))
                break
    return out


def am_body_is_reading(layer: str | None, grouped: dict[str, list], am_detector) -> bool:
    """Luật `title_next` (nhan đề VIẾT HOA sau thân âm mở lớp nghĩa) chỉ áp khi phần âm đã gán THẬT là phiên âm
    của chữ Hán trong bài (am_detect.reading_match >= min_match). Nếu không, phần "thân âm" chỉ là rác OCR / bính âm
    bịa / mục chú thích nằm ngay sau tiêu đề PHIÊN ÂM, và nhan đề viết hoa đó là nhan đề của PHIÊN ÂM, không phải của
    dịch nghĩa (CPO_19.162 tr.349, CPO_19.050 tr.112, CPO_20.067 tr.158-159: cả phiên âm thật rơi vào lớp nghĩa).
    Không có bộ nhận diện (am_detection không cấu hình) hoặc lớp trước không phải am: giữ hành vi cũ."""
    if layer != "am" or am_detector is None or not grouped.get("han"):
        return True
    from src.ocr.script_filter import CJK_IDEOGRAPH_RE
    from src.segmentation.am_detect import NOTE_LINE_RE, SYLLABLE_RE, load_folded_readings, reading_match
    am_texts = [x.text for x in grouped.get("am", [])]
    body = [t for t in am_texts if not NOTE_LINE_RE.match(t)]
    if am_texts and not body:
        return False                              # "thân âm" toàn mục chú thích: chưa có phiên âm nào
    han_texts = [x.text for x in grouped["han"]]
    n_han = sum(len(CJK_IDEOGRAPH_RE.findall(t)) for t in han_texts)
    n_am = sum(len(SYLLABLE_RE.findall(t)) for t in body)
    if n_han >= 20 and n_am < AM_DONE_SHARE * n_han:
        return False                              # phiên âm mới được một mẩu (CPO_19.050: 9 âm tiết / 190 chữ)
    score = reading_match(han_texts, am_texts, load_folded_readings(am_detector.path))
    return score is None or score >= am_detector.min_match


AM_DONE_SHARE = 0.5          # title_next: phần âm đã gán phải >= 50% số chữ Hán của bài (phiên âm đã xong)


TRAILING_TITLE_MAX_LINES = 3
TRAILING_BIO_MAX_LINES = 12


def trailing_title_lines(lines: list) -> list:
    """Dòng CUỐI lớp Việt của một bài là nhan đề / tên tác giả viết hoa (kiểu metadata) của bài kế tiếp: CPO_20.079
    "… Ngô Linh Ngọc dịch || NGUYỄN ĐỀ", CPO_20.155 "… Nguyễn Văn Tú dịch || NGÔ THÌ CHÍ". Phía Hán nhan đề bài kế đã
    vào metadata của bài kế, nên phía Việt không được để lại ở bài trước (hàng cuối bài sẽ chứa nhan đề bài sau).
    Tối đa TRAILING_TITLE_MAX_LINES dòng, và lớp phải còn ít nhất một dòng nội dung."""
    from src.cleaning.metadata import _vi_metadata_like
    ordered = _ordered(lines)
    # Sau dòng người dịch cuối cùng ("Ngô Linh Ngọc dịch"), tên/nhan đề VIẾT HOA mở khối tiểu sử tác giả hoặc bài của
    # phần kế tiếp (CPO_20.079: "NGUYỄN ĐỀ" + 4 đoạn tiểu sử): gỡ từ đó tới hết lớp.
    last_tr = max((i for i, x in enumerate(ordered) if TRANSLATOR_LINE_RE.match(x.text)), default=None)
    if (last_tr is not None and 0 < last_tr + 1 < len(ordered) and _vi_metadata_like(ordered[last_tr + 1].text)
            and len(ordered) - last_tr - 1 <= TRAILING_BIO_MAX_LINES):
        return ordered[last_tr + 1:]
    out = []
    for x in reversed(ordered):
        if len(out) >= TRAILING_TITLE_MAX_LINES or TRANSLATOR_LINE_RE.match(x.text) or not _vi_metadata_like(x.text):
            break
        out.append(x)
    return out if len(out) < len(ordered) else []


def am_title_lines(am_texts: list[str], han_title: str, reading_path: str) -> list[int]:
    """Chỉ số các dòng âm đầu bài là NHAN ĐỀ viết kiểu Title Case ("Dữ Đạo Cao Pháp Sư Thư (II)", CPO_18.005): dòng
    không chấm câu, <= SUBTITLE_MAX_WORDS từ, và >= AM_TITLE_MIN_COVER âm tiết là cách đọc Hán-Việt của chữ trong nhan
    đề / tác giả Hán của cùng bài. Phía Hán đã tách nhan đề vào metadata nên phía âm phải tách theo."""
    if not han_title or not am_texts:
        return []
    from src.segmentation.am_detect import SYLLABLE_RE, _readings_of, fold, load_folded_readings
    readings = load_folded_readings(reading_path)
    pool: set[str] = set()
    for c in han_title:
        pool |= _readings_of(readings, c)
    out = []
    for i, t in enumerate(am_texts[:AM_TITLE_MAX_LINES]):
        sy = [fold(x) for x in SYLLABLE_RE.findall(t) if not ROMAN_SUBTITLE_MARK_RE.match(x)]
        hit = sum(1 for x in sy if x in pool)
        if _title_like(t) and len(sy) >= 2 and hit >= 2 and hit / len(sy) >= AM_TITLE_MIN_COVER:
            out.append(i)
            continue
        break
    return out


def redistribute_tho(children: list, parts: list[dict[str, list]], forced: set[int],
                     review: list[dict], work_id: str) -> None:
    """Chùm thơ: dịch thơ của các bài thường in liền nhau ở cuối (CPO_20.026: 8 dòng thơ sau dịch nghĩa bài VI).
    Nếu tổng số dòng thơ (bỏ dòng "X dịch") = tổng số dòng Hán thân bài của các phần thì chia lại theo thứ tự, mỗi
    phần đúng số dòng Hán của nó; không khớp thì giữ nguyên và ghi review `cluster_tho_unsplit`."""
    children_lines = [c.lines for c in children]
    doc_ids = [c.document_id for c in children]
    tho = [ln for c in children_lines for ln in c.get("tho", [])]
    if not tho:
        return
    han_counts = [sum(1 for x in p.get("han", []) if id(x) not in forced) for p in parts]
    verse = [ln for ln in tho if not TRANSLATOR_LINE_RE.match(ln.text)]
    if len(verse) != sum(han_counts):
        review.append(review_row(work_id, doc_ids[-1], "tho", "cluster_tho_unsplit",
                                 sorted({x.page for x in tho}), f"{len(verse)} dòng thơ / {han_counts} dòng Hán", []))
        return
    pos = 0
    for k, c in enumerate(children_lines):
        take = verse[pos:pos + han_counts[k]]
        pos += han_counts[k]
        if k == len(children_lines) - 1:
            take = take + [ln for ln in tho if TRANSLATOR_LINE_RE.match(ln.text)]
        rows = []
        for seq, ln in enumerate(take, 1):
            rows.append(LayerLine(id=f"{doc_ids[k]}.P{ln.page:04d}.L{seq:03d}", document_id=doc_ids[k], layer="tho",
                                  page=ln.page, text=ln.text, bbox=ln.bbox, confidence=ln.confidence,
                                  writing_system=ln.writing_system, source_ids=list(ln.source_ids), flags=list(ln.flags)))
        if rows:
            c["tho"] = rows
        else:
            c.pop("tho", None)


def _height(line: LayerLine) -> int | None:
    return line.bbox[3] - line.bbox[1] if line.bbox else None


def han_title_zone(rows: list[LayerLine], thin_ratio: float = 0.75, tall_ratio: float = 1.3,
                   max_rows: int = TITLE_ZONE_MAX_ROWS) -> list[int]:
    """Chỉ số các dòng Hán ĐẦU tài liệu thuộc vùng tiêu đề theo hình học (không theo chữ, vì OCR tiêu đề hay rác).

    Tiêu đề in chữ to: paddlevl hoặc đọc thành một dòng CAO (> tall_ratio x trung vị chiều cao dòng của tài liệu),
    hoặc xẻ một dòng in thành hai dòng OCR chồng mép nhau, trong đó ít nhất một dòng MỎNG (< thin_ratio x trung vị).
    Vùng = các dòng liên tiếp từ đầu: dòng mỏng, dòng cao, hoặc dòng chồng mép (cùng trang, đỉnh dòng sau < đáy
    dòng trước) với một dòng mỏng kề nó. Tối đa max_rows dòng; dừng ở dòng đầu tiên không thoả.
    """
    heights = [h for h in (_height(r) for r in rows) if h]
    if len(heights) < TITLE_ZONE_MIN_ROWS:
        return []
    heights.sort()
    med = heights[len(heights) // 2]

    def thin(i: int) -> bool:
        h = _height(rows[i])
        return h is not None and h < thin_ratio * med

    def overlaps(i: int, j: int) -> bool:          # i ngay trước j
        a, b = rows[i], rows[j]
        return bool(a.bbox and b.bbox and a.page == b.page and b.bbox[1] < a.bbox[3])

    zone: list[int] = []
    for i in range(min(max_rows, len(rows))):
        h = _height(rows[i])
        if h is None:
            break
        paired_prev = bool(zone) and zone[-1] == i - 1 and overlaps(i - 1, i) and (thin(i) or thin(i - 1))
        paired_next = i + 1 < len(rows) and overlaps(i, i + 1) and thin(i + 1)
        if thin(i) or h > tall_ratio * med or paired_prev or paired_next:
            zone.append(i)
            continue
        break
    return zone


HAN_TITLE_SUSPECT_RATIO = 0.5


def han_title_suspect(metadata_rows: list[dict]) -> dict | None:
    """Tiêu đề Hán nghi là rác OCR (tiêu đề chữ to): số chữ Hán lệch số âm tiết của tiêu đề âm > 50% (và > 2).
    Chỉ cảnh báo review, không sửa dữ liệu."""
    def first_title(layer):
        for row in metadata_rows:
            if row.get("layer") == layer:
                for f in row.get("fields", []):
                    if f.get("field") == "title":
                        return f
        return None
    han, am = first_title("han"), first_title("am")
    if not han or not am:
        return None
    n_han = sum(1 for c in han["text"] if "㐀" <= c <= "鿿" or "豈" <= c <= "﫿")
    n_am = len(re.findall(r"[^\W\d_]+", am["text"]))
    if not n_han or not n_am:
        return None
    gap = abs(n_han - n_am)
    if gap > 2 and gap > HAN_TITLE_SUSPECT_RATIO * max(n_han, n_am):
        return {"text": f"{han['text']} ({n_han} chữ) / {am['text']} ({n_am} âm tiết)", "pages": han.get("pages", [])}
    return None
