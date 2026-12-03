"""Chia TOÀN BỘ hàng file nộp CPO_18–20 cho 3 thành viên review, mỗi người ~1/3 số hàng, không cắt ngang một bài, người
review khác người làm work đó -> reports/review_full/<STT>_<Tên>.xlsx.

    python scripts/review_split.py [--data-root data] [--out reports/review_full]

Thứ tự ghép trước khi chia: CPO_18 -> CPO_20 -> CPO_19, để người làm CPO_19 nhận phần chỉ gồm CPO_18 + đầu CPO_20 (CPO_19
dài hơn 1/3 tổng nên không ai nhận trọn được). Điểm cắt đặt ở ranh giới bài gần mốc 1/3, 2/3 nhất.
Chấm THEO HÀNG như reports/self_check_v2 (một ô sai là cả hàng sai). Cột "Máy nghi lỗi" lấy từ scripts/scan_row_errors.py
để ưu tiên xem (không phải kết luận).
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from export_check import row_ids  # noqa: E402
from self_check_v2 import ERROR_KINDS, is_first  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ORDER = ("CPO_18", "CPO_20", "CPO_19")
# Người làm work (theo bộ dóng tay eval/gold/README.md) và phần review: người review không nhận work mình làm.
AUTHOR = {"CPO_18": "Nguyễn Minh Quân", "CPO_19": "Phạm Tiến Đạt", "CPO_20": "Nguyễn Thị Yến Nhi"}
REVIEWERS = ("Phạm Tiến Đạt", "Nguyễn Minh Quân", "Nguyễn Thị Yến Nhi")     # phần 1, 2, 3 theo ORDER
SHEET = "REVIEW_THEO_HANG"
HEADER = ["STT", "Work", "ID", "Dòng TSV", "Trang", "Bài", "Đầu bài", "Máy nghi lỗi", "Hán", "Dịch âm", "Dịch nghĩa",
          "Dịch thơ", "Kết quả hàng (OK/SAI)", "Ô sai (âm/nghĩa/thơ)", "Loại lỗi", "Ghi chú"]


def machine_flags(data_root: Path, works) -> dict[tuple[str, int], str]:
    from scan_row_errors import scan_work
    from src.alignment.aligners import load_reading_dict
    rd = load_reading_dict(str(REPO / "resources" / "han_viet.tsv"))
    out: dict[tuple[str, int], list[str]] = defaultdict(list)
    for w in works:
        for h in scan_work(data_root, w, rd)["hits"]:
            out[(w, h["tsv_line"])].append(h["kind"])
    return {k: ", ".join(sorted(set(v))) for k, v in out.items()}


def cut_points(units: list[tuple[str, int, int]], parts: int) -> list[int]:
    """units = [(work, đầu bài, số hàng)] theo thứ tự; trả chỉ số unit bắt đầu mỗi phần (ranh giới bài gần mốc nhất)."""
    total = sum(n for *_, n in units)
    cum, acc = [], 0
    for *_, n in units:
        cum.append(acc)
        acc += n
    starts = [0]
    for k in range(1, parts):
        target = total * k / parts
        starts.append(min(range(1, len(units)), key=lambda i: abs(cum[i] - target)))
    return starts


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", default="data")
    p.add_argument("--out", default=str(REPO / "reports" / "review_full"))
    args = p.parse_args(argv)
    import logging
    logging.basicConfig(level=logging.ERROR)
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    from scan_row_errors import export_rows

    root = Path(args.data_root)
    rows = {w: export_rows(root, w) for w in ORDER}
    ids = {w: row_ids(w, rows[w]) for w in ORDER}
    flags = machine_flags(root, ORDER)
    # đơn vị = một bài (các hàng liền nhau cùng document_id)
    units: list[tuple[str, int, int]] = []
    for w in ORDER:
        k = 0
        while k < len(rows[w]):
            j = k + 1
            while j < len(rows[w]) and rows[w][j].document_id == rows[w][k].document_id:
                j += 1
            units.append((w, k, j - k))
            k = j
    starts = cut_points(units, len(REVIEWERS)) + [len(units)]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for part, reviewer in enumerate(REVIEWERS):
        chunk = units[starts[part]:starts[part + 1]]
        items = [(w, k) for w, a, n in chunk for k in range(a, a + n)]
        works = sorted({w for w, _ in items}, key=ORDER.index)
        assert all(AUTHOR[w] != reviewer for w in works), (reviewer, works)
        ranges = []
        for w in works:
            ks = [k for ww, k in items if ww == w]
            ranges.append(f"{w} dòng TSV {ks[0] + 2}–{ks[-1] + 2} ({len(ks)} hàng)")
        wb = Workbook()
        g = wb.active
        g.title = "HUONG_DAN"
        for line in [
            [f"REVIEW TOÀN BỘ – phần {part + 1}/{len(REVIEWERS)}: {reviewer}, {len(items)} hàng"],
            ["Phạm vi", "; ".join(ranges)],
            ["Người review", f"{reviewer} (không review work mình làm: CPO_18 – {AUTHOR['CPO_18']}, CPO_19 – "
                             f"{AUTHOR['CPO_19']}, CPO_20 – {AUTHOR['CPO_20']})"],
            ["Cách chấm", "Đối chiếu PDF (cột Trang). Hàng SAI nếu có ÍT NHẤT MỘT ô sai; ô mà sách không có loại dịch đó "
                          "(để trống đúng) không tính sai. Ghi ô sai, loại lỗi; Ghi chú: nên sửa thế nào (thiếu/thừa câu nào)."],
            ["Máy nghi lỗi", "Gợi ý từ scripts/scan_row_errors.py (hàng đầu bài lệch, nhan đề trong hàng, phiên âm trong "
                             "ô nghĩa...) – xem kỹ các hàng này, nhưng vẫn phải chấm mọi hàng."],
            ["Không sửa", "Không sửa cột Hán/Dịch trong file này; lỗi ghi lại để nhóm sửa bằng pipeline "
                          "(corrections.tsv, neo dóng, luật) rồi xuất lại."],
            [],
            ["Loại lỗi", "Ý nghĩa"],
            *[[k, v] for k, v in ERROR_KINDS],
        ]:
            g.append(line)
        g.column_dimensions["A"].width = 16
        g.column_dimensions["B"].width = 120
        ws = wb.create_sheet(SHEET)
        ws.append(HEADER)
        for c in ws[1]:
            c.font = Font(bold=True)
        for i, (w, k) in enumerate(items, 1):
            r = rows[w][k]
            ws.append([i, w, ids[w][k], k + 2, ",".join(map(str, r.pages)), r.document_id,
                       "x" if is_first(rows[w], k) else "", flags.get((w, k + 2), ""), r.han,
                       r.cells.get("am"), r.cells.get("nghia"), r.cells.get("tho"), None, None, None, None])
        n = len(items) + 1
        dv = DataValidation(type="list", formula1='"OK,SAI"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"M2:M{n}")
        yellow = PatternFill("solid", fgColor="FFF2CC")
        red = PatternFill("solid", fgColor="F8CBAD")
        for col, width in zip("ABCDEFGHIJKLMNOP", (6, 8, 17, 8, 8, 13, 6, 16, 38, 40, 42, 34, 12, 14, 14, 30)):
            ws.column_dimensions[col].width = width
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            for c in row[12:16]:
                c.fill = yellow
            if row[7].value:
                row[7].fill = red
        ws.freeze_panes = "I2"
        ws.auto_filter.ref = f"A1:P{n}"
        st = wb.create_sheet("THONG_KE")
        st.append(["Work", "Hàng", "Đã chấm", "SAI", "Tỉ lệ lỗi theo hàng"])
        for j, w in enumerate(works, 2):
            st.append([w, f'=COUNTIF({SHEET}!B2:B{n},"{w}")',
                       f'=COUNTIFS({SHEET}!B2:B{n},"{w}",{SHEET}!M2:M{n},"OK")+COUNTIFS({SHEET}!B2:B{n},"{w}",{SHEET}!M2:M{n},"SAI")',
                       f'=COUNTIFS({SHEET}!B2:B{n},"{w}",{SHEET}!M2:M{n},"SAI")', f'=IF(C{j}=0,"",D{j}/C{j})'])
        from package_submission import ascii_name
        path = out / ascii_name(f"{part + 1}_{reviewer.split()[-1]}.xlsx")
        wb.save(path)
        summary.append((path.name, reviewer, len(items), ranges, sum(1 for w, k in items if flags.get((w, k + 2)))))
    for name, reviewer, n_rows, ranges, n_flag in summary:
        print(f"{name}\t{reviewer}\t{n_rows} hàng\tmáy nghi {n_flag}\t" + "; ".join(ranges))
    return 0


if __name__ == "__main__":
    sys.exit(main())
