"""Chạy thử xuất file nộp 4 cột (không ghi 07_export) và tạo bảng tự kiểm tra.

    python scripts/export_check.py --data-root <bản sao> --json out.json [--self-check reports/self_check]

Thống kê theo khoảng trang của thành viên (MEMBERS): số hàng; số ô có nội dung ở Dịch âm / Dịch nghĩa / Dịch thơ; số hàng
gộp nhiều câu Hán; số ô trống theo nguyên nhân (`no_layer` = sách không có loại dịch đó cho bài; `bead_1_0` = lớp có
nhưng câu Hán không có câu dịch; `skipped`, `no_alignment`).

Bảng tự kiểm tra: 100 hàng mỗi work, rút phân tầng theo thứ tự trang (100 tầng đều nhau, mỗi tầng 1 hàng, seed cố định),
chia lần lượt cho 4 thành viên (hàng k -> tv k%4+1, mỗi người 25 hàng trải đều cả work). Cột theo mẫu dóng 50 trang:
ID, Trang, Hán, Dịch âm, TT âm, Dịch nghĩa, TT nghĩa, Dịch thơ, TT thơ, Ghi chú. TT điền sẵn KHONG_CO khi bài không có
loại dịch đó; các TT khác để trống cho người kiểm tra (OK / OMISSION / ADDITION / MISSING / KHONG_CO).
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.alignment.export import _consolidated_rows  # noqa: E402
from src.alignment.rows import VIET_LAYERS  # noqa: E402
from src.common.corpus import DataLayout  # noqa: E402

log = logging.getLogger("export_check")

WORKS = ("CPO_18", "CPO_19", "CPO_20")
# (thành viên, work, trang đầu, trang cuối) theo phân công OCR/duyệt của nhóm
MEMBERS = (("tv1", "CPO_18", 205, 544), ("tv2", "CPO_19", 5, 623), ("tv3", "CPO_19", 624, 833),
           ("tv4", "CPO_20", 1, 10_000))
COLS = {"am": "Dịch âm", "nghia": "Dịch nghĩa", "tho": "Dịch thơ"}
SAMPLE = 100
N_REVIEWERS = 4
SEED = 20261129
HEADER = ["ID", "Trang", "Hán", "Dịch âm", "TT âm", "Dịch nghĩa", "TT nghĩa", "Dịch thơ", "TT thơ", "Ghi chú"]
TT_LEGEND = [
    ("OK", "Cặp đúng theo 7 tiêu chí của Guideline mục 6."),
    ("OMISSION", "Thiếu nội dung: vế Việt bỏ phần quan trọng của vế Hán."),
    ("ADDITION", "Thừa nội dung: vế Việt chứa nội dung thuộc câu khác, chú thích không tương ứng."),
    ("MISSING", "Sách CÓ bản dịch này nhưng ô trống / đoạn tương ứng không được đưa vào."),
    ("KHONG_CO", "Sách KHÔNG có loại dịch này cho đoạn đó (điền sẵn khi bài không có lớp dịch)."),
]


def member_of(work: str, page: int) -> str:
    for name, w, lo, hi in MEMBERS:
        if w == work and lo <= page <= hi:
            return name
    return "?"


def row_ids(work: str, rows) -> list[str]:
    seq: Counter = Counter()
    out = []
    for r in rows:
        p = r.pages[0] if r.pages else 0
        seq[p] += 1
        out.append(f"{work}.{p:04d}.{seq[p]:03d}")
    return out


def stats(work: str, rows) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in rows:
        m = member_of(work, r.pages[0] if r.pages else 0)
        s = out.setdefault(m, {"work": work, "rows": 0, "han_sentences": 0, "multi_han_rows": 0,
                               "filled": Counter(), "empty": defaultdict(Counter)})
        s["rows"] += 1
        s["han_sentences"] += len(r.han_ids)
        s["multi_han_rows"] += len(r.han_ids) > 1
        for layer in VIET_LAYERS:
            if r.cells[layer]:
                s["filled"][layer] += 1
            else:
                s["empty"][layer][r.empty_reason.get(layer, "?")] += 1
    for s in out.values():
        s["filled"] = dict(s["filled"])
        s["empty"] = {k: dict(v) for k, v in s["empty"].items()}
    return out


def sample_rows(rows, n: int, seed: int) -> list[int]:
    """Chỉ số n hàng rút phân tầng theo thứ tự trang (rows đã theo thứ tự in)."""
    rng = random.Random(seed)
    if len(rows) <= n:
        return list(range(len(rows)))
    picks = []
    for k in range(n):
        lo, hi = k * len(rows) // n, (k + 1) * len(rows) // n
        picks.append(rng.randrange(lo, hi))
    return picks


def write_self_check(path: Path, work: str, rows, picks: list[int], ids: list[str]) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    guide = wb.active
    guide.title = "HUONG_DAN"
    guide.append([f"TỰ KIỂM TRA FILE DÓNG HÀNG {work}: {len(picks)} hàng rút phân tầng theo trang (seed {SEED})"])
    guide.append(["Mỗi thành viên kiểm 25 hàng ở sheet của mình (TV1..TV4): đối chiếu PDF, điền TT cho từng cột dịch, "
                  "ghi lỗi vào Ghi chú. Không sửa cột Hán/Dịch (đây là kết quả pipeline cần kiểm)."])
    guide.append(["Mỗi hàng là đoạn Hán NHỎ NHẤT mà cả 3 bản dịch (âm, nghĩa, thơ) đều nằm trọn trong hàng."])
    guide.append([])
    guide.append(["Trạng thái (TT)", "Ý nghĩa"])
    for code, text in TT_LEGEND:
        guide.append([code, text])
    guide.column_dimensions["A"].width = 18
    guide.column_dimensions["B"].width = 110
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for t in range(N_REVIEWERS):
        ws = wb.create_sheet(f"TV{t + 1}")
        ws.append(HEADER)
        for c in ws[1]:
            c.font = Font(bold=True)
        for k, idx in enumerate(picks):
            if k % N_REVIEWERS != t:
                continue
            r = rows[idx]
            tt = {layer: ("KHONG_CO" if r.empty_reason.get(layer) == "no_layer" else None) for layer in VIET_LAYERS}
            notes = [f"bài {r.document_id}"]
            if len(r.han_ids) > 1:
                notes.append(f"gộp {len(r.han_ids)} câu Hán")
            for layer in VIET_LAYERS:
                reason = r.empty_reason.get(layer)
                if reason and reason != "no_layer":
                    notes.append(f"{COLS[layer]} trống ({reason})")
            ws.append([ids[idx], ",".join(map(str, r.pages)), r.han, r.cells["am"], tt["am"], r.cells["nghia"],
                       tt["nghia"], r.cells["tho"], tt["tho"], "; ".join(notes)])
        for col, width in zip("ABCDEFGHIJ", (17, 8, 40, 45, 10, 45, 10, 45, 10, 40)):
            ws.column_dimensions[col].width = width
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            for c in (row[4], row[6], row[8], row[9]):
                c.fill = yellow
        ws.freeze_panes = "A2"
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", default="data")
    p.add_argument("--json")
    p.add_argument("--self-check", help="thư mục ghi <W>_self_check.xlsx")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    report = {"members": {}, "works": {}}
    for w in WORKS:
        layout = DataLayout(Path(args.data_root), w)
        _, _, info = _consolidated_rows(layout, SimpleNamespace(exclude_flag=None, min_score=0.0))
        rows = info["_rows"]
        seen = Counter((layer, t) for r in rows for layer in VIET_LAYERS for t in r.tgt_ids.get(layer, []))
        ids = row_ids(w, rows)
        # tự kiểm tra quy tắc: không lặp câu Việt giữa các hàng, không ô Hán trống
        report["works"][w] = {"rows": len(rows), "empty_han": sum(1 for r in rows if not r.han),
                              "multi_han_rows": sum(len(r.han_ids) > 1 for r in rows),
                              "han_sentences": sum(len(r.han_ids) for r in rows),
                              "orphans": len(info["_orphans"]),
                              "viet_sentences_in_two_rows": sum(1 for v in seen.values() if v > 1)}
        for m, s in stats(w, rows).items():
            report["members"][m] = s
        if args.self_check:
            picks = sample_rows(rows, SAMPLE, SEED)
            out = Path(args.self_check) / f"{w}_self_check.xlsx"
            write_self_check(out, w, rows, picks, ids)
            report["works"][w]["self_check"] = {"file": out.as_posix(), "rows": len(picks),
                                                "pages": [rows[picks[0]].pages[0], rows[picks[-1]].pages[0]]}
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json:
        Path(args.json).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
