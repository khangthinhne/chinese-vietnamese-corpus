"""Mẫu kiểm tra mới (sau nhận xét TA 2026-12-03): chấm THEO HÀNG, mỗi work 50 hàng -> reports/self_check_v2/<W>.xlsx.

    python scripts/self_check_v2.py [--data-root data] [--n 50] [--seed 20261203] [--before <thư mục bản cũ>]

- Rút ngẫu nhiên (seed mới), có ĐỦ hàng ở chỗ chuyển bài (hàng đầu bài, khoảng 1/5 mẫu) vì lỗi TA tìm thấy đều ở đó.
- Loại các dòng người kiểm đã chỉ (CPO_18 dòng 73–75, CPO_19 1131–1132, CPO_20 121–124 của bản nộp cũ): nhận ra theo
  chữ Hán của các dòng đó trong file cũ (`--before`), vì số dòng đã đổi sau khi sửa.
- Chấm theo hàng: một ô sai (thiếu/thừa/trống/lệch) là cả hàng SAI; ô mà sách không có loại dịch đó không tính.
- Người kiểm phải là thành viên KHÁC người làm work (cột "Người làm" theo phân công trong export_check.MEMBERS).
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from export_check import member_of, row_ids, rows_from_file  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
WORKS = ("CPO_17", "CPO_18", "CPO_19", "CPO_20", "CPO_26")
TA_LINES = {"CPO_18": range(73, 76), "CPO_19": range(1131, 1133), "CPO_20": range(121, 125)}
SEED = 20261203
SHEET = "KIEM_TRA_THEO_HANG"
HEADER = ["STT", "ID", "Dòng TSV", "Trang", "Bài", "Đầu bài", "Hán", "Dịch âm", "Dịch nghĩa", "Dịch thơ",
          "Kết quả hàng (OK/SAI)", "Ô sai (âm/nghĩa/thơ)", "Loại lỗi", "Ghi chú"]
ERROR_KINDS = [
    ("OMISSION", "ô Việt thiếu nội dung quan trọng của câu Hán trong hàng"),
    ("ADDITION", "ô Việt thừa nội dung của câu khác / bài khác / nhan đề / chú thích"),
    ("MISSING", "sách CÓ bản dịch cho câu Hán này nhưng ô trống"),
    ("SHIFT", "lệch hàng: câu dịch thuộc hàng trên/dưới (thường ở hàng đầu bài)"),
    ("WRONG_LAYER", "ô chứa sai loại dịch (vd phiên âm nằm ở cột nghĩa)"),
]


def load_rows(data_root: Path, work: str):
    if work == "CPO_17":
        return rows_from_file(data_root / work / "07_export" / f"{work}_parallel.xlsx")
    from scan_row_errors import export_rows
    return export_rows(data_root, work)


def ta_han_texts(before: Path | None, work: str) -> set[str]:
    if before is None or work not in TA_LINES:
        return set()
    tsv = before / work / f"{work}_parallel.tsv"
    if not tsv.exists():
        return set()
    lines = tsv.read_text(encoding="utf-8-sig").split("\n")
    return {lines[k - 1].split("\t")[0] for k in TA_LINES[work] if k - 1 < len(lines)}


def pick(rows, n: int, seed: int, exclude: set[int]) -> list[int]:
    rng = random.Random(seed)
    firsts = [k for k, r in enumerate(rows) if r.document_id and (k == 0 or rows[k - 1].document_id != r.document_id)]
    firsts = [k for k in firsts if k not in exclude]
    n_first = min(len(firsts), max(1, n // 5)) if firsts else 0
    chosen = set(rng.sample(firsts, n_first)) if n_first else set()
    rest = [k for k in range(len(rows)) if k not in exclude and k not in chosen]
    chosen |= set(rng.sample(rest, min(n - len(chosen), len(rest))))
    return sorted(chosen)


def write(path: Path, work: str, rows, picks: list[int], seed: int, excluded: int) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    ids = row_ids(work, rows)
    authors = sorted({member_of(work, rows[k].pages[0] if rows[k].pages else 0) for k in picks})
    wb = Workbook()
    g = wb.active
    g.title = "HUONG_DAN"
    for line in [
        [f"KIỂM TRA THEO HÀNG – {work}: {len(picks)} hàng (seed {seed}); {sum(1 for k in picks if is_first(rows, k))} "
         "hàng ở chỗ chuyển bài; đã loại các dòng người kiểm (TA) chỉ trước đó" + (f" ({excluded} hàng)" if excluded else "")],
        ["Cách chấm", "Đối chiếu nguồn (PDF / văn bản gốc). Hàng SAI nếu có ÍT NHẤT MỘT ô sai; ô mà sách không có loại "
                      "dịch đó (để trống đúng) không tính sai. Ghi cột nào sai và loại lỗi."],
        ["Người làm work", ", ".join(authors) + " (theo phân công OCR/duyệt trong scripts/export_check.py)"],
        ["Người kiểm", "(điền tên) – PHẢI là thành viên khác người làm work này"],
        ["Tỉ lệ lỗi", "số hàng SAI / số hàng đã chấm (sheet THONG_KE tự tính)"],
        [],
        ["Loại lỗi", "Ý nghĩa"],
        *[[k, v] for k, v in ERROR_KINDS],
    ]:
        g.append(line)
    g.column_dimensions["A"].width = 18
    g.column_dimensions["B"].width = 110
    ws = wb.create_sheet(SHEET)
    ws.append(HEADER)
    for c in ws[1]:
        c.font = Font(bold=True)
    for i, k in enumerate(picks, 1):
        r = rows[k]
        ws.append([i, ids[k], k + 2, ",".join(map(str, r.pages)), r.document_id, "x" if is_first(rows, k) else "",
                   r.han, r.cells.get("am"), r.cells.get("nghia"), r.cells.get("tho"), None, None, None, None])
    dv = DataValidation(type="list", formula1='"OK,SAI"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"K2:K{len(picks) + 1}")
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for col, width in zip("ABCDEFGHIJKLMN", (5, 17, 8, 8, 13, 7, 40, 42, 42, 36, 12, 14, 14, 30)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in row[10:14]:
            c.fill = yellow
    ws.freeze_panes = "A2"
    st = wb.create_sheet("THONG_KE")
    n = len(picks) + 1
    st.append(["Đã chấm", f'=COUNTIF({SHEET}!K2:K{n},"OK")+COUNTIF({SHEET}!K2:K{n},"SAI")'])
    st.append(["Hàng SAI", f'=COUNTIF({SHEET}!K2:K{n},"SAI")'])
    st.append(["Tỉ lệ lỗi theo hàng", "=IF(B1=0,\"\",B2/B1)"])
    st.append(["Hàng đầu bài SAI", f'=COUNTIFS({SHEET}!F2:F{n},"x",{SHEET}!K2:K{n},"SAI")'])
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def is_first(rows, k: int) -> bool:
    return bool(rows[k].document_id) and (k == 0 or rows[k - 1].document_id != rows[k].document_id)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", default="data")
    p.add_argument("--n", type=int, default=50)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--before", help="thư mục bản nộp cũ <W>/<W>_parallel.tsv (để loại dòng TA đã chỉ)")
    p.add_argument("--out", default=str(REPO / "reports" / "self_check_v2"))
    args = p.parse_args(argv)
    import logging
    logging.basicConfig(level=logging.ERROR)
    before = Path(args.before) if args.before else None
    for w in WORKS:
        rows = load_rows(Path(args.data_root), w)
        ta = ta_han_texts(before, w)
        # hàng mới có chung một đoạn 6 chữ Hán với dòng TA đã chỉ: số dòng và cách gộp đã đổi sau khi sửa
        grams = {t[i:i + 6] for t in ta for i in range(max(1, len(t) - 5))}
        exclude = {k for k, r in enumerate(rows) if r.han and any(g in r.han for g in grams if len(g) >= 4)}
        picks = pick(rows, args.n, args.seed, exclude)
        write(Path(args.out) / f"{w}.xlsx", w, rows, picks, args.seed, len(exclude))
        print(w, "rows", len(rows), "picked", len(picks), "first-of-doc", sum(1 for k in picks if is_first(rows, k)),
              "excluded(TA)", len(exclude))
    return 0


if __name__ == "__main__":
    sys.exit(main())
