"""Aligner `tho`: dóng dòng Hán ↔ dòng thơ dịch (lớp tho tách theo dòng), theo từng tài liệu.

Hai chế độ, chọn theo từng tài liệu:
  1. Số dòng Hán = số dòng thơ (`positional` = 1, mặc định): dóng 1-1 theo vị trí. Bài thơ dịch giữ số câu của
     nguyên tác trong đa số trường hợp; khi đó vị trí là tín hiệu mạnh nhất, embedding chỉ thêm nhiễu.
     Bead.score = điểm cầu nối âm của cặp (Dice n-gram âm tiết giữa câu âm của dòng Hán và dòng thơ, như bertalign).
     Cờ `positional` trên mọi bead loại này. Cờ `low_score` khi cặp nghi LỆCH: một dòng thơ lân cận
     (vị trí i±1) trùng âm với dòng Hán nhiều hơn dòng thơ cùng vị trí ít nhất `shift_margin`.
     Không có cầu nối âm (bridge_weight = 0 hoặc dòng Hán không có âm): score 0, không gắn cờ lệch.
     Dòng nghi lệch thường là chỗ người dịch ĐẢO câu (CPO_20.030: "Thừa minh, Tuyên thất" / "Thiên bảo, Quyền a" dịch
     thành "Quyền a, Thiên bảo" / "Tuyên thất, Thừa minh"). Với `merge_reordered` = 1 (mặc định), dòng i nghi lệch và
     dòng thơ lân cận j trùng âm nhất được gộp thành một bead k-k phủ đoạn min(i,j)..max(i,j) ở cả hai phía (các đoạn
     chồng nhau nối lại), cờ `positional` + `reordered`, score = cầu nối âm của cả đoạn. `merge_reordered` = 0: giữ
     1-1 và gắn `low_score` như trước.
  2. Khác số dòng: bertalign (src/alignment/bertalign.py) với embedding + cầu nối âm, bead tối đa `max_side` dòng
     mỗi phía (mặc định 4, tổng `max_total` 8). Bài có tỉ lệ dòng thơ / câu Hán > `wide_ratio` (2): trần riêng của bài
     = max(max_side, ceil(dòng thơ / câu Hán) + 2), tổng = max(max_total, trần + 1) (bài phú dịch một câu Hán dài thành
     nhiều dòng thơ, CPO_20.164: 38 câu Hán / 121 dòng thơ).
  3. Bài có câu Hán cờ `verse_line` (override `verse_lines`: lời dẫn văn xuôi + bài thơ) mà số câu thơ Hán = số dòng
     thơ: câu thơ dóng 1-1 theo vị trí như (1), câu lời dẫn là 1-0 (CPO_18 .014, .015).

Mọi tuỳ chọn của bertalign dùng được (model, bridge_weight, ...). Bead.score của hai chế độ không so được với nhau.
"""

from __future__ import annotations

import math

from src.alignment.aligners import one_sided_beads, register_aligner
from src.alignment.bertalign import BertalignAligner
from src.common.sentences import Bead
from src.segmentation.overrides import VERSE_LINE_FLAG

POSITIONAL_FLAG = "positional"
# Chỉ dòng KỀ (i±1): đợt 2 còn xét i±2 và gộp nhầm 3-3 ở CPO_19.128 tr.294, .139 tr.312 (ảnh: không đảo câu, trùng âm
# ngẫu nhiên "phúc lộc", "tịch"); mọi chỗ đảo thật đã thấy đều là hai câu kề nhau.
NEIGHBOR_OFFSETS = (-1, 1)


@register_aligner
class ThoAligner(BertalignAligner):
    name = "tho"
    options = {**BertalignAligner.options, "positional": (int, 1), "shift_margin": (float, 0.05),
               "merge_reordered": (int, 1), "wide_ratio": (float, 2.0)}

    def doc_max_side(self, n: int, m: int) -> int:
        """Trần dòng mỗi phía của bead cho một tài liệu n câu Hán / m dòng thơ."""
        base = self.opts["max_side"]
        if n and m / n > self.opts["wide_ratio"]:
            return max(base, math.ceil(m / n) + 2)
        return base

    def pair_overlap(self, src, tgt, i: int, j: int) -> float:
        """Điểm cầu nối âm giữa dòng Hán i và dòng thơ j (0 nếu không có cầu nối hoặc không có âm)."""
        if self.overlap is None:
            return 0.0
        am = self._am_text([src[i].id])
        return self.overlap.score(am, tgt[j].text) if am else 0.0

    def span_overlap(self, src, tgt, i0: int, i1: int) -> float:
        """Cầu nối âm giữa đoạn dòng Hán i0..i1-1 và đoạn dòng thơ cùng vị trí."""
        if self.overlap is None:
            return 0.0
        am = self._am_text([s.id for s in src[i0:i1]])
        return self.overlap.score(am, " ".join(t.text for t in tgt[i0:i1])) if am else 0.0

    def shifted_lines(self, src, tgt) -> dict[int, int]:
        """{dòng i nghi lệch: dòng thơ lân cận j trùng âm nhất} (j trùng hơn dòng cùng vị trí >= shift_margin)."""
        n = len(src)
        out = {}
        for i in range(n):
            diag = self.pair_overlap(src, tgt, i, i)
            others = {i + d: self.pair_overlap(src, tgt, i, i + d) for d in NEIGHBOR_OFFSETS if 0 <= i + d < n}
            if others:
                j = max(others, key=lambda k: (others[k], -abs(k - i)))
                if others[j] > diag + self.opts["shift_margin"]:
                    out[i] = j
        return out

    def positional_beads(self, src, tgt) -> list[Bead]:
        n = len(src)
        shifted = self.shifted_lines(src, tgt)
        if not self.opts["merge_reordered"]:
            return [Bead((i,), (i,), min(1.0, max(0.0, self.pair_overlap(src, tgt, i, i))),
                         (POSITIONAL_FLAG, "low_score") if i in shifted else (POSITIONAL_FLAG,))
                    for i in range(n)]
        spans: list[list[int]] = []                      # [lo, hi] gộp, đã nối các đoạn chồng nhau
        for lo, hi in sorted((min(i, j), max(i, j)) for i, j in shifted.items()):
            if spans and lo <= spans[-1][1]:
                spans[-1][1] = max(spans[-1][1], hi)
            else:
                spans.append([lo, hi])
        start = {lo: hi for lo, hi in spans}
        beads, i = [], 0
        while i < n:
            if i in start:
                hi = start[i]
                idx = tuple(range(i, hi + 1))
                beads.append(Bead(idx, idx, min(1.0, max(0.0, self.span_overlap(src, tgt, i, hi + 1))),
                                  (POSITIONAL_FLAG, "reordered")))
                i = hi + 1
                continue
            beads.append(Bead((i,), (i,), min(1.0, max(0.0, self.pair_overlap(src, tgt, i, i))), (POSITIONAL_FLAG,)))
            i += 1
        return beads

    def verse_subset_beads(self, src, tgt, verse: list[int]) -> list[Bead]:
        """Câu thơ Hán (chỉ số `verse`, tăng dần) dóng theo vị trí với các dòng thơ; câu khác là 1-0."""
        sub = self.positional_beads([src[i] for i in verse], tgt)
        mapped = [Bead(tuple(verse[i] for i in b.src), b.tgt, b.score, b.flags) for b in sub]
        by_first = {b.src[0]: b for b in mapped}
        beads, i = [], 0
        while i < len(src):
            if i in by_first:
                beads.append(by_first[i])
                i = by_first[i].src[-1] + 1
            else:
                beads.append(Bead((i,), (), 0.0, ("unaligned",)))
                i += 1
        return beads

    def align(self, src_layer, tgt_layer, src, tgt):
        n, m = len(src), len(tgt)
        if n == 0 or m == 0:
            return one_sided_beads(n, m)
        if self.opts["positional"] and n == m:
            return self.positional_beads(src, tgt)
        verse = [i for i, s in enumerate(src) if VERSE_LINE_FLAG in s.flags]
        if self.opts["positional"] and verse and len(verse) == m:
            return self.verse_subset_beads(src, tgt, verse)
        side = self.doc_max_side(n, m)
        if side == self.opts["max_side"]:
            return super().align(src_layer, tgt_layer, src, tgt)
        saved = dict(self.opts)
        self.opts["max_side"], self.opts["max_total"] = side, max(saved["max_total"], side + 1)
        try:
            return super().align(src_layer, tgt_layer, src, tgt)
        finally:
            self.opts.update(saved)
