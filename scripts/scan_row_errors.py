"""Quét file nộp 4 cột tìm các lỗi cùng loại với nhận xét của người kiểm (TA), theo work.

    python scripts/scan_row_errors.py [--data-root data] [--work-id CPO_18,CPO_19,CPO_20] [--json out.json] [--tsv out.tsv]

Hàng được dựng lại bằng chính logic của export (`src.alignment.export._consolidated_rows`), nên số dòng khớp file nộp
(dòng TSV = chỉ số hàng + 2, vì có dòng tiêu đề). Các loại lỗi:

  first_row_nghia / first_row_am   Hàng đầu bài lệch: câu nghĩa (âm) ĐẦU TIÊN của bài không nằm ở hàng chứa câu Hán đầu
                                   tiên của bài (nghĩa trễ / sớm một hàng, lời chào hay nhan đề chỉ có ở một phía).
  phonetic_in_nghia                Ô nghĩa chứa phiên âm: >= 60% chữ Hán của hàng có một cách đọc Hán-Việt xuất hiện
                                   trong ô nghĩa (theo thứ tự), và ô âm trống.
  title_in_row                     Nhan đề / tiểu đề / tên tác giả lọt vào hàng: ô Hán có tiểu đề đánh số kiểu （一）,
                                   hoặc ô Việt có cụm >= 2 từ VIẾT HOA liền nhau (kiểu "LÝ MIỄU", "VI ĐỀ BỨC TRANH").
  two_documents                    Hàng chứa câu Việt thuộc bài khác bài của câu Hán.

Đây là phép quét theo luật để ĐẾM và định vị; mỗi hàng vẫn cần người xem lại.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.alignment.aligners import han_chars, load_reading_dict, lookup_readings, vi_syllables  # noqa: E402
from src.common.corpus import DataLayout  # noqa: E402
from src.common.sentences import load_sentences  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
WORKS = ("CPO_18", "CPO_19", "CPO_20")
VIET = ("am", "nghia", "tho")
SUBTITLE_HAN = re.compile(r"[（(]\s*[一二三四五六七八九十]+\s*[）)]")
ROMAN = re.compile(r"^[IVXLC]+$")


def caps_runs(text: str) -> list[str]:
    """Cụm >= 2 từ VIẾT HOA liền nhau (mỗi từ >= 2 chữ cái, không phải số La Mã)."""
    out, run = [], []
    for tok in unicodedata.normalize("NFC", text or "").split():
        letters = "".join(c for c in tok if c.isalpha())
        if len(letters) >= 2 and letters.isupper() and not ROMAN.match(letters):
            run.append(tok)
            continue
        if len(run) >= 2:
            out.append(" ".join(run))
        run = []
    if len(run) >= 2:
        out.append(" ".join(run))
    return out


def phonetic_ratio(han: str, viet: str, rd) -> float:
    """Tỉ lệ chữ Hán có cách đọc xuất hiện trong ô Việt, so theo thứ tự (dò tham lam)."""
    chars, syl = han_chars(han), vi_syllables(viet or "")
    if len(chars) < 4 or not syl:
        return 0.0
    j = hit = 0
    for c in chars:
        reads = {r.lower() for r in (lookup_readings(rd, c) or ())}
        for k in range(j, min(len(syl), j + 4)):
            if syl[k] in reads:
                hit += 1
                j = k + 1
                break
    return hit / len(chars)


def export_rows(data_root: Path, work: str):
    from src.alignment import export as X
    layout = DataLayout(data_root, work)
    args = SimpleNamespace(exclude_flag=None, min_score=0.0)
    rows, _review, extra = X._consolidated_rows(layout, args)
    return extra["_rows"]


def scan_work(data_root: Path, work: str, rd) -> dict:
    layout = DataLayout(data_root, work)
    erows = export_rows(data_root, work)
    doc_of: dict[str, str] = {}
    first: dict[str, dict[str, str]] = defaultdict(dict)       # doc -> layer -> id câu đầu
    for layer in ("han", *VIET):
        try:
            for s in load_sentences(layout, layer):
                doc_of[s.id] = s.document_id
                first[s.document_id].setdefault(layer, s.id)
        except FileNotFoundError:
            pass
    hits: list[dict] = []

    def add(kind, k, r, detail):
        hits.append({"kind": kind, "tsv_line": k + 2, "document_id": r.document_id, "detail": detail[:160],
                     "han": r.han[:60]})

    row_of_han = {h: k for k, r in enumerate(erows) for h in r.han_ids}
    for doc, f in first.items():
        if "han" not in f or f["han"] not in row_of_han:
            continue
        k0 = row_of_han[f["han"]]
        for layer in ("nghia", "am"):
            sid = f.get(layer)
            if not sid:
                continue
            k = next((i for i, r in enumerate(erows) if sid in (r.tgt_ids.get(layer) or [])), None)
            if k is not None and k != k0:
                add(f"first_row_{layer}", k0, erows[k0], f"câu {layer} đầu bài ở dòng TSV {k + 2}")
    for k, r in enumerate(erows):
        am, ng = r.cells.get("am") or "", r.cells.get("nghia") or ""
        if ng and not am.strip() and phonetic_ratio(r.han, ng, rd) >= 0.6:
            add("phonetic_in_nghia", k, r, ng)
        sub = SUBTITLE_HAN.search(r.han)
        if sub:
            add("title_in_row", k, r, f"Hán: {sub.group(0)}")
        for layer in VIET:
            runs = caps_runs(r.cells.get(layer) or "")
            if runs:
                add("title_in_row", k, r, f"{layer}: {runs[0]}")
                break
        other = {doc_of.get(t) for layer in VIET for t in (r.tgt_ids.get(layer) or [])} - {r.document_id, None}
        if other:
            add("two_documents", k, r, f"câu Việt của {sorted(other)}")
    counts = Counter(h["kind"] for h in hits)
    rows_hit = len({h["tsv_line"] for h in hits})
    return {"rows": len(erows), "rows_flagged": rows_hit, "counts": dict(sorted(counts.items())), "hits": hits}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", default="data")
    p.add_argument("--work-id", default=",".join(WORKS))
    p.add_argument("--json")
    p.add_argument("--tsv", help="danh sách hàng bị gắn cờ (để xem lại)")
    args = p.parse_args(argv)
    import logging
    logging.basicConfig(level=logging.ERROR)
    rd = load_reading_dict(str(REPO / "resources" / "han_viet.tsv"))
    works = [w.strip() for w in args.work_id.split(",") if w.strip()]
    report = {w: scan_work(Path(args.data_root), w, rd) for w in works}
    summary = {w: {"rows": r["rows"], "rows_flagged": r["rows_flagged"], **r["counts"]} for w, r in report.items()}
    if args.json:
        Path(args.json).write_text(json.dumps({"summary": summary, "works": report}, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    if args.tsv:
        with open(args.tsv, "w", encoding="utf-8", newline="") as fh:
            fh.write("work\tkind\ttsv_line\tdocument_id\than\tdetail\n")
            for w, r in report.items():
                for h in r["hits"]:
                    fh.write("\t".join([w, h["kind"], str(h["tsv_line"]), h["document_id"],
                                        h["han"].replace("\t", " "), h["detail"].replace("\t", " ")]) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
