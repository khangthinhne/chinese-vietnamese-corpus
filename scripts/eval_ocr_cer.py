"""CER / WER của văn bản sau OCR + làm sạch (05_cleaning) so với bản hiệu đính tay trong bộ dóng tay (eval/gold).

    python scripts/eval_ocr_cer.py [--data-root data] [--json reports/ocr_cer_<ngày>.json]

Tham chiếu: các cột Hán / Dịch âm / Dịch nghĩa / Dịch thơ của sheet DONG_HANG_LAM_VIEC (50 trang mỗi tác phẩm CPO_18–20).
Thành viên tạo bản này từ text sạch rồi ĐỐI CHIẾU PDF để sửa lỗi OCR (HUONG_DAN bước 3), bỏ tiêu đề, số trang, chú
thích, khảo dị (bước 5). Hàng "TT thơ" = KHONG_CO coi như không có thơ.

Giả thuyết: câu pipeline của cùng lớp (05_cleaning), theo từng bài. Hàng chuẩn được gán vào bài qua phép chiếu chữ
Hán (`eval_han_nghia.project`). Bài nằm trọn trong khoảng trang chuẩn: lấy MỌI câu của lớp (chú thích/tiêu đề lọt vào
lớp tính là lỗi chèn). Bài ở rìa khoảng trang: chỉ lấy đoạn từ câu đầu đến câu cuối khớp với chuẩn.

Chuẩn hoá (cả hai phía): NFC, chữ thường, bỏ dấu câu/ký hiệu, bỏ "[MASK]" của chuẩn (chữ không đọc được).
  - Hán: chuỗi chữ Hán (CJK), CER = khoảng cách Levenshtein / số chữ chuẩn. Không có WER (chữ Hán không tách từ).
  - Việt: CER trên chuỗi chữ cái/số, các âm tiết cách nhau một dấu cách; WER trên âm tiết.
CER/WER gộp = tổng lỗi / tổng độ dài chuẩn (micro). Lỗi gồm cả lỗi OCR và lỗi tách lớp/làm sạch (mất câu, chú thích
lọt vào lớp).

Hai chế độ (đều ghi vào JSON): "export" như trên; "matched" chỉ giữ câu pipeline khớp với hàng chuẩn (bỏ tiêu đề,
chú thích, rác OCR nằm ngoài nội dung chuẩn), gần với lỗi nhận dạng OCR.

Giới hạn: bản chuẩn được sửa TỪ text sạch của pipeline, nên lỗi OCR mà người kiểm bỏ sót không bị tính; con số là
cận dưới của tỉ lệ lỗi thật.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import eval_han_nghia as E  # noqa: E402
from src.common.corpus import DataLayout  # noqa: E402
from src.common.sentences import load_sentences  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
WORKS = ("CPO_18", "CPO_19", "CPO_20")
LAYERS = {"han": "Hán", "am": "Dịch âm", "nghia": "Dịch nghĩa", "tho": "Dịch thơ"}
_CJK = re.compile(r"[㐀-䶿一-鿿豈-﫿\U00020000-\U0003134f]")


def levenshtein(a, b) -> int:
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            x = prev[j - 1] + (ca != cb)
            y = prev[j] + 1
            z = cur[j - 1] + 1
            cur[j] = x if x < y and x < z else (y if y < z else z)
        prev = cur
    return prev[-1]


def norm_han(text: str) -> str:
    return "".join(_CJK.findall(unicodedata.normalize("NFC", (text or "").replace("[MASK]", ""))))


def viet_tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", (text or "").replace("[MASK]", "")).lower()
    return re.findall(r"[^\W_]+", text)


def read_rows(path: Path) -> list[dict]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["DONG_HANG_LAM_VIEC"] if "DONG_HANG_LAM_VIEC" in wb.sheetnames else wb["DONG_HANG"]
    rows = list(ws.iter_rows(values_only=True))
    hi = next(k for k, r in enumerate(rows) if r and "Hán" in [str(c).strip() for c in r if c])
    head = [str(c).strip() if c else "" for c in rows[hi]]
    col = {n: head.index(n) for n in ("Trang", *LAYERS.values(), "TT thơ", "TT âm", "TT nghĩa") if n in head}

    def cell(r, n):
        k = col.get(n)
        v = r[k] if k is not None and k < len(r) else None
        return "" if v is None or str(v).strip() in ("", "None") else str(v).strip()

    out = []
    for r in rows[hi + 1:]:
        if not cell(r, "Hán"):
            continue
        row = {layer: cell(r, name) for layer, name in LAYERS.items()}
        for layer, tt in (("am", "TT âm"), ("nghia", "TT nghĩa"), ("tho", "TT thơ")):
            if cell(r, tt).upper() == "KHONG_CO":
                row[layer] = ""
        page = cell(r, "Trang")
        row["page"] = int(page) if page.isdigit() else None
        out.append(row)
    wb.close()
    return out


def work_scores(data_root: Path, work: str, matched_only: bool = False) -> dict:
    files = sorted(f for f in (REPO / "eval" / "gold").glob(f"{work}_*.xlsx") if not f.name.startswith("~$"))
    rows = [r for f in files for r in read_rows(f)]
    lay = DataLayout(data_root, work)
    han_all = load_sentences(lay, "han")
    pages = [r["page"] for r in rows if r["page"]]
    lo, hi = min(pages), max(pages)
    han, _ = E.gold_region([{"page": p} for p in pages], han_all, [])
    # hàng chuẩn -> bài (phiếu bầu theo chữ Hán khớp)
    links, cover, _ = E.project([r["han"] for r in rows], han, "han")
    doc_of = {s.id: s.document_id for s in han}
    votes: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for sid, ks in links.items():
        if cover[sid] >= 0.3:
            for k, n in ks.items():
                votes[k][doc_of[sid]] += n
    row_doc = {k: max(v, key=v.get) for k, v in votes.items()}
    docs = sorted(set(row_doc.values()), key=lambda d: min(i for i, s in enumerate(han) if s.document_id == d))
    full = {d for d in docs if all(lo <= p <= hi for s in han_all if s.document_id == d for p in s.pages)}
    out = {"gold_files": [f.name for f in files], "pages": [lo, hi], "rows": len(rows),
           "rows_unassigned": len(rows) - len(row_doc), "docs": len(docs), "docs_partial": len(docs) - len(full),
           "masks": sum(r[l].count("[MASK]") for r in rows for l in LAYERS), "layers": {}}
    for layer in LAYERS:
        try:
            sents = load_sentences(lay, layer)
        except FileNotFoundError:
            sents = []
        by_doc = defaultdict(list)
        for s in sents:
            by_doc[s.document_id].append(s)
        c_err = c_ref = w_err = w_ref = c_hyp = 0
        per_doc = {}
        for d in docs:
            ref_txt = [rows[k][layer] for k in sorted(k for k, dd in row_doc.items() if dd == d) if rows[k][layer]]
            hyp = by_doc.get(d, [])
            if (matched_only or d not in full) and hyp and ref_txt:
                lk, cv, _ = E.project(ref_txt, hyp, "han" if layer == "han" else "nghia")
                hit = [i for i, s in enumerate(hyp) if s.id in lk and cv[s.id] >= 0.3]
                if matched_only:                             # chỉ câu khớp chuẩn: gần với lỗi nhận dạng OCR
                    hyp = [hyp[i] for i in hit]
                else:                                        # bài ở rìa: đoạn từ câu khớp đầu tới cuối
                    hyp = hyp[hit[0]:hit[-1] + 1] if hit else []
            if not ref_txt and not hyp:
                continue
            if layer == "han":
                r, h = norm_han("".join(ref_txt)), norm_han("".join(s.text for s in hyp))
                ce, cr = levenshtein(r, h), len(r)
                we = wr = 0
            else:
                rt, ht = viet_tokens(" ".join(ref_txt)), viet_tokens(" ".join(s.text for s in hyp))
                r, h = " ".join(rt), " ".join(ht)
                ce, cr = levenshtein(r, h), len(r)
                we, wr = levenshtein(rt, ht), len(rt)
            c_err, c_ref, w_err, w_ref, c_hyp = c_err + ce, c_ref + cr, w_err + we, w_ref + wr, c_hyp + len(h)
            per_doc[d] = {"cer": round(ce / cr, 4) if cr else None, "ref_chars": cr, "hyp_chars": len(h)}
        out["layers"][layer] = {
            "cer": round(c_err / c_ref, 4) if c_ref else None, "char_errors": c_err, "ref_chars": c_ref,
            "hyp_chars": c_hyp, "wer": (round(w_err / w_ref, 4) if w_ref else None) if layer != "han" else None,
            "word_errors": w_err, "ref_words": w_ref, "docs": len(per_doc),
            "worst_docs": sorted(((d, v["cer"]) for d, v in per_doc.items() if v["cer"] is not None),
                                 key=lambda x: -x[1])[:5]}
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", default="data")
    p.add_argument("--work-id", default=",".join(WORKS))
    p.add_argument("--json")
    args = p.parse_args(argv)
    works = [w.strip() for w in args.work_id.split(",") if w.strip()]
    report = {}
    for mode, matched in (("export", False), ("matched", True)):
        report[mode] = summarize({w: work_scores(Path(args.data_root), w, matched) for w in works}, works)
    report["modes"] = {"export": "mọi câu của lớp trong bài (gồm lỗi tách lớp/làm sạch: chú thích, tiêu đề, mất câu)",
                       "matched": "chỉ câu pipeline khớp với hàng chuẩn (gần với lỗi nhận dạng OCR; câu mất vẫn tính)"}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.json:
        Path(args.json).write_text(text, encoding="utf-8")
    print(text)
    return 0


def summarize(per_work: dict, works: list[str]) -> dict:
    report = {"works": per_work}
    tot = {}
    for layer in LAYERS:
        ls = [report["works"][w]["layers"][layer] for w in works]
        ce, cr = sum(x["char_errors"] for x in ls), sum(x["ref_chars"] for x in ls)
        we, wr = sum(x["word_errors"] for x in ls), sum(x["ref_words"] for x in ls)
        tot[layer] = {"cer": round(ce / cr, 4) if cr else None, "ref_chars": cr,
                      "wer": round(we / wr, 4) if wr and layer != "han" else None, "ref_words": wr}
    viet = [report["works"][w]["layers"][l] for w in works for l in ("am", "nghia", "tho")]
    ce, cr = sum(x["char_errors"] for x in viet), sum(x["ref_chars"] for x in viet)
    we, wr = sum(x["word_errors"] for x in viet), sum(x["ref_words"] for x in viet)
    tot["viet_all"] = {"cer": round(ce / cr, 4), "ref_chars": cr, "wer": round(we / wr, 4), "ref_words": wr}
    report["all"] = tot
    return report


if __name__ == "__main__":
    sys.exit(main())
