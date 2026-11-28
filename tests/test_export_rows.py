"""Hàng file nộp 4 cột: đoạn Hán nhỏ nhất chứa trọn mọi bead của cả ba cặp; không lặp câu Việt; ô trống có nguyên nhân."""
from src.alignment.rows import build_rows, row_spans
from src.common.sentences import Sentence

HAN = ["江山千古在", "風月一身閒", "歸來尋舊路", "白髮對青山"]


def han(doc="D1", texts=HAN, start=0):
    return [Sentence(id=f"W.han.{start + k:05d}", text=t, pages=[10 + k // 2], document_id=doc)
            for k, t in enumerate(texts)]


def bead(src, tgt, text, flags=()):
    return {"id": "b", "src_ids": list(src), "tgt_ids": list(tgt), "tgt_text": text, "flags": list(flags)}


def ids(sents, *k):
    return [sents[i].id for i in k]


def test_rows_am_1_1_nghia_2_1_tho_couplets():
    h = han()
    am = [bead(ids(h, k), [f"a{k}"], f"Âm {k}") for k in range(4)]
    nghia = [bead(ids(h, 0, 1), ["n0"], "Nghĩa câu 1-2."), bead(ids(h, 2, 3), ["n1"], "Nghĩa câu 3-4.")]
    tho = [bead(ids(h, 0, 1), ["t0", "t1"], "Thơ 1, thơ 2."), bead(ids(h, 2, 3), ["t2", "t3"], "Thơ 3, thơ 4.")]
    rows = build_rows(h, {"am": am, "nghia": nghia, "tho": tho}, {"am": {"D1"}, "nghia": {"D1"}, "tho": {"D1"}})
    assert [r.han_ids for r in rows] == [ids(h, 0, 1), ids(h, 2, 3)]
    assert rows[0].han == "江山千古在風月一身閒"
    assert rows[0].cells == {"am": "Âm 0 Âm 1", "nghia": "Nghĩa câu 1-2.", "tho": "Thơ 1, thơ 2."}
    assert rows[1].cells == {"am": "Âm 2 Âm 3", "nghia": "Nghĩa câu 3-4.", "tho": "Thơ 3, thơ 4."}
    every = " ".join(v for r in rows for v in r.cells.values())
    for text in ("Nghĩa câu 1-2.", "Thơ 3, thơ 4.", "Âm 1"):
        assert every.count(text) == 1                                   # không lặp câu Việt ở hai hàng


def test_row_boundaries_only_where_all_three_agree():
    # nghĩa gộp 1-2, thơ gộp 2-3 -> cả ba chỉ cùng có ranh giới trước câu 0 và sau câu 3: một hàng
    assert row_spans(4, [[1, 2], [0, 1]]) == [(0, 3), (3, 4)]
    assert row_spans(5, [[0, 1], [1, 2], [3, 4]]) == [(0, 3), (3, 5)]
    assert row_spans(3, []) == [(0, 1), (1, 2), (2, 3)]


def test_empty_cell_reasons():
    h = han()
    am = [bead(ids(h, k), [f"a{k}"], f"Âm {k}") for k in range(4)]
    nghia = [bead(ids(h, 0), ["n0"], "N0"), bead(ids(h, 1), [], "", ["unaligned"]),
             bead(ids(h, 2), ["n2"], "N2"), bead(ids(h, 3), ["n3"], "N3")]
    rows = build_rows(h, {"am": am, "nghia": nghia, "tho": []}, {"am": {"D1"}, "nghia": {"D1"}, "tho": set()})
    assert len(rows) == 4
    assert rows[1].cells["nghia"] is None and rows[1].empty_reason["nghia"] == "bead_1_0"
    assert rows[0].empty_reason["tho"] == "no_layer"                     # bài không có dịch thơ
    rows = build_rows(h, {"am": am, "nghia": nghia, "tho": None}, {"am": {"D1"}, "nghia": {"D1"}, "tho": set()})
    assert rows[0].empty_reason["tho"] == "no_alignment"


def test_rows_never_cross_documents_and_keep_order():
    h = han("D1", HAN[:2]) + han("D2", HAN[2:], start=2)
    am = [bead(ids(h, k), [f"a{k}"], f"Âm {k}") for k in range(4)]
    rows = build_rows(h, {"am": am, "nghia": [], "tho": []}, {"am": {"D1", "D2"}, "nghia": set(), "tho": set()})
    assert [r.document_id for r in rows] == ["D1", "D1", "D2", "D2"]
    assert [r.cells["am"] for r in rows] == ["Âm 0", "Âm 1", "Âm 2", "Âm 3"]
