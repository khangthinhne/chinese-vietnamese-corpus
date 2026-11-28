"""Aligner `tho`: dóng dòng Hán ↔ dòng thơ dịch (lớp tho tách theo dòng), theo từng tài liệu.

Hai chế độ, chọn theo từng tài liệu:
  1. Số dòng Hán = số dòng thơ (`positional` = 1, mặc định): dóng 1-1 theo vị trí. Bài thơ dịch giữ số câu của
     nguyên tác trong đa số trường hợp; khi đó vị trí là tín hiệu mạnh nhất, embedding chỉ thêm nhiễu.
     Bead.score = điểm cầu nối âm của cặp (Dice n-gram âm tiết giữa câu âm của dòng Hán và dòng thơ, như bertalign).
     Cờ `positional` trên mọi bead loại này. Cờ `low_score` khi cặp nghi LỆCH: một dòng thơ lân cận
     (vị trí i±1, i±2) trùng âm với dòng Hán nhiều hơn dòng thơ cùng vị trí ít nhất `shift_margin`.
     Không có cầu nối âm (bridge_weight = 0 hoặc dòng Hán không có âm): score 0, không gắn cờ lệch.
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
    options = {**BertalignAligner.options, "positional": (int, 1), "shift_margin": (float, 0.05)}

    def pair_overlap(self, src, tgt, i: int, j: int) -> float:
        """Điểm cầu nối âm giữa dòng Hán i và dòng thơ j (0 nếu không có cầu nối hoặc không có âm)."""
        if self.overlap is None:
            return 0.0
        am = self._am_text([src[i].id])
        return self.overlap.score(am, tgt[j].text) if am else 0.0

    def positional_beads(self, src, tgt) -> list[Bead]:
        n = len(src)
        beads = []
        for i in range(n):
            diag = self.pair_overlap(src, tgt, i, i)
            best_other = max((self.pair_overlap(src, tgt, i, i + d) for d in NEIGHBOR_OFFSETS if 0 <= i + d < n),
                             default=0.0)
            flags = [POSITIONAL_FLAG]
            if best_other > diag + self.opts["shift_margin"]:
                flags.append("low_score")
            beads.append(Bead((i,), (i,), min(1.0, max(0.0, diag)), tuple(flags)))
        return beads

    def align(self, src_layer, tgt_layer, src, tgt):
        n, m = len(src), len(tgt)
        if n == 0 or m == 0:
            return one_sided_beads(n, m)
        if self.opts["positional"] and n == m:
            return self.positional_beads(src, tgt)
        return super().align(src_layer, tgt_layer, src, tgt)
