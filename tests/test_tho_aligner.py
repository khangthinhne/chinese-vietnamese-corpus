"""Aligner `tho` (1-1 theo vị trí khi số dòng bằng nhau, ngược lại bertalign) và chấm han-tho theo cột "Dịch thơ"."""
import importlib.util
from pathlib import Path

from src.alignment.aligners import ALIGNERS
from src.alignment.bertalign import BertalignAligner, OverlapScorer
from src.common.sentences import Bead, Sentence

ROOT = Path(__file__).resolve().parents[1]


def sent(layer, k, text, doc="W.001"):
    return Sentence(id=f"W.{layer}.{k:05d}", text=text, pages=[1], document_id=doc)


HAN = ["江山千古在", "風月一身閒", "歸來尋舊路", "白髮對青山"]
AM = ["Giang sơn thiên cổ tại", "Phong nguyệt nhất thân nhàn", "Quy lai tầm cựu lộ", "Bạch phát đối thanh sơn"]
THO = ["Giang sơn nghìn thuở vẫn còn đây", "Gió trăng một tấm thân nhàn", "Quy về tìm lối cũ",
       "Tóc bạc ngồi trước thanh sơn"]


def aligner_with_bridge(han, am, tho, **opts):
    a = ALIGNERS["tho"](bridge_weight=3, **opts)
    a.bridge = {s.id: [(k, t)] for k, (s, t) in enumerate(zip(han, am))}
    a.overlap = OverlapScorer([t.text for t in tho], (1.0, 2.0, 3.0))
    return a


def test_positional_when_counts_equal():
    han = [sent("han", k, t) for k, t in enumerate(HAN)]
    tho = [sent("tho", k, t) for k, t in enumerate(THO)]
    beads = aligner_with_bridge(han, AM, tho).align("han", "tho", han, tho)
    assert [(b.src, b.tgt) for b in beads] == [((k,), (k,)) for k in range(4)]
    assert all("positional" in b.flags for b in beads)
    assert not any("low_score" in b.flags for b in beads)
    assert all(0.0 <= b.score <= 1.0 for b in beads) and beads[0].score > 0


def test_positional_flags_swapped_lines():
    han = [sent("han", k, t) for k, t in enumerate(HAN)]
    swapped = [THO[1], THO[0], THO[2], THO[3]]                      # người dịch đảo hai câu đầu
    tho = [sent("tho", k, t) for k, t in enumerate(swapped)]
    beads = aligner_with_bridge(han, AM, tho, merge_reordered=0).align("han", "tho", han, tho)
    assert "low_score" in beads[0].flags and "low_score" in beads[1].flags
    assert "low_score" not in beads[3].flags


def test_swapped_lines_merged_into_2_2():
    han = [sent("han", k, t) for k, t in enumerate(HAN)]
    swapped = [THO[0], THO[2], THO[1], THO[3]]                      # đảo câu 2 và 3
    tho = [sent("tho", k, t) for k, t in enumerate(swapped)]
    beads = aligner_with_bridge(han, AM, tho).align("han", "tho", han, tho)
    assert [(b.src, b.tgt) for b in beads] == [((0,), (0,)), ((1, 2), (1, 2)), ((3,), (3,))]
    assert beads[1].flags == ("positional", "reordered") and beads[1].score > 0
    assert not any("low_score" in b.flags for b in beads)


def test_distance_two_similarity_not_merged():
    # CPO_19.128 tr.294, .139 tr.312: trùng âm ngẫu nhiên ở dòng cách 2 vị trí, ảnh cho thấy không đảo câu
    han = [sent("han", k, t) for k, t in enumerate(HAN)]
    far = [THO[2], THO[1], THO[0], THO[3]]                          # câu 1 và 3 đổi chỗ (cách 2 dòng)
    tho = [sent("tho", k, t) for k, t in enumerate(far)]
    beads = aligner_with_bridge(han, AM, tho).align("han", "tho", han, tho)
    assert [(b.src, b.tgt) for b in beads] == [((k,), (k,)) for k in range(4)]
    assert not any("reordered" in b.flags or "low_score" in b.flags for b in beads)


def test_unequal_counts_use_bertalign(monkeypatch):
    calls = []

    def fake(self, src_layer, tgt_layer, src, tgt):
        calls.append((len(src), len(tgt)))
        return [Bead(tuple(range(len(src))), tuple(range(len(tgt))), 0.5)]

    monkeypatch.setattr(BertalignAligner, "align", fake)
    han = [sent("han", k, t) for k, t in enumerate(HAN)]
    tho = [sent("tho", k, t) for k, t in enumerate(THO[:3])]
    beads = ALIGNERS["tho"]().align("han", "tho", han, tho)
    assert calls == [(4, 3)] and "positional" not in beads[0].flags
    positional_off = ALIGNERS["tho"](positional=0)
    positional_off.align("han", "tho", han, [sent("tho", k, t) for k, t in enumerate(THO)])
    assert calls[-1] == (4, 4)


def test_empty_side_is_unaligned():
    han = [sent("han", k, t) for k, t in enumerate(HAN[:2])]
    beads = ALIGNERS["tho"]().align("han", "tho", han, [])
    assert [b.flags for b in beads] == [("unaligned",), ("unaligned",)]


def _eval_module():
    spec = importlib.util.spec_from_file_location("eval_han_nghia", ROOT / "scripts" / "eval_han_nghia.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_gold_tho_field_and_khong_co():
    ev = _eval_module()
    rows = [{"row": f"r{k}", "page": 1, "han": h, "nghia": "", "tho": t, "tt_tho": tt}
            for k, (h, t, tt) in enumerate([(HAN[0], THO[0], "OK"), (HAN[1], "", "OMISSION"),
                                             (HAN[2], THO[2], "OK"), (HAN[3], "", "KHONG_CO")])]
    han = [sent("han", k, t) for k, t in enumerate(HAN)]
    tho = [sent("tho", k, t) for k, t in enumerate([THO[0], THO[2]])]
    g = ev.build_gold(rows, han, tho, field="tho")
    pairs = {(tuple(b["src_ids"]), tuple(b["tgt_ids"])) for b in g["beads"]}
    assert pairs == {((han[0].id,), (tho[0].id,)), ((han[1].id,), ()), ((han[2].id,), (tho[1].id,)), ((han[3].id,), ())}
