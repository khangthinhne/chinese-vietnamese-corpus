"""Kiểm tra file nộp 4 cột và tạo bảng tự kiểm tra.

    python scripts/export_check.py --data-root data --json out.json [--self-check reports/self_check] [--check-files]
    python scripts/export_check.py --make-tsv data/CPO_17/07_export/CPO_17_parallel.xlsx   # TSV từ sheet DONG_HANG

CPO_18-20: hàng dựng lại từ 06_alignment như `export --pair han-viet` (kiểm câu Việt lặp theo ID câu). CPO_17 (xlsx do
người dùng cung cấp, không có dóng trong repo): hàng đọc từ file. --check-files: kiểm file đã xuất
data/<W>/07_export/<W>_parallel.{tsv,xlsx}: sheet DONG_HANG đủ 4 cột, không ô gộp, không tab/xuống dòng trong ô, không
hàng ô Hán trống, TSV = XLSX từng ô; số ô Việt trùng chữ ở >= 2 hàng cùng cột (thông tin, có thể là điệp khúc thật).

Thống kê theo khoảng trang của thành viên (MEMBERS): số hàng; số ô có nội dung ở Dịch âm / Dịch nghĩa / Dịch thơ; số hàng
gộp nhiều câu Hán; số ô trống theo nguyên nhân (`no_layer` = sách không có loại dịch đó cho bài; `bead_1_0` = lớp có
nhưng câu Hán không có câu dịch; `skipped`, `no_alignment`).

Bảng tự kiểm tra: 100 hàng mỗi work, rút phân tầng theo thứ tự trang (100 tầng đều nhau, mỗi tầng 1 hàng, seed cố định),
một sheet `TU_KIEM_TRA` theo thứ tự trang (nhóm tự chia người kiểm). Cột theo mẫu dóng 50 trang: ID, Trang, Hán,
Dịch âm, TT âm, Dịch nghĩa, TT nghĩa, Dịch thơ, TT thơ, Ghi chú. TT điền sẵn KHONG_CO khi bài/tác phẩm không có loại dịch
đó (`no_layer`, `no_alignment`); các TT khác để trống cho người kiểm (OK / OMISSION / ADDITION / MISSING / KHONG_CO).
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

WORKS = ("CPO_18", "CPO_19", "CPO_20", "CPO_26")   # có 06_alignment trong repo (CPO_26: TXT đã dóng theo đoạn)
FILE_WORKS = ("CPO_17",)                       # chỉ có file xuất, không có dóng trong repo
HEADER4 = ["Hán", "Dịch âm", "Dịch nghĩa", "Dịch thơ"]
# (thành viên, work, trang đầu, trang cuối) theo phân công OCR/duyệt của nhóm
MEMBERS = (("tv1", "CPO_18", 205, 544), ("tv2", "CPO_19", 5, 623), ("tv3", "CPO_19", 624, 833),
           ("tv3", "CPO_17", 0, 10_000), ("tv4", "CPO_20", 1, 10_000))
COLS = {"am": "Dịch âm", "nghia": "Dịch nghĩa", "tho": "Dịch thơ"}
SAMPLE = 100
SELF_CHECK_SHEET = "TU_KIEM_TRA"
KHONG_CO_REASONS = ("no_layer", "no_alignment")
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
    if rows and not any(r.pages for r in rows):  # CPO_17: nguồn web, không có trang
        return [f"{work}.R{k:04d}" for k in range(1, len(rows) + 1)]
    for r in rows:
        p = r.pages[0] if r.pages else 0
        seq[p] += 1
        out.append(f"{work}.{p:04d}.{seq[p]:03d}")
    return out


def write_tsv_from_xlsx(xlsx: Path) -> Path:
    """<name>.tsv từ sheet DONG_HANG, cùng định dạng với export (utf-8-sig, tab, LF, dòng tiêu đề)."""
    from openpyxl import load_workbook
    from src.alignment.export import write_raw_tsv
    rows = [["" if v is None else str(v) for v in row]
            for row in load_workbook(xlsx)["DONG_HANG"].iter_rows(values_only=True)]
    tsv = xlsx.with_suffix(".tsv")
    write_raw_tsv(tsv, rows[0], rows[1:])          # không quoting
    return tsv


def check_files(xlsx: Path, tsv: Path) -> dict:
    from openpyxl import load_workbook
    from src.alignment.export import read_raw_tsv
    out: dict = {"xlsx": xlsx.as_posix(), "tsv": tsv.as_posix(), "errors": []}
    if not xlsx.exists() or not tsv.exists():
        out["errors"].append("thiếu file")
        return out
    wb = load_workbook(xlsx)
    if "DONG_HANG" not in wb.sheetnames:
        out["errors"].append("thiếu sheet DONG_HANG")
        return out
    ws = wb["DONG_HANG"]
    cells = [["" if v is None else str(v) for v in row] for row in ws.iter_rows(values_only=True)]
    if cells[0] != HEADER4:
        out["errors"].append(f"tiêu đề {cells[0]}")
    if ws.merged_cells.ranges:
        out["errors"].append("có ô gộp")
    body = cells[1:]
    if any(len(r) != 4 for r in body):
        out["errors"].append("hàng không đủ 4 cột")
    bad = sum(1 for r in body for v in r if "\t" in v or "\n" in v or "\r" in v)
    empty_han = sum(1 for r in body if not r[0].strip())
    tsv_rows = read_raw_tsv(tsv)                   # đọc THÔ: tách theo tab, không diễn giải ngoặc kép
    same = tsv_rows == cells
    diff_cells = (sum(1 for a, b in zip(tsv_rows, cells) for x, y in zip(a, b) if x != y)
                  + sum(abs(len(a) - len(b)) for a, b in zip(tsv_rows, cells))
                  + 4 * abs(len(tsv_rows) - len(cells)))
    dup = {}
    for k, name in enumerate(HEADER4[1:], 1):
        c = Counter(r[k] for r in body if r[k].strip())
        dup[name] = sum(1 for v in c.values() if v > 1)
    out.update({"rows": len(body), "cells_with_tab_or_newline": bad, "empty_han_rows": empty_han,
                "tsv_equals_xlsx": same, "tsv_xlsx_diff_cells": diff_cells, "filled": {name: sum(1 for r in body if r[k].strip())
                                                    for k, name in enumerate(HEADER4[1:], 1)},
                "viet_text_repeated_in_rows": dup})
    if bad:
        out["errors"].append("ô có tab/xuống dòng")
    if empty_han:
        out["errors"].append("hàng ô Hán trống")
    if not same:
        out["errors"].append("TSV khác XLSX")
    return out


def rows_from_file(xlsx: Path):
    """ExportRow dựng từ sheet DONG_HANG (CPO_17). Ô trống: `not_in_file` (không biết sách có loại dịch đó không)."""
    from openpyxl import load_workbook
    from src.alignment.rows import ExportRow
    ws = load_workbook(xlsx)["DONG_HANG"]
    out = []
    for k, row in enumerate(list(ws.iter_rows(values_only=True))[1:], 1):
        vals = ["" if v is None else str(v) for v in row][:4]
        cells = {layer: (vals[1 + i] or None) for i, layer in enumerate(VIET_LAYERS)}
        out.append(ExportRow(han_ids=[f"r{k}"], document_id="", pages=[], han=vals[0], cells=cells,
                             empty_reason={layer: "not_in_file" for layer in VIET_LAYERS if not cells[layer]}))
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
    guide.append([f"Kiểm các hàng ở sheet {SELF_CHECK_SHEET}: đối chiếu nguồn (PDF / văn bản gốc), điền TT cho từng cột "
                  "dịch, ghi lỗi vào Ghi chú. Không sửa cột Hán/Dịch (đây là kết quả pipeline cần kiểm)."])
    guide.append(["Mỗi hàng là đoạn Hán NHỎ NHẤT mà cả 3 bản dịch (âm, nghĩa, thơ) đều nằm trọn trong hàng."])
    guide.append([])
    guide.append(["Trạng thái (TT)", "Ý nghĩa"])
    for code, text in TT_LEGEND:
        guide.append([code, text])
    guide.column_dimensions["A"].width = 18
    guide.column_dimensions["B"].width = 110
    yellow = PatternFill("solid", fgColor="FFF2CC")
    ws = wb.create_sheet(SELF_CHECK_SHEET)
    ws.append(HEADER)
    for c in ws[1]:
        c.font = Font(bold=True)
    for idx in picks:
        r = rows[idx]
        tt = {layer: ("KHONG_CO" if r.empty_reason.get(layer) in KHONG_CO_REASONS else None) for layer in VIET_LAYERS}
        notes = [f"bài {r.document_id}"] if r.document_id else []
        if len(r.han_ids) > 1:
            notes.append(f"gộp {len(r.han_ids)} câu Hán")
        for layer in VIET_LAYERS:
            reason = r.empty_reason.get(layer)
            if reason and reason not in KHONG_CO_REASONS:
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
    p.add_argument("--check-files", action="store_true", help="kiểm file đã xuất data/<W>/07_export/<W>_parallel.*")
    p.add_argument("--make-tsv", help="sinh <name>.tsv từ sheet DONG_HANG của xlsx này rồi thoát")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if args.make_tsv:
        print(write_tsv_from_xlsx(Path(args.make_tsv)))
        return 0
    report = {"members": {}, "works": {}}
    for w in FILE_WORKS:
        xlsx = Path(args.data_root) / w / "07_export" / f"{w}_parallel.xlsx"
        if not xlsx.exists():
            continue
        rows = rows_from_file(xlsx)
        report["works"][w] = {"rows": len(rows), "source": "file", "empty_han": sum(1 for r in rows if not r.han)}
        if args.check_files:
            report["works"][w]["files"] = check_files(xlsx, xlsx.with_suffix(".tsv"))
        for m, s in stats(w, rows).items():
            report["members"][f"{m}:{w}"] = s
        if args.self_check:
            picks = sample_rows(rows, SAMPLE, SEED)
            out = Path(args.self_check) / f"{w}_self_check.xlsx"
            write_self_check(out, w, rows, picks, row_ids(w, rows))
            report["works"][w]["self_check"] = {"file": out.as_posix(), "rows": len(picks)}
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
        if args.check_files:
            exp = Path(args.data_root) / w / "07_export" / f"{w}_parallel"
            report["works"][w]["files"] = check_files(exp.with_suffix(".xlsx"), exp.with_suffix(".tsv"))
        for m, s in stats(w, rows).items():
            report["members"][f"{m}:{w}"] = s
        if args.self_check:
            picks = sample_rows(rows, SAMPLE, SEED)
            out = Path(args.self_check) / f"{w}_self_check.xlsx"
            write_self_check(out, w, rows, picks, ids)
            report["works"][w]["self_check"] = {"file": out.as_posix(), "rows": len(picks),
                                                "pages": [rows[picks[0]].pages[0], rows[picks[-1]].pages[0]]}
    totals: dict[str, dict] = {}
    for key, s in report["members"].items():
        t = totals.setdefault(key.split(":")[0], {"rows": 0, "filled": Counter()})
        t["rows"] += s["rows"]
        t["filled"].update(s["filled"])
    report["member_totals"] = {m: {"rows": t["rows"], "filled": dict(t["filled"])} for m, t in sorted(totals.items())}
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json:
        Path(args.json).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
