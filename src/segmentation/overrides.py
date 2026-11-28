"""Ghi đè tách lớp theo từng tài liệu, khai báo trong config (`segmentation.document_overrides`), có lý do.

Dùng cho các bài mà luật chung xử lý sai và người duyệt đã quyết định cách xử lý (CPO_18, audit 2026-11-27):

    "document_overrides": [
      {"start_page": 337, "action": "exclude", "reason": "lớp am chỉ là rác [UNCLEAR] của Qwen"},
      {"start_page": 339, "action": "notes", "layers": ["am"], "implicit_am_only": true,
       "reason": "khảo dị (6)-(47) trước PHIÊN ÂM mở ngầm lớp am"}
    ]

- Khoá là TRANG BẮT ĐẦU của tài liệu (ID tài liệu đổi khi segmentation đổi); `han_prefix` (tuỳ chọn) phân biệt
  hai tài liệu cùng trang bắt đầu: dòng Hán đầu tiên của tài liệu phải bắt đầu bằng chuỗi này.
- `action`: `exclude` (ra khỏi lớp dóng, review `override_excluded`) hoặc `notes` (vùng chú thích, review
  `override_note`), hoặc `continue`: khối Hán bắt đầu ở `start_page` (bắt buộc `han_prefix`) KHÔNG mở tài liệu mới,
  dòng của nó thuộc tài liệu trước (chữ Hán trích trong khảo dị có >= 2 dòng; CPO_18 tr.358-359). Áp ở bước tìm
  ranh giới tài liệu (`suppressed_starts`), review `document_override`. Hoặc `verse_lines` (bắt buộc `verse_prefix`):
  từ dòng Hán có chữ bắt đầu bằng `verse_prefix` tới hết lớp han của tài liệu (hoặc `count` dòng), mỗi dòng Hán là một
  câu thơ (cờ dòng
  `verse_line`; bước tách câu tách riêng từng dòng đó, phần trước vẫn tách theo dấu câu). Dùng cho bài có lời dẫn văn
  xuôi rồi bài thơ không chấm câu cuối dòng ("…復爲銘曰：" + "嗟君没世委空裳，"), CPO_18 tr.357, tr.363. Cả hai đều gỡ dòng khỏi lớp; mỗi dòng bị gỡ có một dòng review (không mất dấu) và mỗi lần áp
  dụng có một dòng review `document_override` mang lý do.
- `layers` (mặc định: mọi lớp của tài liệu); `implicit_am_only`: với lớp am chỉ gỡ phần MỞ NGẦM (trước tiêu đề
  PHIÊN ÂM tường minh); `pages` ("123-134" hoặc [123, 124]): chỉ gỡ dòng nằm trên các trang này (CPO_20.053: thơ và
  chiếu Nôm tr.123-134 không có chữ Hán đối ứng, phần tựa tr.118-122 giữ nguyên).
- Ghi đè không khớp tài liệu nào được báo ở log (cảnh báo) để không âm thầm mất hiệu lực khi ranh giới đổi.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.segmentation.documents import review_row

ACTIONS = {"exclude": "override_excluded", "notes": "override_note", "continue": "override_continue",
           "verse_lines": "override_verse_lines"}
LAYER_ACTIONS = frozenset({"exclude", "notes", "verse_lines"})   # áp trên lớp của một tài liệu đã tách
VERSE_LINE_FLAG = "verse_line"


@dataclass(frozen=True)
class DocumentOverride:
    start_page: int
    action: str
    reason: str
    layers: tuple[str, ...] = ()
    implicit_am_only: bool = False
    han_prefix: str = ""
    pages: frozenset[int] = frozenset()
    verse_prefix: str = ""
    count: int = 0


def _pages(value, where: str) -> frozenset[int]:
    if value in (None, "", []):
        return frozenset()
    if isinstance(value, str):
        from src.common.corpus import parse_pages
        return frozenset(parse_pages(value))
    if isinstance(value, list) and all(isinstance(p, int) for p in value):
        return frozenset(value)
    raise ValueError(f"{where}: pages phải là chuỗi khoảng trang hoặc danh sách số")


def parse_overrides(raw: list | None) -> list[DocumentOverride]:
    out = []
    for i, item in enumerate(raw or []):
        where = f"segmentation.document_overrides[{i}]"
        if not isinstance(item, dict):
            raise ValueError(f"{where}: phải là object")
        bad = set(item) - {"start_page", "action", "reason", "layers", "implicit_am_only", "han_prefix", "pages",
                           "verse_prefix", "count"}
        if bad:
            raise ValueError(f"{where}: khoá lạ {sorted(bad)}")
        if item.get("action") not in ACTIONS:
            raise ValueError(f"{where}: action phải là một trong {sorted(ACTIONS)}")
        if not str(item.get("reason") or "").strip():
            raise ValueError(f"{where}: thiếu reason")
        if not isinstance(item.get("start_page"), int):
            raise ValueError(f"{where}: start_page phải là số trang")
        if item["action"] == "continue" and not str(item.get("han_prefix") or "").strip():
            raise ValueError(f"{where}: action continue cần han_prefix (dòng Hán mở khối cần gộp)")
        if item["action"] == "verse_lines" and not str(item.get("verse_prefix") or "").strip():
            raise ValueError(f"{where}: action verse_lines cần verse_prefix (dòng Hán đầu tiên của bài thơ)")
        out.append(DocumentOverride(int(item["start_page"]), item["action"], str(item["reason"]).strip(),
                                    tuple(item.get("layers") or ()), bool(item.get("implicit_am_only")),
                                    str(item.get("han_prefix") or ""), _pages(item.get("pages"), where),
                                    str(item.get("verse_prefix") or ""), int(item.get("count") or 0)))
    return out


def overrides_for(start_page: int, first_han: str, overrides: list[DocumentOverride]) -> list[DocumentOverride]:
    return [o for o in overrides if o.action in LAYER_ACTIONS
            and o.start_page == start_page and (not o.han_prefix or first_han.startswith(o.han_prefix))]


def verse_line_ids(work_id: str, doc_id: str, han_lines: list, overrides: list[DocumentOverride]
                   ) -> tuple[set[str], list[dict]]:
    """(source_id các dòng Hán là câu thơ, review). `han_lines` theo thứ tự in; override `verse_lines` không khớp dòng
    nào thì có review `override_unmatched`."""
    out: set[str] = set()
    review: list[dict] = []
    for ov in overrides:
        if ov.action != "verse_lines":
            continue
        start = next((k for k, ln in enumerate(han_lines) if ln.text.strip().startswith(ov.verse_prefix)), None)
        if start is None:
            review.append(review_row(work_id, doc_id, "han", "override_unmatched", [ov.start_page],
                                     f"verse_lines ({ov.verse_prefix}): {ov.reason}"))
            continue
        chosen = han_lines[start:start + ov.count] if ov.count else han_lines[start:]
        out.update(ln.source_id for ln in chosen)
        review.append(review_row(work_id, doc_id, "han", "document_override", [ov.start_page],
                                 f"verse_lines ({len(chosen)} dòng từ {ov.verse_prefix}): {ov.reason}"))
    return out, review


def suppressed_starts(lines: list, allowed: set[int], overrides: list[DocumentOverride]
                      ) -> tuple[set[int], list[DocumentOverride]]:
    """(chỉ số dòng không được mở tài liệu, override `continue` đã dùng). `lines` là dòng đã trộn hai luồng."""
    out: set[int] = set()
    used: list[DocumentOverride] = []
    for ov in overrides:
        if ov.action != "continue":
            continue
        hits = {i for i in allowed
                if lines[i].page == ov.start_page and lines[i].text.strip().startswith(ov.han_prefix)}
        if hits:
            out |= hits
            used.append(ov)
    return out, used


def apply_overrides(work_id: str, doc_id: str, grouped: dict[str, list], implicit_am: list,
                    overrides: list[DocumentOverride]) -> list[dict]:
    """Gỡ dòng khỏi `grouped` (sửa tại chỗ) theo các ghi đè; trả về các dòng review."""
    review: list[dict] = []
    for ov in overrides:
        if ov.action == "verse_lines":
            continue                                     # không gỡ dòng; xem verse_line_ids
        code = ACTIONS[ov.action]
        removed = 0
        for layer in (ov.layers or tuple(grouped)):
            lines = grouped.get(layer) or []
            if ov.implicit_am_only and layer == "am":
                implicit_ids = {id(x) for x in implicit_am}
                target = [x for x in lines if id(x) in implicit_ids]
            else:
                target = list(lines)
            if ov.pages:
                target = [x for x in target if x.page in ov.pages]
            if not target:
                continue
            gone = {id(x) for x in target}
            rest = [x for x in lines if id(x) not in gone]
            if rest:
                grouped[layer] = rest
            else:
                grouped.pop(layer, None)
            for x in target:
                review.append(review_row(work_id, doc_id, layer, code, [x.page], x.text, [x.source_id]))
            removed += len(target)
        review.append(review_row(work_id, doc_id, ",".join(ov.layers) or "*", "document_override",
                                 [ov.start_page], f"{ov.action} ({removed} dòng): {ov.reason}"))
    return review
