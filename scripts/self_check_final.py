"""Bảng tự kiểm tra trên file nộp cuối (07_export/<W>_parallel.tsv): 100 hàng mỗi tác phẩm.

    python scripts/self_check_final.py --sample        # in mẫu ra reports/self_check_final/<W>_sample.tsv để kiểm
    python scripts/self_check_final.py                 # ghi reports/self_check_final/<W>_TU_KIEM_TRA.xlsx (+ summary.json)

Rút mẫu: chia file thành 100 đoạn liên tiếp bằng nhau, mỗi đoạn lấy ngẫu nhiên 1 hàng (seed cố định) -> rải đều cả tác phẩm.
Nhãn (TT) đọc từ reports/self_check_final/labels.tsv (work, hàng, cột, nhãn, ghi chú) do người kiểm điền sau khi đối
chiếu từng cặp; ô dịch trống mà không có nhãn -> KHONG_CO (sách không có loại dịch đó, đã ghi trong notes); ô có nội dung
mà không có nhãn -> OK. Tỉ lệ lỗi mỗi cột = (OMISSION + ADDITION + MISSING) / số ô kiểm hợp lệ (không tính KHONG_CO).
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.alignment.export import read_raw_tsv  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "reports" / "self_check_final"
WORKS = ("CPO_17", "CPO_18", "CPO_19", "CPO_20", "CPO_26")
SAMPLE, SEED = 100, 20261206
COLS = (("am", "Dịch âm"), ("nghia", "Dịch nghĩa"), ("tho", "Dịch thơ"))
ERR = ("OMISSION", "ADDITION", "MISSING")
HEADER = ["ID", "Hàng (file nộp)", "Hán", "Dịch âm", "TT âm", "Dịch nghĩa", "TT nghĩa", "Dịch thơ", "TT thơ", "Ghi chú"]
LEGEND = [
    ("OK", "Cặp đúng theo 7 tiêu chí của Guideline mục 6."),
    ("OMISSION", "Thiếu nội dung: vế Việt bỏ phần quan trọng của vế Hán (hoặc ngược lại)."),
    ("ADDITION", "Thừa nội dung: một vế chứa nội dung thuộc câu khác, nhan đề, chú thích không tương ứng."),
    ("MISSING", "Sách CÓ bản dịch này nhưng ô trống / đoạn tương ứng không được đưa vào."),
    ("KHONG_CO", "Sách KHÔNG có loại dịch này cho đoạn đó (không tính vào tỉ lệ lỗi)."),
]


def sample(n_rows: int, w: str) -> list[int]:
    """Số hàng Excel (2..n_rows+1) của mẫu, rải đều theo 100 đoạn."""
    rng = random.Random(f"{SEED}:{w}")
    return [2 + rng.randrange(k * n_rows // SAMPLE, (k + 1) * n_rows // SAMPLE) for k in range(SAMPLE)]


def load(w: str) -> list[list[str]]:
    return [(r + [""] * 4)[:4] for r in read_raw_tsv(REPO / "data" / w / "07_export" / f"{w}_parallel.tsv")[1:]]


def labels() -> dict:
    out: dict = {}
    p = OUT / "labels.tsv"
    if p.exists():
        with open(p, encoding="utf-8") as fh:
            for r in csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"):
                out[(r["work"], int(r["row"]), r["col"])] = (r["tt"].strip(), (r.get("note") or "").strip())
    return out


def write(w: str, rows: list[list[str]], picks: list[int], lab: dict) -> dict:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    g = wb.active
    g.title = "HUONG_DAN"
    g.append([f"TỰ KIỂM TRA FILE DÓNG HÀNG {w}_parallel: {len(picks)} hàng rút ngẫu nhiên rải đều (100 đoạn bằng nhau, "
              f"mỗi đoạn 1 hàng, seed {SEED})"])
    g.append(["Cột «Hàng (file nộp)» là số hàng Excel trong 04_dong_hang/" + f"{w}_parallel.xlsx. Từng cặp đã được đối chiếu "
              "Hán với từng cột dịch; lỗi ghi ở Ghi chú. Tỉ lệ lỗi = (OMISSION+ADDITION+MISSING) / số ô kiểm hợp lệ."])
    g.append([])
    g.append(["Trạng thái (TT)", "Ý nghĩa"])
    for code, text in LEGEND:
        g.append([code, text])
    g.column_dimensions["A"].width = 18
    g.column_dimensions["B"].width = 110
    ws = wb.create_sheet("TU_KIEM_TRA")
    ws.append(HEADER)
    for c in ws[1]:
        c.font = Font(bold=True)
    cnt = {k: Counter() for k, _ in COLS}
    for n in picks:
        han, *viet = rows[n - 2]
        tts, notes = [], []
        for (k, name), cell in zip(COLS, viet):
            tt, note = lab.get((w, n, k), (None, ""))
            tt = tt or ("OK" if cell.strip() else "KHONG_CO")
            cnt[k][tt] += 1
            tts.append(tt)
            if note:
                notes.append(f"{name}: {note}")
        ws.append([f"{w}.R{n:04d}", n, han, viet[0], tts[0], viet[1], tts[1], viet[2], tts[2], "; ".join(notes)])
    for col, width in zip("ABCDEFGHIJ", (14, 9, 40, 45, 11, 45, 11, 45, 11, 50)):
        ws.column_dimensions[col].width = width
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in (row[4], row[6], row[8], row[9]):
            c.fill = yellow
    ws.freeze_panes = "A2"
    summ = {}
    s = wb.create_sheet("TONG_HOP")
    s.append(["Cột", "Số ô kiểm hợp lệ", "OK", "OMISSION", "ADDITION", "MISSING", "KHONG_CO", "Tỉ lệ lỗi"])
    for c in s[1]:
        c.font = Font(bold=True)
    for k, name in COLS:
        c = cnt[k]
        valid = sum(v for t, v in c.items() if t != "KHONG_CO")
        err = sum(c[t] for t in ERR)
        rate = round(err / valid * 100, 1) if valid else None
        summ[k] = {"valid": valid, **{t: c[t] for t in ("OK",) + ERR + ("KHONG_CO",)}, "error_rate_pct": rate}
        s.append([name, valid, c["OK"], c["OMISSION"], c["ADDITION"], c["MISSING"], c["KHONG_CO"],
                  f"{rate}%" if rate is not None else "–"])
    for col, width in zip("ABCDEFGH", (14, 16, 8, 11, 11, 10, 11, 10)):
        s.column_dimensions[col].width = width
    OUT.mkdir(parents=True, exist_ok=True)
    wb.save(OUT / f"{w}_TU_KIEM_TRA.xlsx")
    return summ


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sample", action="store_true")
    args = p.parse_args(argv)
    lab, report = labels(), {}
    for w in WORKS:
        rows = load(w)
        picks = sample(len(rows), w)
        if args.sample:
            OUT.mkdir(parents=True, exist_ok=True)
            with open(OUT / f"{w}_sample.tsv", "w", encoding="utf-8", newline="\n") as fh:
                for n in picks:
                    fh.write("\t".join([str(n)] + rows[n - 2]) + "\n")
            continue
        report[w] = {"rows": len(rows), "sample": len(picks), "columns": write(w, rows, picks, lab)}
        print(w, json.dumps(report[w]["columns"], ensure_ascii=False))
    if not args.sample:
        (OUT / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
