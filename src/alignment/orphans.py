"""Dòng dịch lẻ (bead 0-1) khi xuất file nộp 4 cột: bỏ rác, gộp câu dịch thật vào bead kề bên trong cùng tài liệu.

File nộp mỗi câu Hán một hàng: bead 1-0 giữ hàng có Hán (ô dịch trống); bead 0-1 KHÔNG được tạo hàng có ô Hán trống.
Dòng 0-1 được phân loại bằng luật (không LLM):
    note        mục chú thích có số ("1. Thuật ngữ: ...", "(3) ...")
    biography   tiểu sử ("Tự là ...", "hiệu là ...", "sinh năm ...")
    name        tên người / tiêu đề: viết hoa toàn bộ, chữ ký người dịch ("Nguyễn Văn Bách dịch"), hoặc tên riêng
                <= 5 từ, mọi từ viết hoa, không dấu câu ("Hà Châu Thanh Thúy")
    nghia_leak  (lớp tho) câu dài hơn hẳn khuôn thơ của bài: bài đều khuôn (>= 70% dòng cùng số âm tiết) mà dòng này
                dài hơn khuôn >= 2 âm tiết (dịch nghĩa/chú thích lọt vào lớp thơ)
    translation câu dịch thật -> gộp vào bead có Hán GẦN NHẤT PHÍA TRƯỚC trong cùng tài liệu (không có thì phía sau)
"""

from __future__ import annotations

import re
from collections import Counter

JUNK_KINDS = ("note", "biography", "name", "nghia_leak")
_NOTE_RE = re.compile(r"^\s*(?:\(\s*\d{1,3}\s*\)|\d{1,3}\s*[.)])\s*\S")
_BIO_RE = re.compile(r"^\s*(?:Tự|Hiệu|Tên)\s+là\b|\bsinh\s+năm\b|\bngười\s+(?:xã|làng|huyện)\b", re.IGNORECASE)
_TRANSLATOR_RE = re.compile(r"\bdịch\s*$", re.IGNORECASE)
REGULAR_SHARE = 0.7
LEAK_EXTRA_SYLLABLES = 2
NAME_MAX_WORDS = 5


def syllables(text: str) -> int:
    return len(re.findall(r"[^\W\d_]+", text))


def meter(lines: list[str]) -> int | None:
    """Số âm tiết chiếm >= 70% số dòng của bài (bài thơ đều khuôn), ngược lại None."""
    counts = Counter(syllables(t) for t in lines if t.strip())
    if not counts:
        return None
    n, k = counts.most_common(1)[0]
    return n if k >= REGULAR_SHARE * sum(counts.values()) else None


def orphan_kind(text: str, layer: str, doc_meter: int | None = None) -> str:
    probe = text.strip()
    if _NOTE_RE.match(probe):
        return "note"
    if _BIO_RE.search(probe):
        return "biography"
    letters = [c for c in probe if c.isalpha()]
    if letters and not any(c.islower() for c in letters):
        return "name"
    words = re.findall(r"[^\W\d_]+", probe)
    if _TRANSLATOR_RE.search(probe) and len(words) <= NAME_MAX_WORDS + 1:
        return "name"
    if (words and len(words) <= NAME_MAX_WORDS and all(w[0].isupper() for w in words)
            and not re.search(r"[,.;:!?…]$", probe)):
        return "name"
    if layer == "tho" and doc_meter and syllables(probe) >= doc_meter + LEAK_EXTRA_SYLLABLES:
        return "nghia_leak"
    return "translation"


def resolve_orphans(beads: list[dict], layer: str, meters: dict[str, int | None] | None = None
                    ) -> tuple[list[dict], list[dict]]:
    """(bead mới, nhật ký). Bead 0-1 bị bỏ (rác) hoặc gộp vào bead kề trong cùng tài liệu (câu dịch thật).
    Bead được gộp là bản sao có tgt_ids/tgt_text nối thêm và cờ `orphan_merged`. Nhật ký: mỗi dòng 0-1 một mục
    {id, document_id, text, kind, action ('dropped'|'merged_prev'|'merged_next'|'dropped_no_neighbor'), into}."""
    meters = meters or {}
    out = [dict(b) for b in beads]
    log: list[dict] = []
    remove: set[int] = set()
    for k, b in enumerate(out):
        if b["src_ids"] or not b["tgt_ids"]:
            continue
        doc = b.get("document_id", "")
        kind = orphan_kind(b["tgt_text"], layer, meters.get(doc))
        entry = {"id": b["id"], "document_id": doc, "text": b["tgt_text"], "kind": kind, "action": "dropped",
                 "into": ""}
        remove.add(k)
        if kind == "translation":
            prev = next((j for j in range(k - 1, -1, -1)
                         if out[j].get("document_id", "") == doc and out[j]["src_ids"] and j not in remove), None)
            nxt = None if prev is not None else next(
                (j for j in range(k + 1, len(out)) if out[j].get("document_id", "") == doc and out[j]["src_ids"]), None)
            target = prev if prev is not None else nxt
            if target is None:
                entry["action"] = "dropped_no_neighbor"
            else:
                t = dict(out[target])
                if target == prev:
                    t["tgt_ids"] = list(t["tgt_ids"]) + list(b["tgt_ids"])
                    t["tgt_text"] = " ".join(x for x in (t["tgt_text"], b["tgt_text"]) if x)
                else:
                    t["tgt_ids"] = list(b["tgt_ids"]) + list(t["tgt_ids"])
                    t["tgt_text"] = " ".join(x for x in (b["tgt_text"], t["tgt_text"]) if x)
                flags = [f for f in t.get("flags", []) if f != "unaligned"]   # bead 1-0 nhận dòng dịch: hết lẻ
                t["flags"] = flags + ([] if "orphan_merged" in flags else ["orphan_merged"])
                t["kind"] = f"{len(t['src_ids'])}-{len(t['tgt_ids'])}"
                out[target] = t
                entry["action"] = "merged_prev" if target == prev else "merged_next"
                entry["into"] = t["id"]
        log.append(entry)
    return [b for k, b in enumerate(out) if k not in remove], log
