"""Hàng của file nộp 4 cột (`export --pair han-viet`).

Quy tắc: mỗi hàng là đoạn câu Hán liên tiếp NHỎ NHẤT mà mọi bead của cả ba cặp (han-am, han-nghia, han-tho) đều nằm
trọn trong đó; ranh giới hàng chỉ đặt ở chỗ cả ba cùng có ranh giới. Ô dịch của hàng = nối (theo thứ tự bead) câu đích
của các bead có câu Hán thuộc hàng. Hệ quả: một câu Việt chỉ xuất hiện ở đúng một hàng; ô chỉ trống khi không bead nào
của hàng có câu đích.

Ví dụ (bài thơ 4 câu Hán H1..H4): âm 1-1 x4; nghĩa 2-1 (H1H2 | N1), (H3H4 | N2); thơ 1-1 x4
    -> 2 hàng: [H1 H2 | A1 A2 | N1 | T1 T2], [H3 H4 | A3 A4 | N2 | T3 T4]

Ô trống được gắn nguyên nhân: `no_layer` (tài liệu không có lớp dịch đó: sách không in loại dịch này), `bead_1_0` (lớp có
mà các câu Hán của hàng không có câu dịch, bead 1-0), `skipped` (bead bị bỏ do --min-score / --exclude-flag),
`no_alignment` (không có file dóng của cặp).
"""

from __future__ import annotations

from dataclasses import dataclass, field

VIET_LAYERS = ("am", "nghia", "tho")


@dataclass
class ExportRow:
    han_ids: list[str]
    document_id: str
    pages: list[int]
    han: str
    cells: dict[str, str | None]
    empty_reason: dict[str, str] = field(default_factory=dict)
    tgt_ids: dict[str, list[str]] = field(default_factory=dict)


def row_spans(n_han: int, src_index_groups: list[list[int]]) -> list[tuple[int, int]]:
    """[(đầu, cuối+1)] của các hàng: gộp mọi đoạn [min, max] của nhóm chỉ số câu Hán (mỗi bead một nhóm)."""
    reach = list(range(n_han))                  # reach[i] = chỉ số xa nhất phải đi cùng hàng với i
    for idxs in src_index_groups:
        if len(idxs) > 1:
            lo, hi = min(idxs), max(idxs)
            for i in range(lo, hi + 1):
                reach[i] = max(reach[i], hi)
    spans, i = [], 0
    while i < n_han:
        end = reach[i]
        j = i
        while j <= end:
            end = max(end, reach[j])
            j += 1
        spans.append((i, end + 1))
        i = end + 1
    return spans


def build_rows(han: list, beads: dict[str, list[dict] | None], layer_docs: dict[str, set[str]],
               han_join: str = "", sanitize=lambda t: t) -> list[ExportRow]:
    """han: câu Hán (Sentence) theo thứ tự; beads[layer]: bead ĐƯỢC XUẤT của cặp han-<layer> (None = không có file dóng);
    bead có cờ `skipped` không đóng góp chữ nhưng vẫn giữ ranh giới. layer_docs[layer]: tài liệu có lớp đó."""
    index = {s.id: i for i, s in enumerate(han)}
    groups = []
    for layer_beads in beads.values():
        for b in layer_beads or []:
            idxs = [index[s] for s in b["src_ids"] if s in index]
            if idxs:
                groups.append(idxs)
    contributions: dict[str, dict[int, list[tuple[int, dict]]]] = {layer: {} for layer in VIET_LAYERS}
    for layer in VIET_LAYERS:
        for order, b in enumerate(beads.get(layer) or []):
            idxs = [index[s] for s in b["src_ids"] if s in index]
            if idxs:
                contributions[layer].setdefault(min(idxs), []).append((order, b))
    rows = []
    for lo, hi in row_spans(len(han), groups):
        sents = han[lo:hi]
        doc = sents[0].document_id
        cells: dict[str, str | None] = {}
        reasons: dict[str, str] = {}
        tgt_ids: dict[str, list[str]] = {}
        for layer in VIET_LAYERS:
            parts, any_skipped = [], False
            tgt_ids[layer] = []
            for i in range(lo, hi):
                for _, b in sorted(contributions[layer].get(i, []), key=lambda x: x[0]):
                    if b.get("skipped"):
                        any_skipped = True
                    elif b["tgt_ids"] and b.get("tgt_text"):
                        parts.append(sanitize(b["tgt_text"]))
                        tgt_ids[layer].extend(b["tgt_ids"])
            cells[layer] = " ".join(parts) or None
            if cells[layer] is None:
                if beads.get(layer) is None:
                    reasons[layer] = "no_alignment"
                elif doc not in layer_docs.get(layer, set()):
                    reasons[layer] = "no_layer"
                elif any_skipped:
                    reasons[layer] = "skipped"
                else:
                    reasons[layer] = "bead_1_0"
        rows.append(ExportRow(han_ids=[s.id for s in sents], document_id=doc,
                              pages=sorted({p for s in sents for p in s.pages}),
                              han=han_join.join(sanitize(s.text) for s in sents), cells=cells, empty_reason=reasons,
                              tgt_ids=tgt_ids))
    return rows
