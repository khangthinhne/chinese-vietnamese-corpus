"""Đợt han-tho 3 (2026-11-29): chú thích không số không cắt khối thơ, override verse_lines (lời dẫn + thơ Hán),
trần bead theo bài, chỉ gộp đảo câu ở dòng kề, dòng dịch lẻ 0-1 khi xuất file nộp."""
from src.alignment.aligners import ALIGNERS
from src.alignment.orphans import meter, orphan_kind, resolve_orphans
from src.cleaning.model import RawLine
from src.segmentation import streams
from src.segmentation.layers import assign_document_unified, in_verse_block
from src.segmentation.model import Document, OcrLine
from src.segmentation.overrides import VERSE_LINE_FLAG, parse_overrides, verse_line_ids
from src.segmentation.sentences import SentenceConfig, make_sentences

CFG = {"han": {"start_patterns": [r"^\s*[一-鿿]{2,12}\s*$"]},
       "am": {"heading_mode": True, "start_patterns": [r"^PHI[ÊE]N\s+ÂM"], "end_patterns": [r"^DỊCH\s+NGHĨA"]},
       "nghia": {"heading_mode": True, "start_patterns": [r"^DỊCH\s+NGHĨA"], "end_patterns": [r"^DỊCH\s+TH[ƠO]"]},
       "tho": {"heading_mode": True, "optional": True, "start_patterns": [r"^DỊCH\s+TH[ƠO]"]}}


def line(stream, page, idx, text):
    return OcrLine(page=page, index=idx, text=text, bbox=(0, 100 * idx, 100, 100 * idx + 10), writing_system=stream,
                   source_id=f"{stream}.P{page:04d}.L{idx:03d}")


def assign(rows, **kw):
    lines = [line(s, p, i, t) for i, (s, p, t) in enumerate(rows, 1)]
    doc = Document(id="W.001", pages=sorted({p for _, p, _ in rows}), lines=lines)
    return assign_document_unified("W", doc, CFG, {}, keep_line=streams.keep_line, dropped={},
                                   implicit_next={"han": "am"}, title_next={"am": "nghia"},
                                   is_header=streams.header_predicate(lines), **kw)


# CPO_20.193 (Văn điểu thanh tức hứng, PDF tr.752-753): câu thơ dịch "Tú phu: người trung thần," trông như mục chú
# thích không số (thuật ngữ "Tú Phu" có trong lớp âm) và từng cắt 10/13 dòng thơ.
HAN_193 = ["清晨坐閒院", "傾耳聽鳥咮", "一聲叫秀夫", "一聲叫姑惡", "秀夫是忠臣", "姑惡是孝婦"]
AM_193 = ["Thanh thần tọa nhàn viện,", "Khuynh nhĩ thính điểu hủ.", "Nhất thanh khiếu \"Tú Phu\",",
          "Nhất thanh khiếu \"Cô ố\".", "Tú Phu thị trung thần,", "Cô ố thị hiếu phụ."]
THO_193 = ["Nhà vắng buổi sớm mai,", "Lắng tai nghe chim gụ.", "Một tiếng kêu \"Cô ố\".", "Tú phu: người trung thần,",
           "Cô ố: nàng hiếu phụ.", "Người trung hiếu xa rồi."]


def rows_193(extra=()):
    return ([("han", 752, h) for h in HAN_193] + [("vie", 752, "PHIÊN ÂM:")] + [("vie", 752, a) for a in AM_193]
            + [("vie", 753, "DỊCH THƠ:")] + [("vie", 753, t) for t in THO_193] + list(extra))


def test_verse_line_like_note_kept_in_tho_cpo20_193():
    res = assign(rows_193(), note_entry_ends={"am", "nghia", "tho"})
    assert [r.text for r in res.lines["tho"]] == THO_193
    assert sum(r["reason"] == "unnumbered_note_in_verse_kept" for r in res.review) == 2
    assert not any(r["reason"] == "unnumbered_note_entry" for r in res.review)


def test_real_note_after_complete_translation_still_ends_layer():
    # bản dịch đã đủ 6 dòng = 6 câu Hán: dòng "Tú Phu: ..." sau đó là chú thích (dù trùng số âm tiết)
    extra = [("vie", 753, "Tú Phu: người đời Tống."), ("vie", 753, "Cô ố: tên một loài chim.")]
    res = assign(rows_193(extra), note_entry_ends={"am", "nghia", "tho"})
    assert [r.text for r in res.lines["tho"]] == THO_193
    assert sum(r["reason"] == "unnumbered_note_entry" for r in res.review) == 1


def test_in_verse_block_rules():
    assert in_verse_block("Tú phu: người trung thần,", [5, 5, 5])
    assert not in_verse_block("Tú phu: người trung thần,", [5])                   # chưa đủ 2 dòng
    assert not in_verse_block("Lạp Đinh: Tên núi thuộc Nghệ An nổi tiếng,", [7, 7, 7])   # 9 âm tiết: lệch khuôn
    assert not in_verse_block("Tú phu: người trung thần,", [5, 5, 5], n_layer=8, n_han=8)  # đã hết bài


def test_verse_lines_override_and_sentence_split():
    ovs = parse_overrides([{"start_page": 357, "action": "verse_lines", "han_prefix": "題旅", "verse_prefix": "嗟君",
                            "reason": "lời dẫn + bài minh"}])
    han = [line("han", 357, k, t) for k, t in enumerate(
        ["臨岐悽斷，復", "爲銘曰：", "嗟君没世委空裳，", "幾度勞心翰墨場。"], 1)]
    ids, review = verse_line_ids("W", "W.001", han, ovs)
    assert ids == {han[2].source_id, han[3].source_id} and review[0]["reason"] == "document_override"
    raw = [RawLine(id=f"W.001.P0357.S{k:03d}", page=357, text=h.text,
                   flags=[VERSE_LINE_FLAG] if h.source_id in ids else []) for k, h in enumerate(han, 1)]
    sents, _ = make_sentences("W", "han", raw, SentenceConfig(split="auto"))
    assert [s.text for s in sents] == ["臨岐悽斷，復爲銘曰：", "嗟君没世委空裳，", "幾度勞心翰墨場。"]


def test_doc_max_side_for_wide_docs():
    a = ALIGNERS["tho"]()
    assert a.doc_max_side(38, 121) == 6           # CPO_20.164: ceil(121/38) + 2
    assert a.doc_max_side(10, 15) == 4            # tỉ lệ <= 2: giữ 4
    assert a.doc_max_side(10, 60) == 8


def test_orphan_kinds():
    assert orphan_kind('1. "Hình nhi thượng" là cái siêu vật chất.', "tho") == "note"
    assert orphan_kind("Tự là Đông Hy, hiệu là Nghệ Điền, sinh năm Kỷ Tỵ (1749).", "tho") == "biography"
    assert orphan_kind("BÙI DƯƠNG LỊCH", "tho") == "name"
    assert orphan_kind("Hà Châu Thanh Thúy", "tho") == "name"
    assert orphan_kind("Nguyễn Văn Bách dịch", "tho") == "name"
    assert orphan_kind("Chén cạn, say nghiêng ngả trước bếp nấu rượu.", "tho", 7) == "nghia_leak"
    assert orphan_kind("Chén cạn, say nghiêng ngả trước bếp nấu rượu.", "tho", None) == "translation"
    assert orphan_kind("Con hãy ghi nhớ!", "tho", None) == "translation"
    assert meter(["Một hai ba bốn năm sáu bảy,"] * 7 + ["Một hai ba"]) == 7
    assert meter(["Một hai", "Một hai ba", "Một hai ba bốn"]) is None


def bead(i, src, tgt, text="", doc="D1", flags=()):
    return {"id": f"b{i}", "document_id": doc, "kind": f"{len(src)}-{len(tgt)}", "score": 0.5, "flags": list(flags),
            "src_ids": list(src), "tgt_ids": list(tgt), "src_text": "", "tgt_text": text, "pages": {}}


def test_resolve_orphans_merge_and_drop():
    beads = [bead(1, ["h1"], [], flags=["unaligned"]),          # 1-0: giữ hàng Hán, nhận dòng dịch kề sau
             bead(2, [], ["t1"], "Con hãy ghi nhớ!", flags=["unaligned"]),
             bead(3, ["h2"], ["t2"], "Câu hai,"),
             bead(4, [], ["t3"], "BÙI DƯƠNG LỊCH", flags=["unaligned"]),
             bead(5, [], ["t4"], "Câu đầu bài sau,", doc="D2", flags=["unaligned"]),
             bead(6, ["h3"], ["t5"], "câu tiếp.", doc="D2")]
    out, log = resolve_orphans(beads, "tho")
    assert [b["id"] for b in out] == ["b1", "b3", "b6"]
    assert out[0]["tgt_ids"] == ["t1"] and "unaligned" not in out[0]["flags"] and out[0]["kind"] == "1-1"
    assert out[2]["tgt_ids"] == ["t4", "t5"] and out[2]["tgt_text"] == "Câu đầu bài sau, câu tiếp."
    assert [(e["id"], e["kind"], e["action"]) for e in log] == [
        ("b2", "translation", "merged_prev"), ("b4", "name", "dropped"), ("b5", "translation", "merged_next")]
    assert all(b["src_ids"] for b in out)                       # không còn bead 0-1: không có hàng ô Hán trống


def test_verse_subset_positional_with_preface():
    # CPO_18.014: 3 câu lời dẫn + 4 câu thơ Hán (override verse_lines) / 4 dòng thơ dịch -> thơ 1-1, lời dẫn 1-0
    from src.common.sentences import Sentence
    han = [Sentence(id=f"W.han.{k:05d}", text=t, pages=[357], document_id="D",
                    flags=[VERSE_LINE_FLAG] if k >= 3 else [])
           for k, t in enumerate(["余元和乙未歲落第。", "問其疾苦住止。", "臨岐悽斷，復爲銘曰", "嗟君没世委空裳",
                                  "幾度勞心翰墨場。", "半面爲君申一慟", "不知何處是家鄉。"])]
    tho = [Sentence(id=f"W.tho.{k:05d}", text=t, pages=[360], document_id="D")
           for k, t in enumerate(["Ôi bác lìa đời, tôi túi không,", "Bao phen lều chõng những long đong.",
                                  "Tương tri tỏ chút tình thương cảm,", "Nhà cửa nơi nào để ngóng trông?"])]
    beads = ALIGNERS["tho"]().align("han", "tho", han, tho)
    assert [(b.src, b.tgt) for b in beads] == [((0,), ()), ((1,), ()), ((2,), ()), ((3,), (0,)), ((4,), (1,)),
                                               ((5,), (2,)), ((6,), (3,))]
    assert beads[0].flags == ("unaligned",) and "positional" in beads[3].flags


def test_verse_lines_count_limits_marked_lines():
    ovs = parse_overrides([{"start_page": 363, "action": "verse_lines", "han_prefix": "送馬植", "verse_prefix": "截竹",
                            "count": 2, "reason": "x"}])
    han = [line("han", 363, k, t) for k, t in enumerate(["甚，見白衣吟曰：", "截竹爲筒作笛吹，", "鳳凰池上鳳凰飛。",
                                                         "邀問則失之矣。"], 1)]
    ids, _ = verse_line_ids("W", "W.001", han, ovs)
    assert ids == {han[1].source_id, han[2].source_id}
