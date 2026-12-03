"""Sửa theo nhận xét người kiểm (TA) 2026-12-03: dòng đầu bài nhất quán hai phía, chùm thơ có tiểu đề, bính âm Qwen
bịa, TSV không quoting."""
from types import SimpleNamespace

import pytest

from src.alignment.export import read_raw_tsv, write_raw_tsv
from src.cleaning.metadata import HAN_SALUTATION_RE, classify_leading_block
from src.cleaning.model import MetadataConfig, RawLine
from src.ocr.script_filter import toneless_pinyin, vie_reject_reason
from src.segmentation.layers import (am_title_lines, cluster_parts, redistribute_tho, subtitle_lines,
                                     subtitle_number)
from src.segmentation.model import LayerLine, OcrLine


# ---------------------------------------------------------------- TSV thô
def test_raw_tsv_keeps_quotes_and_roundtrips(tmp_path):
    rows = [["漢", '"Vực sâu băng mỏng" hãy đừng quên.', "", 'a "b" c']]
    p = tmp_path / "x.tsv"
    write_raw_tsv(p, ["Hán", "Dịch âm", "Dịch nghĩa", "Dịch thơ"], rows)
    text = p.read_text(encoding="utf-8-sig")
    assert '"""' not in text and '\t"Vực sâu băng mỏng" hãy đừng quên.\t' in text
    assert read_raw_tsv(p) == [["Hán", "Dịch âm", "Dịch nghĩa", "Dịch thơ"], rows[0]]


def test_raw_tsv_rejects_tab_or_newline(tmp_path):
    with pytest.raises(ValueError):
        write_raw_tsv(tmp_path / "x.tsv", ["a"], [["x\ty"]])
    with pytest.raises(ValueError):
        write_raw_tsv(tmp_path / "x.tsv", ["a"], [["x\ny"]])


# ---------------------------------------------------------------- bính âm Qwen bịa (CPO_19 tr.349)
@pytest.mark.parametrize("line", ["Tian Feng Ji Rong Yi Zai Zuo", "Hai Men Er Shu Pan Jia Xiang",
                                  "Jian You Qing Shi Nan Xiang Wei", "Du De Lan Feng Dao Cao Tang",
                                  "Shuò Nán shì jiè dié yíng shū"])
def test_toneless_pinyin_rejected(line):
    assert toneless_pinyin(line) and vie_reject_reason(line) == "pinyin"


@pytest.mark.parametrize("line", ["Tran Hung Dao", "Bán yểm liêm lung dạ nhật trường,", "Hai Ba Trung",
                                  "Hai Men", "Lý Miếu hòa nam!", "Bản A.1579: Giang.",
                                  "Nghệ tổ đương sơ tuyết dạ trù,"])
def test_vietnamese_not_pinyin(line):
    assert not toneless_pinyin(line)


# ---------------------------------------------------------------- lời chào đầu thư (CPO_18.005)
def _raw(texts, doc="CPO_18.005"):
    return [RawLine(id=f"{doc}.P0234.S{k:03d}", page=234, text=t, raw_text=t, document_id=doc)
            for k, t in enumerate(texts, 1)]


def test_han_salutation_is_body_not_author():
    cfg = MetadataConfig(title_patterns=[r"^\s*\d{1,3}\s*[·.．、﹒)]"])
    kept, md = classify_leading_block(_raw(["5. 與道高法師書", "李淼和南", "雅論明受悟之津，爰自疑得："]), cfg, "han")
    assert [x.text for x in kept] == ["李淼和南", "雅論明受悟之津，爰自疑得："]
    assert {o.field for o in md.fields} == {"title"}
    assert HAN_SALUTATION_RE.search("李淼和南！")


def test_forced_am_title_then_author_then_salutation_body():
    lines = _raw(["Dữ Đạo Cao Pháp Sư Thư (II)", "LÝ MIỄU", "Lý Miếu hòa nam!", "Nhã luận minh thụ ngộ chi tân,"])
    kept, md = classify_leading_block(lines, MetadataConfig(attribution_patterns=[r"^\*"]), "am",
                                      forced_title_ids=frozenset({lines[0].id}))
    assert [x.text for x in kept] == ["Lý Miếu hòa nam!", "Nhã luận minh thụ ngộ chi tân,"]
    assert {o.field: o.text for o in md.fields} == {"title": "Dữ Đạo Cao Pháp Sư Thư (II)", "author": "LÝ MIỄU"}


def test_am_title_lines_match_han_title_readings():
    am = ["Dữ Đạo Cao Pháp Sư Thư (II)", "LÝ MIỄU", "Lý Miếu hòa nam!", "Nhã luận minh thụ ngộ chi tân,"]
    assert am_title_lines(am, "5. 與道高法師書", "resources/han_viet.tsv") == [0]
    assert am_title_lines(["Nhã luận minh thụ ngộ chi tân"], "5. 與道高法師書", "resources/han_viet.tsv") == []
    assert am_title_lines(am, "", "resources/han_viet.tsv") == []


def test_viet_upper_title_continues_after_marker():
    lines = _raw(["VI", "ĐỀ BỨC TRANH PHAO SƠN", "Núi biếc chót vót gối trên dòng sông lạnh,"], "CPO_20.026")
    kept, md = classify_leading_block(lines, MetadataConfig(attribution_patterns=[r"dịch$"]), "nghia",
                                      forced_title_ids=frozenset({lines[0].id}))
    assert [x.text for x in kept] == ["Núi biếc chót vót gối trên dòng sông lạnh,"]


# ---------------------------------------------------------------- chùm thơ (CPO_20.026)
def test_subtitle_number():
    assert subtitle_number("han", "（六）题抛山图") == 6
    assert subtitle_number("am", "(Lục)") == 6 and subtitle_number("am", "(nhất)") == 1
    assert subtitle_number("nghia", "VI") == 6 and subtitle_number("nghia", "Vin mỏm đá") is None
    assert subtitle_number("han", "攀磴捫罐見土顏") is None


def _ocr(texts, page=57, start=1, ws="vie"):
    return [OcrLine(page=page, index=start + i, text=t, source_id=f"{ws}.P{page:04d}.L{start + i:03d}",
                    writing_system=ws) for i, t in enumerate(texts)]


def _cluster():
    han = _ocr(["（一）題天行圖", "攀磴捫罐見土顏", "葫麻飽後卻思還", "倦緣微幸難重遇", "猶勝巫峰一夢間",
                "（六）题抛山图", "危崖箐翠枕寒流", "浩渺煙波湧六頭", "光景幾經塵劫換", "東阿君宰著清遊"], ws="han")
    am = _ocr(["Đề bảo chân quán hiên bích họa", "(Nhất)", "Đề Thiên Thai Đồ", "a1,", "a2.", "a3,", "a4.",
               "(Lục)", "Đề Phao Sơn Đồ", "b1,", "b2.", "b3,", "b4."], page=58)
    nghia = _ocr(["TÁM BÀI TUYỆT CÚ", "I", "ĐỀ BỨC TRANH THIÊN THAI", "n1,", "n2.", "VI",
                  "ĐỀ BỨC TRANH PHAO SƠN", "m1,", "m2."], page=59)
    return {"han": han, "am": am, "nghia": nghia}


def test_cluster_parts_split_by_numbered_subtitles():
    parts = cluster_parts(_cluster())
    assert parts is not None and len(parts) == 2
    assert [x.text for x in parts[0]["han"]][0] == "（一）題天行圖" and len(parts[0]["han"]) == 5
    assert parts[0]["am"][0].text == "Đề bảo chân quán hiên bích họa"       # nhan đề chung thuộc bài 1
    assert [x.text for x in parts[1]["nghia"]][:2] == ["VI", "ĐỀ BỨC TRANH PHAO SƠN"]
    forced = subtitle_lines(parts[0], first_part=True)
    titles = {x.text for layer in parts[0].values() for x in layer if id(x) in forced}
    assert titles == {"（一）題天行圖", "Đề bảo chân quán hiên bích họa", "(Nhất)", "Đề Thiên Thai Đồ",
                      "TÁM BÀI TUYỆT CÚ", "I", "ĐỀ BỨC TRANH THIÊN THAI"}


def test_cluster_not_split_when_markers_disagree():
    g = _cluster()
    g["am"] = [x for x in g["am"] if x.text != "(Lục)"]
    assert cluster_parts(g) is None
    assert cluster_parts({"han": _ocr(["（一）題天行圖", "攀磴"], ws="han")}) is None


def test_redistribute_tho_by_han_line_counts():
    g = _cluster()
    parts = cluster_parts(g)
    forced = subtitle_lines(parts[0], True) | subtitle_lines(parts[1], False)
    tho = [LayerLine(id=f"x.L{k}", document_id="CPO_20.026.2", layer="tho", page=59, text=t, source_ids=[f"s{k}"])
           for k, t in enumerate(["t1", "t2", "t3", "t4", "u1", "u2", "u3", "u4", "Đào Phương Bình dịch"])]
    kids = [SimpleNamespace(document_id="CPO_20.026.1", lines={}),
            SimpleNamespace(document_id="CPO_20.026.2", lines={"tho": tho})]
    review: list = []
    redistribute_tho(kids, parts, forced, review, "CPO_20")
    assert [x.text for x in kids[0].lines["tho"]] == ["t1", "t2", "t3", "t4"]
    assert [x.text for x in kids[1].lines["tho"]] == ["u1", "u2", "u3", "u4", "Đào Phương Bình dịch"]
    assert {x.document_id for x in kids[0].lines["tho"]} == {"CPO_20.026.1"} and not review


# ---------------------------------------------------------------- nhan đề Việt có hậu tố / nửa hoa / của bài kế
def test_vi_title_with_suffix_and_mixed_case_is_metadata():
    from src.cleaning.metadata import _vi_metadata_like
    assert _vi_metadata_like("XÓM NÚI (a)") and _vi_metadata_like("TẾT NGUYÊN ĐÁN (năm Đinh Mùi)")
    assert _vi_metadata_like("Khai Bút Ở QUÁN KHÁCH") and _vi_metadata_like("NÚI YÊN(1)")
    assert not _vi_metadata_like("Lý Miễu xin kính lễ!") and not _vi_metadata_like("Hoan Châu, Ái Châu")
    assert not _vi_metadata_like("Cửa trời rộng mở, ngẩng tráng cảnh xuân xinh tươi,")


def test_trailing_title_of_next_document_dropped():
    from src.segmentation.layers import trailing_title_lines
    lines = _ocr(["Hầu khiến chí ta, đạo trời rộng ngỏ!", "Ngô Linh Ngọc dịch", "NGUYỄN ĐỀ"])
    assert [x.text for x in trailing_title_lines(lines)] == ["NGUYỄN ĐỀ"]
    assert trailing_title_lines(_ocr(["Câu thơ một,", "Câu thơ hai."])) == []
    assert trailing_title_lines(_ocr(["XÓM NÚI"])) == []          # không gỡ hết cả lớp


def test_author_bio_after_translator_line_dropped():
    from src.segmentation.layers import trailing_title_lines
    lines = _ocr(["Hầu khiến chí ta, đạo trời rộng ngỏ!", "Ngô Linh Ngọc dịch", "NGUYỄN ĐỀ",
                  "Tên húy là Nễ, sau mới đổi là Đề,", "rồi Hiệp tần quân cơ đạo quân Sơn Tây."])
    assert [x.text for x in trailing_title_lines(lines)][0] == "NGUYỄN ĐỀ"
    assert len(trailing_title_lines(lines)) == 3


def test_han_salutation_line_is_own_sentence():
    from src.segmentation.sentences import SentenceConfig, is_salutation_line, make_sentences
    assert is_salutation_line("李淼和南") and not is_salutation_line("李淼和南！")
    lines = _raw(["李淼和南", "雅論明受悟之津，爰自疑得。", "覽復往況。"])
    sents, _ = make_sentences("CPO_18", "han", lines, SentenceConfig(layer="han", split="punct"))
    assert [s.text for s in sents] == ["李淼和南", "雅論明受悟之津，爰自疑得。", "覽復往況。"]


def test_title_next_requires_real_reading():
    from src.segmentation.layers import am_body_is_reading
    det = SimpleNamespace(path="resources/han_viet.tsv", min_match=0.35)
    han = _ocr(["縱目觀太虛", "蘭橈聽所如", "瀟湘水漸闊", "祁衡流轉徐"], ws="han")
    junk = {"han": han, "am": _ocr(["Chồng", "Thần quân quý thịnh", "Đi ý Táo Nguyên Quyến"])}
    notes = {"han": han, "am": _ocr(['1. Nguyên bản chép "trú nhật gian", không có nghĩa.'])}
    real = {"han": han, "am": _ocr(["Túng mục quan thái hư,", "Lan nao thính sở như.", "Tiêu, Tương thủy tiệm khoát,"])}
    assert not am_body_is_reading("am", junk, det) and not am_body_is_reading("am", notes, det)
    assert am_body_is_reading("am", real, det) and am_body_is_reading("am", junk, None)
