"""Aligner `tho`: dóng dòng Hán ↔ dòng thơ dịch (lớp tho tách theo dòng), theo từng tài liệu.

Hai chế độ, chọn theo từng tài liệu:
  1. Số dòng Hán = số dòng thơ (`positional` = 1, mặc định): dóng 1-1 theo vị trí. Bài thơ dịch giữ số câu của
     nguyên tác trong đa số trường hợp; khi đó vị trí là tín hiệu mạnh nhất, embedding chỉ thêm nhiễu.
     Bead.score = điểm cầu nối âm của cặp (Dice n-gram âm tiết giữa câu âm của dòng Hán và dòng thơ, như bertalign).
     Cờ `positional` trên mọi bead loại này. Cờ `low_score` khi cặp nghi LỆCH: một dòng thơ lân cận
     (vị trí i±1, i±2) trùng âm với dòng Hán nhiều hơn dòng thơ cùng vị trí ít nhất `shift_margin`.
     Không có cầu nối âm (bridge_weight = 0 hoặc dòng Hán không có âm): score 0, không gắn cờ lệch.
     Dòng nghi lệch thường là chỗ người dịch ĐẢO câu (CPO_20.030: "Thừa minh, Tuyên thất" / "Thiên bảo, Quyền a" dịch
     thành "Quyền a, Thiên bảo" / "Tuyên thất, Thừa minh"). Với `merge_reordered` = 1 (mặc định), dòng i nghi lệch và
     dòng thơ lân cận j trùng âm nhất được gộp thành một bead k-k phủ đoạn min(i,j)..max(i,j) ở cả hai phía (các đoạn
     chồng nhau nối lại), cờ `positional` + `reordered`, score = cầu nối âm của cả đoạn. `merge_reordered` = 0: giữ
     1-1 và gắn `low_score` như trước.
  2. Khác số dòng: bertalign (src/alignment/bertalign.py) với embedding + cầu nối âm, bead tối đa `max_side` dòng
     mỗi phía (mặc định 4, tổng `max_total` 8).

Mọi tuỳ chọn của bertalign dùng được (model, bridge_weight, ...). Bead.score của hai chế độ không so được với nhau.
"""

from __future__ import annotations

from src.alignment.aligners import one_sided_beads, register_aligner
from src.alignment.bertalign import BertalignAligner
from src.common.sentences import Bead

POSITIONAL_FLAG = "positional"
NEIGHBOR_OFFSETS = (-2, -1, 1, 2)


@register_aligner
class ThoAligner(BertalignAligner):
    name = "tho"
    options = {**BertalignAligner.options, "positional": (int, 1), "shift_margin": (float, 0.05),
               "merge_reordered": (int, 1)}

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

    def align(self, src_layer, tgt_layer, src, tgt):
        n, m = len(src), len(tgt)
        if n == 0 or m == 0:
            return one_sided_beads(n, m)
        if self.opts["positional"] and n == m:
            return self.positional_beads(src, tgt)
        return super().align(src_layer, tgt_layer, src, tgt)
