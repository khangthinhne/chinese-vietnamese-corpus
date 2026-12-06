"""Đóng gói bài nộp -> thư mục submission/ (gitignore) + dist/<name>.zip (cấu trúc theo docs/guideline_summary.md mục 2).

    python scripts/build_report.py                      # trước: dist/report/BAO_CAO.pdf + .docx
    python scripts/package_submission.py [--name CV06_24125104_24125071_24125040_24125027] [--no-pdf] [--max-mb 300]

Gói (<MA_DE_TAI> = CV06, người dùng chốt 2026-11-30):
    BAO_CAO.pdf, BAO_CAO.docx
    CV06_CPO_18 .. CV06_CPO_20/
        01_nguon/                     PDF gốc + nguon.md (tệp, số trang, SHA-256, phạm vi)
        02_ocr_tho/han/, viet/        TXT OCR thô từng trang NNNN.txt (03_ocr/ocr_raw_text/han, vie), trang trong phạm vi
        03_text_sach/                 05_cleaning/text: han.txt, viet_am.txt, viet_nghia.txt, viet_tho.txt, mapping.tsv
        04_dong_hang/                 07_export: <W>_parallel.tsv/.xlsx, <W>_parallel_orphans.tsv; dich_am_lab/ (nếu có)
    CV06_CPO_17/, CV06_CPO_26/        (nguồn văn bản, không OCR) cùng bộ số thư mục:
        01_nguon/han/, 01_nguon/viet/ (+ nguon.md); 02_ocr_tho/README.md "nguồn văn bản, không OCR";
        03_text_sach/, 04_dong_hang/
    notes.xlsx                        docs/notes.tsv: chỗ bản dịch/bản Hán sai khác (Guideline: ghi notes, không sửa)
    TU_KIEM_TRA/                      reports/self_check/*.xlsx; v2/ = reports/self_check_v2/*.xlsx (chấm theo hàng)
Mọi tên file trong gói là ASCII không dấu (ascii_name), zip ghi tên UTF-8; verify báo lỗi nếu còn tên ngoài ASCII.
Nếu zip > --max-mb: đóng gói lại không kèm PDF (01_nguon/ chỉ còn nguon.md). Sau khi đóng gói: giải nén vào thư mục tạm,
kiểm file dóng hàng (scripts/export_check.check_files), tìm chuỗi nhạy cảm (đường dẫn máy, token) trong file văn bản
và trong XML bên trong .xlsx/.docx.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from export_check import check_files  # noqa: E402

WORKS = ("CPO_17", "CPO_18", "CPO_19", "CPO_20", "CPO_26")
TEXT_WORKS = ("CPO_17", "CPO_26")              # nguồn văn bản, không OCR: 02_ocr_tho chỉ có README
TOPIC = "CV06"                                  # mã đề tài
# MSSV: nhóm trưởng trước, rồi các thành viên theo thứ tự danh sách đăng ký (tên zip: <MA_DE_TAI>_<MSV1>_..._<MSV4>.zip)
MEMBER_IDS = ("24125104", "24125071", "24125040", "24125027")
FORBIDDEN = re.compile(r"[A-Za-z]:\\\\?(?:Users|Projects|claude_scratch)|KIMHANNOM|HF_TOKEN|hf_[A-Za-z0-9]{20,}|"
                       r"api[_-]?key|/c/Users/", re.IGNORECASE)
TEXT_EXT = {".txt", ".tsv", ".md", ".json", ".html", ".csv", ".xml"}


NOTES_TSV = REPO / "docs" / "notes.tsv"
NOTES_HEADER = ["Tên tác phẩm", "Câu Hán", "Câu Việt", "Lỗi", "Chỉnh sửa"]   # theo đề; Lỗi mở đầu bằng nhãn OMISSION/ADDITION/MISSING


def ascii_name(name: str) -> str:
    """Tên file ASCII không dấu: bỏ dấu (NFD), đ -> d, khoảng trắng -> _, chỉ giữ [A-Za-z0-9._-]
    ("Tong Tap Van Hoc Viet Nam 08.pdf" -> "Tong_Tap_Van_Hoc_Viet_Nam_08.pdf", "Sưu tầm.pdf" -> "Suu_tam.pdf")."""
    import unicodedata
    s = unicodedata.normalize("NFD", name.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"\s+", "_", s)
    return re.sub(r"[^A-Za-z0-9._-]", "", s) or "file"


def copy_ascii(src: Path, dst_dir: Path) -> Path:
    dst = dst_dir / ascii_name(src.name)
    shutil.copy2(src, dst)
    return dst


def write_notes(path: Path) -> int:
    """docs/notes.tsv -> notes.xlsx (sheet NOTES, các cột theo Guideline). Trả số dòng ghi chú."""
    from openpyxl import Workbook
    rows = []
    if NOTES_TSV.exists():
        lines = NOTES_TSV.read_text(encoding="utf-8").splitlines()
        rows = [ln.split("\t") for ln in lines[1:] if ln.strip()]
    wb = Workbook()
    ws = wb.active
    ws.title = "NOTES"
    ws.append(NOTES_HEADER)
    for r in rows:
        ws.append((r + [""] * len(NOTES_HEADER))[:len(NOTES_HEADER)])
    for col, width in zip("ABCDE", (34, 40, 50, 70, 45)):
        ws.column_dimensions[col].width = width
    wb.save(path)
    return len(rows)


def parse_pages(spec: str | None) -> set[int]:
    out: set[int] = set()
    for part in (spec or "").split(","):
        if part.strip():
            a, _, b = part.partition("-")
            out.update(range(int(a), int(b or a) + 1))
    return out


def work_meta(w: str) -> dict:
    cfg_path = REPO / "configs" / f"{w}.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    common = cfg.get("common", {})
    meta = json.loads((REPO / "data" / w / "02_extraction" / "metadata.json").read_text(encoding="utf-8"))
    return {"package_dir": common.get("package_dir") or "CPO_17_ChinhPhuNgam", "title": common.get("work_title"),
            "pages": common.get("pages"), "excluded": cfg.get("clean", {}).get("common", {}).get("excluded_pages"),
            "meta": meta}


def nguon_md(w: str, info: dict, with_pdf: bool) -> str:
    meta = info["meta"]["layers"]
    if w == "CPO_26":
        ing = meta["ingest"]
        files = "\n".join(f"  - `{f['path'].split('/', 1)[1]}` ({f['bytes']} byte, {f.get('paragraphs')} đoạn), "
                          f"SHA-256 `{f['sha256']}`" for f in ing["files"])
        return (f"# Nguồn CPO_26 – {info['title']}\n\n"
                "- Văn bản chữ Hán và bản dịch tiếng Việt dạng TXT, đã dóng theo đoạn (dòng i file Hán ↔ dòng i file Việt).\n"
                "- `han/011.han.txt`, `viet/011.viet.txt`: 卷十一·本紀第十一 代宗 (Quyển 011 – Bản kỷ đệ thập nhất – Đại Tông)\n"
                "- `han/012.han.txt`, `viet/012.viet.txt`: 卷十二·本紀第十二 德宗上 (Quyển 012 – Bản kỷ đệ thập nhị – "
                "Đức Tông thượng)\n"
                f"- Tệp:\n{files}\n"
                f"- Số cặp đoạn: {ing['paragraph_pairs']}; không OCR.\n")
    if w == "CPO_17":
        src = meta["han"]["source"]
        return ("# Nguồn CPO_17 – Chinh phụ ngâm\n\n"
                "- Nguồn: Wikisource tiếng Việt, https://vi.wikisource.org/w/index.php?title=Chinh_phụ_ngâm&oldid=119129\n"
                f"- `han/han.html` ({src['bytes']} byte), SHA-256 `{src['sha256']}` (chữ Hán + phiên âm)\n"
                "- `viet/viet.html`: bản dịch tiếng Việt (do nhóm cung cấp)\n"
                f"- Trích xuất (Hán + phiên âm): {meta['han'].get('run_at')}; ngày tải trang: chưa ghi nhận\n"
                "- Định dạng: HTML, không OCR.\n")
    src = meta["pages"]["source"]
    return (f"# Nguồn {w} – {info['title']}\n\n"
            f"- Tệp: `{Path(src['path']).name}` ({src['bytes']} byte), SHA-256 `{src['sha256']}`\n"
            f"- Tổng số trang PDF: {meta['pages'].get('total_pages')}; phạm vi xử lý: {info['pages']}; "
            f"trang loại khi làm sạch: {info['excluded']}\n"
            "- Định dạng: PDF scan; chữ Hán và bản dịch tiếng Việt in chung một quyển (Hán, phiên âm, dịch nghĩa, dịch thơ).\n"
            + ("- PDF gốc kèm trong thư mục này.\n" if with_pdf else
               "- PDF gốc KHÔNG kèm (gói vượt giới hạn dung lượng); đối chiếu bằng SHA-256 ở trên.\n"))


def build_tree(root: Path, with_pdf: bool, rep: Path | None = None) -> list[str]:
    notes = []
    rep = rep or REPO / "dist" / "report"
    for name in ("BAO_CAO.pdf", "BAO_CAO.docx"):
        if not (rep / name).exists():
            raise SystemExit(f"Thiếu {rep / name}; chạy scripts/build_report.py trước")
        shutil.copy2(rep / name, root / name)
    for w in WORKS:
        info = work_meta(w)
        base = root / f"{TOPIC}_{w}"                # <MA_DE_TAI>_<MA_TAC_PHAM>
        data = REPO / "data" / w
        src_dir = base / "01_nguon"
        src_dir.mkdir(parents=True)
        if w == "CPO_26":
            for sub, pat in (("han", "*.han.txt"), ("viet", "*.viet.txt")):
                (src_dir / sub).mkdir()
                for f in sorted((data / "01_source" / sub).glob(pat)):
                    copy_ascii(f, src_dir / sub)
        elif w == "CPO_17":
            # web: 01_nguon/han/han.html, 01_nguon/viet/viet.html; không OCR nên không có 02_ocr_tho
            for sub, name in (("han", "han.html"), ("viet", "viet.html")):
                (src_dir / sub).mkdir()
                f = data / "01_sources" / name
                if f.exists():
                    copy_ascii(f, src_dir / sub)
                else:
                    (src_dir / sub / "README.md").write_text(
                        f"Chưa có {name}: đặt vào data/CPO_17/01_sources/{name} rồi chạy lại "
                        "scripts/package_submission.py.\n", encoding="utf-8")
                    notes.append(f"CPO_17: thiếu data/CPO_17/01_sources/{name}")
        elif with_pdf:
            pdf = REPO / "data" / w / info["meta"]["layers"]["pages"]["source"]["path"]
            copy_ascii(pdf, src_dir)
        (src_dir / "nguon.md").write_text(nguon_md(w, info, with_pdf), encoding="utf-8")
        ocr = base / "02_ocr_tho"
        if w in TEXT_WORKS:
            ocr.mkdir()
            (ocr / "README.md").write_text(
                f"{w}: nguồn văn bản (đã có sẵn chữ Hán và bản dịch dạng văn bản), không OCR; thư mục này để trống "
                "để giữ cùng bộ số thư mục 01_nguon / 02_ocr_tho / 03_text_sach / 04_dong_hang với các tác phẩm khác.\n",
                encoding="utf-8")
        else:
            keep = parse_pages(info["pages"])
            for src_layer, dst_layer in (("han", "han"), ("vie", "viet")):
                d = ocr / dst_layer
                d.mkdir(parents=True)
                for f in sorted((data / "03_ocr" / "ocr_raw_text" / src_layer).glob("*.txt")):
                    if f.stem.isdigit() and int(f.stem) in keep:
                        shutil.copy2(f, d / f.name)
        clean = base / "03_text_sach"
        shutil.copytree(data / "05_cleaning" / "text", clean)
        out = base / "04_dong_hang"
        out.mkdir(parents=True)
        for suffix in (".tsv", ".xlsx", "_orphans.tsv"):
            f = data / "07_export" / f"{w}_parallel{suffix}"
            if f.exists():
                shutil.copy2(f, out / f.name)
        lab = data / "07_export" / "han-am"
        lab_files = [f for f in (sorted(lab.glob("*_color.xlsx")) + [lab / "statistic.json"]) if f.exists()]
        if lab_files:
            (out / "dich_am_lab").mkdir()
            for f in lab_files:
                shutil.copy2(f, out / "dich_am_lab" / f.name)
            ran = date.fromtimestamp(max(f.stat().st_mtime for f in lab_files)).isoformat()
            (out / "dich_am_lab" / "README.md").write_text(
                "Minh chứng dóng Hán–âm bằng tool Levenshtein của Lab (file màu và thống kê match_rate), "
                f"chạy ngày {ran} (python -m src.alignment.lab_han_am --work-id {w}).\n", encoding="utf-8")
        else:
            notes.append(f"{w}: không có minh chứng tool Lab")
    tk = root / "TU_KIEM_TRA"
    tk.mkdir()
    for f in sorted((REPO / "reports" / "self_check").glob("CPO_*_self_check.xlsx")):
        shutil.copy2(f, tk / f.name)
    v2 = sorted((REPO / "reports" / "self_check_v2").glob("CPO_*.xlsx"))
    if v2:
        (tk / "v2").mkdir()
        for f in v2:
            shutil.copy2(f, tk / "v2" / f.name)
    n_notes = write_notes(root / "notes.xlsx")
    notes.append(f"notes.xlsx: {n_notes} dòng")
    return notes


def make_zip(root: Path, zip_path: Path) -> None:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(root.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(root.parent).as_posix())


def verify(zip_path: Path) -> dict:
    res: dict = {"files": 0, "forbidden": [], "parallel": {}, "non_ascii_names": []}
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path) as z:
            res["non_ascii_names"] = [n for n in z.namelist() if not n.isascii() or " " in n]
            z.extractall(tmp)
        for f in Path(tmp).rglob("*"):
            if not f.is_file():
                continue
            res["files"] += 1
            if f.name in (".env",) or "third_party" in f.parts:
                res["forbidden"].append(f.name)
            texts = []
            if f.suffix in TEXT_EXT:
                texts.append(f.read_text(encoding="utf-8", errors="ignore"))
            elif f.suffix in (".xlsx", ".docx"):
                with zipfile.ZipFile(f) as inner:
                    texts += [inner.read(n).decode("utf-8", "ignore") for n in inner.namelist()
                              if n.endswith((".xml", ".rels"))]
            for t in texts:
                m = FORBIDDEN.search(t)
                if m:
                    res["forbidden"].append(f"{f.relative_to(tmp).as_posix()}: {m.group(0)}")
                    break
        for x in Path(tmp).rglob("*_parallel.xlsx"):
            if x.parent.name.endswith("_dong_hang"):
                c = check_files(x, x.with_suffix(".tsv"))
                res["parallel"][x.stem] = {"rows": c.get("rows"), "errors": c["errors"],
                                           "tsv_equals_xlsx": c.get("tsv_equals_xlsx")}
    return res


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--name", default="_".join((TOPIC, *MEMBER_IDS)))
    p.add_argument("--out-dir", default="submission", help="thư mục chứa các file nộp (xoá và dựng lại)")
    p.add_argument("--no-pdf", action="store_true", help="không kèm PDF gốc")
    p.add_argument("--max-mb", type=float, default=300)
    p.add_argument("--report-dir", default="dist/report", help="nơi lấy BAO_CAO.pdf/.docx (build_report.py --out)")
    args = p.parse_args(argv)
    dist = REPO / "dist"
    dist.mkdir(exist_ok=True)
    stage = REPO / args.out_dir
    zip_path = dist / f"{args.name}.zip"
    for with_pdf in ([False] if args.no_pdf else [True, False]):
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True)
        notes = build_tree(stage, with_pdf, REPO / args.report_dir)
        make_zip(stage, zip_path)
        mb = zip_path.stat().st_size / 2 ** 20
        print(f"{zip_path.name}: {mb:.1f} MB (PDF gốc: {'có' if with_pdf else 'không'})")
        if mb <= args.max_mb:
            break
        print(f"> {args.max_mb} MB: đóng gói lại không kèm PDF")
    res = verify(zip_path)
    res["size_mb"] = round(zip_path.stat().st_size / 2 ** 20, 1)
    res["with_pdf"] = with_pdf
    res["notes"] = notes
    print(json.dumps(res, ensure_ascii=False, indent=1))
    ok = not res["forbidden"] and not res["non_ascii_names"] and all(not v["errors"] and v["tsv_equals_xlsx"] for v in res["parallel"].values())
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
