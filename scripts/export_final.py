"""Xuất bộ file nộp cuối: <OUT>/04_dong_hang/<W>_parallel.{tsv,xlsx} + <OUT>/notes.xlsx, rồi kiểm tra.

    python scripts/export_final.py [--out dist/final_<ngày>] [--data-root data]

Nguồn: data/<W>/07_export/<W>_parallel.{tsv,xlsx} (đã qua scripts/apply_review_edits.py --stage final; CPO_17 giữ nguyên,
có thêm sheet REVIEW). CPO_26 chưa được xác nhận thuộc đề tài -> <OUT>/04_dong_hang/CPO_26_cho_xac_nhan/, không tính
vào bộ nộp chính thức. notes.xlsx dựng từ docs/notes.tsv (scripts/package_submission.write_notes).

Kiểm tra: TSV = XLSX từng ô và cùng số dòng; không tab/xuống dòng trong ô; không ô gộp, không công thức, không hàng
trống, không ô Hán trống, đúng 4 cột tiêu đề; mọi hàng nhóm sửa tay (07_export/manual/) còn nguyên trừ các hàng có thao
tác ở tầng final (final_edits_log.tsv); notes.xlsx đủ số dòng của docs/notes.tsv.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from export_check import check_files  # noqa: E402
from package_submission import NOTES_TSV, write_notes  # noqa: E402
from src.alignment.export import read_raw_tsv  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OFFICIAL = ("CPO_17", "CPO_18", "CPO_19", "CPO_20")
PENDING = ("CPO_26",)


def xlsx_extra_checks(xlsx: Path) -> list[str]:
    """Công thức và hàng trống trong DONG_HANG (check_files đã kiểm ô gộp, tab, Hán trống)."""
    from openpyxl import load_workbook
    ws = load_workbook(xlsx)["DONG_HANG"]
    errs = []
    if any(isinstance(c.value, str) and c.value.startswith("=") for row in ws.iter_rows() for c in row):
        errs.append("có công thức")
    if any(all(v is None or str(v).strip() == "" for v in row) for row in ws.iter_rows(values_only=True)):
        errs.append("có hàng trống")
    return errs


def manual_kept(exp: Path, w: str, final_rows: list[list[str]]) -> dict:
    """Hàng của bản nhóm sửa tay không bị tầng final đụng tới phải còn nguyên văn trong file nộp."""
    base = exp / "manual" / f"{w}_parallel.tsv"
    log = exp / "final_edits_log.tsv"
    if not base.exists():
        return {"checked": False}
    manual = read_raw_tsv(base)[1:]
    touched: set[int] = set()
    if log.exists():
        with open(log, encoding="utf-8") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                touched.add(int(float(r["line"])))
                res = r["result"]
                if "dòng " in res:                    # thao tác chuyển: hàng đích cũng bị đụng
                    try:
                        touched.add(int(float(res.split("dòng ", 1)[1].split(":")[0])))
                    except ValueError:
                        pass
    have = {tuple(r) for r in final_rows}
    lost = [k + 2 for k, r in enumerate(manual) if (k + 2) not in touched and tuple((r + [""] * 4)[:4]) not in have]
    return {"checked": True, "manual_rows": len(manual), "touched_rows": len(touched), "lost_rows": lost}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=str(REPO / "dist" / f"final_{date.today():%Y%m%d}"))
    p.add_argument("--data-root", default=str(REPO / "data"))
    args = p.parse_args(argv)
    out = Path(args.out)
    dh = out / "04_dong_hang"
    if dh.exists():
        shutil.rmtree(dh)
    report, status = {}, 0
    for w in OFFICIAL + PENDING:
        exp = Path(args.data_root) / w / "07_export"
        dst = dh if w in OFFICIAL else dh / f"{w}_cho_xac_nhan"
        dst.mkdir(parents=True, exist_ok=True)
        for ext in ("tsv", "xlsx"):
            shutil.copy2(exp / f"{w}_parallel.{ext}", dst / f"{w}_parallel.{ext}")
        res = check_files(dst / f"{w}_parallel.xlsx", dst / f"{w}_parallel.tsv")
        res["errors"] += xlsx_extra_checks(dst / f"{w}_parallel.xlsx")
        tsv_lines = (dst / f"{w}_parallel.tsv").read_text(encoding="utf-8-sig").rstrip("\n").split("\n")
        res["tsv_physical_lines"] = len(tsv_lines)
        if any(ln.count("\t") != 3 for ln in tsv_lines):
            res["errors"].append("dòng TSV không đúng 3 TAB")
        keep = manual_kept(exp, w, read_raw_tsv(dst / f"{w}_parallel.tsv")[1:])
        res["manual_edits_kept"] = keep
        if keep.get("lost_rows"):
            res["errors"].append(f"mất {len(keep['lost_rows'])} hàng nhóm sửa tay")
        from openpyxl import load_workbook
        res["sheets"] = load_workbook(dst / f"{w}_parallel.xlsx", read_only=True).sheetnames
        report[w] = res
        status |= bool(res["errors"])
        print(f"{w}: {res.get('rows')} hàng, TSV {res['tsv_physical_lines']} dòng vật lý, TSV=XLSX {res.get('tsv_equals_xlsx')}, "
              f"sheet {res['sheets']}, lỗi {res['errors'] or 'không'}"
              + (f", hàng sửa tay mất {len(keep['lost_rows'])}" if keep.get("checked") else ""))
    n_notes = write_notes(out / "notes.xlsx")
    n_tsv = sum(1 for ln in NOTES_TSV.read_text(encoding="utf-8").splitlines()[1:] if ln.strip())
    report["notes"] = {"rows_xlsx": n_notes, "rows_tsv": n_tsv}
    print(f"notes.xlsx: {n_notes} dòng (docs/notes.tsv {n_tsv})")
    status |= n_notes != n_tsv
    total = sum(report[w]["rows"] for w in OFFICIAL)
    print(f"Tổng hàng chính thức (CPO_17–20): {total}; kèm CPO_26: {total + report['CPO_26']['rows']}")
    (out / "export_check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return int(status)


if __name__ == "__main__":
    sys.exit(main())
