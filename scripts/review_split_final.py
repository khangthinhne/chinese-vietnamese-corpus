"""Chia TOÀN BỘ hàng file nộp CUỐI CPO_18–20 (data/<W>/07_export/<W>_parallel.tsv, giống hệt gói submission/) cho 3
thành viên kiểm tay, mỗi người ~1/3 số hàng, không cắt ngang một bài, người kiểm khác người làm work đó
-> <out>/<STT>_<Tên>.xlsx.

    python scripts/review_split_final.py [--data-root data] [--out reports/review_final]

Cách chia giống scripts/review_split.py (thứ tự CPO_18 -> CPO_20 -> CPO_19, cắt ở ranh giới bài gần mốc 1/3, 2/3).
File cuối chỉ có 4 cột, nên "Trang" và ranh giới bài lấy bằng cách khớp cột Hán với hàng pipeline (difflib); hàng
không khớp (nhóm tách/sửa tay) kế thừa trang/bài của hàng khớp ngay trước, ghi "~" ở cột Trang.
Cột "Đã có trong notes" lấy từ docs/notes.tsv ("hàng N") để người kiểm biết lỗi đã ghi nhận.
"""

from __future__ import annotations

import argparse
import difflib
import logging
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from review_split import AUTHOR, ORDER, REVIEWERS, cut_points  # noqa: E402
from self_check_v2 import ERROR_KINDS  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SHEET = "KIEM_TRA"
HEADER = ["STT", "Work", "Hàng (file nộp)", "Trang", "Đầu bài", "Đã có trong notes", "Hán", "Dịch âm", "Dịch nghĩa",
          "Dịch thơ", "Kết quả hàng (OK/SAI)", "Ô sai (âm/nghĩa/thơ)", "Loại lỗi", "Đề xuất sửa / Ghi chú"]


def final_rows(root: Path, w: str) -> list[list[str]]:
    from src.alignment.export import read_raw_tsv
    return [(r + [""] * 4)[:4] for r in read_raw_tsv(root / w / "07_export" / f"{w}_parallel.tsv")[1:]]


def page_doc(root: Path, w: str, rows: list[list[str]]) -> list[tuple[str, str]]:
    """(trang, bài) cho từng hàng file cuối, khớp cột Hán với hàng pipeline."""
    from scan_row_errors import export_rows
    pr = export_rows(root, w)
    a = [r.han.strip() for r in pr]
    b = [r[0].strip() for r in rows]
    got: dict[int, int] = {}
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for i in range(blk.size):
            got[blk.b + i] = blk.a + i
    out, last = [], (pr[0] if pr else None)
    for k in range(len(rows)):
        if k in got:
            last = pr[got[k]]
            out.append((",".join(map(str, last.pages)), last.document_id))
        else:
            p = str(last.pages[-1]) if last and last.pages else ""
            out.append((f"~{p}" if p else "", last.document_id if last else ""))
    logging.getLogger(__name__).info("%s: %d/%d hàng khớp pipeline", w, len(got), len(rows))
    return out


def noted_rows() -> dict[tuple[str, int], str]:
    out: dict[tuple[str, int], list[str]] = defaultdict(list)
    lines = (REPO / "docs" / "notes.tsv").read_text(encoding="utf-8").splitlines()[1:]
    for ln in lines:
        f = ln.split("\t")
        if len(f) < 5:
            continue
        w = f[0].split(" ")[0]
        for m in re.finditer(r"hàng (\d+)", f[3]):
            out[(w, int(m.group(1)))].append(f[3].split(":")[0] + " – " + f[4][:80])
    return {k: " | ".join(v) for k, v in out.items()}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", default="data")
    p.add_argument("--out", default=str(REPO / "reports" / "review_final"))
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.ERROR)
    logging.getLogger(__name__).setLevel(logging.INFO)
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    from package_submission import ascii_name

    root = Path(args.data_root)
    rows = {w: final_rows(root, w) for w in ORDER}
    meta = {w: page_doc(root, w, rows[w]) for w in ORDER}
    notes = noted_rows()
    units: list[tuple[str, int, int]] = []
    for w in ORDER:
        k = 0
        while k < len(rows[w]):
            j = k + 1
            while j < len(rows[w]) and meta[w][j][1] == meta[w][k][1]:
                j += 1
            units.append((w, k, j - k))
            k = j
    starts = cut_points(units, len(REVIEWERS)) + [len(units)]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for part, reviewer in enumerate(REVIEWERS):
        chunk = units[starts[part]:starts[part + 1]]
        items = [(w, k) for w, a, n in chunk for k in range(a, a + n)]
        works = sorted({w for w, _ in items}, key=ORDER.index)
        assert all(AUTHOR[w] != reviewer for w in works), (reviewer, works)
        ranges = []
        for w in works:
            ks = [k for ww, k in items if ww == w]
            ranges.append(f"{w} hàng {ks[0] + 2}–{ks[-1] + 2} ({len(ks)} hàng)")
        wb = Workbook()
        g = wb.active
        g.title = "HUONG_DAN"
        for line in [
            [f"KIỂM TAY BẢN NỘP CUỐI – phần {part + 1}/{len(REVIEWERS)}: {reviewer}, {len(items)} hàng"],
            ["Phạm vi", "; ".join(ranges)],
            ["Người kiểm", f"{reviewer} (không kiểm work mình làm: CPO_18 – {AUTHOR['CPO_18']}, CPO_19 – "
                           f"{AUTHOR['CPO_19']}, CPO_20 – {AUTHOR['CPO_20']})"],
            ["Nguồn", "Đúng nội dung file CV06_CPO_xx/04_dong_hang/CPO_xx_parallel.xlsx trong gói submission/. "
                      "Cột 'Hàng (file nộp)' = số hàng Excel trong file đó."],
            ["Cách chấm", "Đối chiếu PDF (cột Trang; '~' = trang ước tính theo hàng trước). Hàng SAI nếu có ÍT NHẤT MỘT ô "
                          "sai; ô mà sách không có loại dịch đó (để trống đúng) không tính sai."],
            ["Đề xuất sửa", "Ghi rõ: tách/gộp hàng, chuyển câu nào sang hàng nào, sửa chữ nào theo ảnh trang mấy. "
                            "Không thêm chữ Hán chỉ vì âm/nghĩa có (sách gốc có thể thiếu): ghi vào cột này để ghi notes."],
            ["Đã có trong notes", "Lỗi đã ghi trong notes.xlsx (không cần ghi lại, trừ khi thấy khác)."],
            ["Không sửa", "Không sửa cột Hán/Dịch trong file này; nhóm sẽ áp đề xuất vào file nộp rồi xuất lại."],
            [],
            ["Loại lỗi", "Ý nghĩa"],
            *[[k, v] for k, v in ERROR_KINDS],
        ]:
            g.append(line)
        g.column_dimensions["A"].width = 18
        g.column_dimensions["B"].width = 120
        ws = wb.create_sheet(SHEET)
        ws.append(HEADER)
        for c in ws[1]:
            c.font = Font(bold=True)
        for i, (w, k) in enumerate(items, 1):
            r = rows[w][k]
            first = k == 0 or meta[w][k][1] != meta[w][k - 1][1]
            ws.append([i, w, k + 2, meta[w][k][0], "x" if first else "", notes.get((w, k + 2), ""),
                       *(v or None for v in r), None, None, None, None])
        n = len(items) + 1
        dv = DataValidation(type="list", formula1='"OK,SAI"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"K2:K{n}")
        yellow = PatternFill("solid", fgColor="FFF2CC")
        blue = PatternFill("solid", fgColor="DDEBF7")
        for col, width in zip("ABCDEFGHIJKLMN", (6, 8, 9, 8, 6, 24, 38, 40, 42, 34, 12, 14, 14, 34)):
            ws.column_dimensions[col].width = width
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            for c in row[10:14]:
                c.fill = yellow
            if row[5].value:
                row[5].fill = blue
        ws.freeze_panes = "G2"
        ws.auto_filter.ref = f"A1:N{n}"
        st = wb.create_sheet("THONG_KE")
        st.append(["Work", "Hàng", "Đã chấm", "SAI", "Tỉ lệ lỗi theo hàng"])
        for j, w in enumerate(works, 2):
            st.append([w, f'=COUNTIF({SHEET}!B2:B{n},"{w}")',
                       f'=COUNTIFS({SHEET}!B2:B{n},"{w}",{SHEET}!K2:K{n},"OK")+COUNTIFS({SHEET}!B2:B{n},"{w}",{SHEET}!K2:K{n},"SAI")',
                       f'=COUNTIFS({SHEET}!B2:B{n},"{w}",{SHEET}!K2:K{n},"SAI")', f'=IF(C{j}=0,"",D{j}/C{j})'])
        path = out / ascii_name(f"{part + 1}_{reviewer.split()[-1]}.xlsx")
        wb.save(path)
        n_noted = sum(1 for w, k in items if (w, k + 2) in notes)
        print(f"{path.name}\t{reviewer}\t{len(items)} hàng\tđã có notes {n_noted}\t" + "; ".join(ranges))
    return 0


if __name__ == "__main__":
    sys.exit(main())
