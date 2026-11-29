"""Thu số liệu cho báo cáo nộp bài -> reports/report_stats.json (mọi số trong BAO_CAO lấy từ đây).

    python scripts/collect_report_stats.py [--data-root data] [--out reports/report_stats.json]
                                           [--eval --work-dir <thư mục tạm>]

Chỉ ĐỌC dữ liệu trong data/ và configs/. Với --eval: chạy lại chấm theo bộ chuẩn (`scripts/eval_han_nghia.py`, cặp
han-nghia và han-tho) cho dóng hiện tại và cho baseline `length` (dóng lại bằng `length` trên bản sao 05_cleaning trong
--work-dir, không động tới data/), và `scripts/audit_segmentation.py` (cổng 1-3). Không dùng GPU.

Nhóm số liệu (mỗi work CPO_17..CPO_20 và tổng):
- source: tài liệu, tệp, định dạng, tổng trang, phạm vi, trang loại + lý do, SHA-256 (CPO_17: URL, ngày chạy trích)
- ocr: số trang có run / có dòng mỗi luồng, số dòng han.xml/vie.xml, dòng sửa tay (corrections.tsv), trang OCR lại
- segmentation: số tài liệu, số câu theo lớp (05_cleaning/<lớp>.xml), dòng bị loại khi clean theo lý do
- alignment: số bead mỗi cặp theo kiểu (1-1, 1-n, n-1, n-m, 1-0, 0-1), tỉ lệ bead han-am 1-1 có số chữ Hán = số âm tiết,
  thống kê tool Lab (07_export/han-am/statistic.json, nếu có; ghi ngày file)
- export: file nộp 07_export/<W>_parallel.* (hàng, hàng gộp, ô có nội dung, ô trống theo nguyên nhân), theo thành viên,
  hai cách đếm cặp (theo hàng / theo ô Việt có nội dung) so với chỉ tiêu 2000/người, 8000/nhóm
- evaluation (--eval): strict F1 / row_acc theo bộ chuẩn, baseline length; cổng audit; tự kiểm tra (reports/self_check)
- environment: Python, torch, transformers (my_nlp và .venv-paddle), mô hình, GPU
"""

from __future__ import annotations

import argparse
import csv
import json
import platform
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from export_check import MEMBERS, check_files, member_of, rows_from_file  # noqa: E402
from src.alignment.aligners import han_chars, vi_syllables  # noqa: E402
from src.alignment.serialization import read_alignments  # noqa: E402

WORKS = ("CPO_17", "CPO_18", "CPO_19", "CPO_20", "CPO_26")
PIPELINE_WORKS = ("CPO_18", "CPO_19", "CPO_20", "CPO_26")   # có 06_alignment (CPO_26 không qua OCR/tách lớp)
OCR_WORKS = ("CPO_18", "CPO_19", "CPO_20")
LAYERS = ("han", "am", "nghia", "tho")
PAIRS = ("han-am", "han-nghia", "han-tho")
TARGET_PER_MEMBER = 2000                       # docs/guideline_summary.md mục 1 (tài liệu PDF scan cần OCR)
TARGET_GROUP = 8000
# Lý do loại trang (docs/STATUS.md "Phạm vi trang", docs/ocr_assignment.md)
EXCLUDED_REASONS = {
    "CPO_18": "29 trang ảnh chụp thủ bản (không có chữ in)",
    "CPO_19": "5–13 lời giới thiệu; 258–266 toàn tiếng Việt",
    "CPO_20": "321–621 văn xuôi chỉ có tiếng Việt, không có bản Hán",
}
# 16 trang OCR lại bằng Qwen (reports/clean_full_20261127.md mục 7, "Tốt hơn rõ (16 trang)"; đưa vào data/ ở 5d49ba6)
REOCR_PAGES = {"CPO_18": [208, 286, 353, 369, 470], "CPO_19": [102],
               "CPO_20": [76, 90, 215, 296, 298, 622, 646, 678, 685, 771]}
MODELS = {"ocr_han": "PaddlePaddle/PaddleOCR-VL-1.6 (src/ocr/engines/paddle_ocr.py MODEL_ID)",
          "ocr_vie": "Qwen/Qwen2.5-VL-3B-Instruct, 4-bit nf4 (src/ocr/engines/qwen.py MODEL_ID, BitsAndBytesConfig)",
          "align_nghia_tho": "BAAI/bge-m3 (src/alignment/embeddings.py); LaBSE chỉ dùng khi so sánh",
          "align_am": "tool Levenshtein của Lab (third_party/SN-QN-alignment) + từ điển Lab"}


def count_tag(path: Path, tag: str) -> int:
    if not path.exists():
        return 0
    return len(re.findall(rf"<{tag}[\s>]", path.read_text(encoding="utf-8")))


def load_config(w: str) -> dict:
    p = REPO / "configs" / f"{w}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def parse_pages(spec: str | None) -> list[int]:
    out: list[int] = []
    for part in (spec or "").split(","):
        if part.strip():
            a, _, b = part.partition("-")
            out.extend(range(int(a), int(b or a) + 1))
    return out


def source_info(root: Path, w: str) -> dict:
    meta = json.loads((root / w / "02_extraction" / "metadata.json").read_text(encoding="utf-8"))
    cfg = load_config(w)
    common = cfg.get("common", {})
    if w == "CPO_26":
        ing = meta["layers"]["ingest"]
        return {"title": common.get("work_title"), "package_dir": common.get("package_dir"),
                "format": "TXT Hán–Việt đã dóng theo đoạn", "files": ing["files"],
                "paragraph_pairs": ing["paragraph_pairs"], "books": ["011", "012"], "ingested_at": ing.get("run_at")}
    if w == "CPO_17":
        han = meta["layers"]["han"]
        html = (root / w / "01_sources" / "han.html").read_text(encoding="utf-8")
        url = re.search(r"https://vi\.wikisource\.org/w/index\.php\?title=[^\"&<]+&amp;oldid=\d+", html)
        return {"title": "Chinh phụ ngâm", "package_dir": "CPO_17_ChinhPhuNgam", "format": "web (HTML Wikisource)",
                "file": han["source"]["path"], "sha256": han["source"]["sha256"], "bytes": han["source"]["bytes"],
                "url": url.group(0).replace("&amp;", "&") if url else None,
                "extracted_at": han.get("run_at"), "units": han["counts"]["units"],
                "crawl_date": None}
    pages = meta["layers"]["pages"]
    rng = parse_pages(common.get("pages"))
    excl = parse_pages(cfg.get("clean", {}).get("common", {}).get("excluded_pages"))
    return {"title": common.get("work_title"), "package_dir": common.get("package_dir"), "format": "PDF scan",
            "file": pages["source"]["path"], "sha256": pages["source"]["sha256"], "bytes": pages["source"]["bytes"],
            "total_pages": pages.get("total_pages"), "pages_spec": common.get("pages"), "pages_processed": len(rng),
            "range": [min(rng), max(rng)] if rng else None,
            "excluded_pages_spec": cfg.get("clean", {}).get("common", {}).get("excluded_pages"),
            "excluded_pages": len(excl), "excluded_reason": EXCLUDED_REASONS.get(w)}


def ocr_info(root: Path, w: str) -> dict:
    out: dict = {}
    for layer in ("han", "vie"):
        mp = root / w / "03_ocr" / "manifests" / f"build_{layer}.json"
        if not mp.exists():
            continue
        t = json.loads(mp.read_text(encoding="utf-8"))["totals"]
        out[layer] = {"pages_with_run": t["pages_with_run"], "pages_with_lines": t["pages_with_lines"],
                      "lines_kept": t["n_kept"], "lines_raw": t["n_src"],
                      "xml_lines": count_tag(root / w / "03_ocr" / "ocr_raw" / f"{layer}.xml", "LINE"),
                      "corrections_applied": t.get("n_corrections_applied", 0),
                      "corrections_deleted": t.get("n_corrections_deleted", 0)}
    corr = root / w / "03_ocr" / "corrections" / "corrections.tsv"
    out["corrections_rows"] = max(0, len(corr.read_text(encoding="utf-8").splitlines()) - 1) if corr.exists() else 0
    out["reocr_pages"] = REOCR_PAGES.get(w, [])
    return out


def seg_info(root: Path, w: str) -> dict:
    out = {"documents": count_tag(root / w / "04_segmentation" / "documents.xml", "DOCUMENT"),
           "sentences": {}, "dropped": {}}
    for layer in LAYERS:
        n = count_tag(root / w / "05_cleaning" / f"{layer}.xml", "SENTENCE")
        if n:
            out["sentences"][layer] = n
        d = root / w / "05_cleaning" / f"{layer}.dropped.tsv"
        if d.exists():
            with d.open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh, delimiter="\t"))
            if rows:
                out["dropped"][layer] = dict(Counter(r["reason"] for r in rows).most_common())
    return out


def kind_class(b: dict) -> str:
    a, c = len(b["src_ids"]), len(b["tgt_ids"])
    if a == 0:
        return "0-1"
    if c == 0:
        return "1-0"
    if a == 1 and c == 1:
        return "1-1"
    if a == 1:
        return "1-n"
    if c == 1:
        return "n-1"
    return "n-m"


def align_info(root: Path, w: str) -> dict:
    out: dict = {}
    for pair in PAIRS:
        p = root / w / "06_alignment" / f"{pair}.xml"
        if not p.exists():
            continue
        beads = read_alignments(p)
        info = {"beads": len(beads), "kinds": dict(Counter(kind_class(b) for b in beads).most_common()),
                "low_score": sum("low_score" in b["flags"] for b in beads)}
        if pair == "han-am":
            one = [b for b in beads if kind_class(b) == "1-1"]
            eq = sum(len(han_chars(b["src_text"])) == len(vi_syllables(b["tgt_text"])) for b in one)
            info["one_one_equal_han_syllables"] = {"equal": eq, "of": len(one),
                                                   "ratio": round(eq / len(one), 4) if one else None}
        out[pair] = info
    stat = root / w / "07_export" / "han-am" / "statistic.json"
    if stat.exists():
        s = json.loads(stat.read_text(encoding="utf-8"))["summary"]
        out["lab_tool"] = {k: s[k] for k in s if k in ("alignment_positions", "primary_match_count", "match_rate",
                                                         "mismatch_rate", "similarity_count", "hannom_error_count")}
        out["lab_tool"]["file_date"] = datetime.fromtimestamp(stat.stat().st_mtime).strftime("%Y-%m-%d")
    return out


def export_info(root: Path, w: str) -> dict:
    exp = root / w / "07_export" / f"{w}_parallel"
    files = check_files(exp.with_suffix(".xlsx"), exp.with_suffix(".tsv"))
    out = {"files": files}
    if w in PIPELINE_WORKS:
        from types import SimpleNamespace
        from src.alignment.export import _consolidated_rows
        from src.common.corpus import DataLayout
        rows4, _, info = _consolidated_rows(DataLayout(root, w), SimpleNamespace(exclude_flag=None, min_score=0.0))
        rows = info["_rows"]
        # bản xuất trên đĩa phải trùng hàng dựng lại từ 06_alignment (bản cuối)
        out["rebuilt_equals_file"] = [list(r) for r in rows4] == [
            [c or None for c in row] for row in _read_rows(exp.with_suffix(".xlsx"))]
        out["orphans"] = Counter(f"{o['layer']}:{o['action']}:{o['kind']}" for o in info["_orphans"])
    else:
        rows = rows_from_file(exp.with_suffix(".xlsx"))
    out["rows"] = len(rows)
    out["multi_han_rows"] = sum(len(r.han_ids) > 1 for r in rows)
    out["han_sentences"] = sum(len(r.han_ids) for r in rows)
    out["filled"] = {layer: sum(1 for r in rows if r.cells[layer]) for layer in ("am", "nghia", "tho")}
    out["empty"] = {layer: dict(Counter(r.empty_reason[layer] for r in rows if layer in r.empty_reason))
                    for layer in ("am", "nghia", "tho")}
    out["viet_cells"] = sum(out["filled"].values())
    per_member: dict = {}
    for r in rows:
        m = member_of(w, r.pages[0] if r.pages else 0)
        s = per_member.setdefault(m, {"rows": 0, "multi_han_rows": 0, "filled": Counter()})
        s["rows"] += 1
        s["multi_han_rows"] += len(r.han_ids) > 1
        s["filled"].update(layer for layer in ("am", "nghia", "tho") if r.cells[layer])
    out["members"] = {m: {**s, "filled": dict(s["filled"]), "viet_cells": sum(s["filled"].values())}
                      for m, s in per_member.items()}
    return out


def _read_rows(xlsx: Path) -> list[list]:
    from openpyxl import load_workbook
    return [list(r) for r in list(load_workbook(xlsx)["DONG_HANG"].iter_rows(values_only=True))[1:]]


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(cmd, cwd=REPO, env=env, capture_output=True, text=True, encoding="utf-8", **kw)


def eval_info(root: Path, work_dir: Path) -> dict:
    py = sys.executable
    work_dir.mkdir(parents=True, exist_ok=True)
    base = work_dir / "baseline"
    for w in OCR_WORKS:                          # bản sao tối thiểu để dóng lại bằng length (chỉ work có bộ chuẩn)
        dst = base / w
        if dst.exists():
            shutil.rmtree(dst)
        for sub in ("02_extraction", "04_segmentation", "05_cleaning", "06_alignment"):
            if sub == "02_extraction":
                (dst / sub).mkdir(parents=True)
                shutil.copy2(root / w / sub / "metadata.json", dst / sub / "metadata.json")
            else:
                shutil.copytree(root / w / sub, dst / sub)
        for pair in ("han-nghia", "han-tho"):
            r = run([py, "-m", "src.alignment.align", "--pair", pair, "--work-id", w, "--data-root", str(base),
                     "--method", "length", "--force"])
            if r.returncode:
                raise RuntimeError(r.stderr[-2000:])
    out: dict = {}
    for pair, works in (("han-nghia", "CPO_18,CPO_19,CPO_20"), ("han-tho", "CPO_19,CPO_20")):
        res = {}
        for name, data_root in (("current", root), ("length", base)):
            j = work_dir / f"eval_{pair}_{name}.json"
            cmd = [py, "scripts/eval_han_nghia.py", "--pair", pair, "--work-id", works, "--data-root", str(data_root),
                   "--run", f"r={data_root.as_posix()}/{{work}}/06_alignment/{pair}.xml", "--gold", "--json", str(j)]
            r = run(cmd)
            if r.returncode:
                raise RuntimeError(r.stderr[-2000:])
            d = json.loads(j.read_text(encoding="utf-8"))
            g = d["gold"]["r"]
            res[name] = {"strict_f1": round(g["strict"]["f1"], 4), "row_acc": round(g["row_acc"], 4),
                         "link_f1": round(g["link"]["f1"], 4), "gold_beads": g["gold_beads"]}
            if pair == "han-tho":
                res[name]["scope_docs"] = len(d.get("gold_scope_docs", []))
        res["gold_files"] = {w: v["files"] for w, v in d["gold_projection"].items()}
        out[pair] = res
    audit = {}
    for w in OCR_WORKS:
        j = work_dir / f"audit_{w}.json"
        r = run([py, "scripts/audit_segmentation.py", "--work-id", w, "--data-root", str(root), "--json", str(j)])
        d = json.loads(j.read_text(encoding="utf-8"))
        g = d["gate"]
        checks = g.get("checks", {})
        audit[w] = {"pass_1_3": g.get("pass_1_3"),
                    "checks": {k: v.get("pass") for k, v in checks.items()},
                    "han_am_within_10pct_share": checks.get("3_han_am_10pct", {}).get("share"),
                    "leak_share_max": max(checks.get("2_leak_share", {}).get("share", {}).values() or [0])}
    out["audit"] = audit
    return out


ERROR_LABELS = ("OMISSION", "ADDITION", "MISSING")     # Guideline: tỉ lệ lỗi = cặp lỗi / cặp kiểm hợp lệ


def self_check_info() -> dict:
    """Bảng tự kiểm tra (reports/self_check): nhãn từng cột, tỉ lệ lỗi theo cột = OMISSION+ADDITION+MISSING / số ô
    được kiểm (không tính KHONG_CO và ô chưa có nhãn); theo tác phẩm và cộng cả nhóm."""
    from openpyxl import load_workbook
    cols = {"am": "TT âm", "nghia": "TT nghĩa", "tho": "TT thơ"}
    out: dict = {"works": {}}
    total = {c: Counter() for c in cols}
    for p in sorted((REPO / "reports" / "self_check").glob("CPO_*_self_check.xlsx")):
        wb = load_workbook(p, read_only=True)
        labels = {c: Counter() for c in cols}
        rows_n = filled = 0
        reviewer = None
        for name in wb.sheetnames:
            rows = list(wb[name].iter_rows(values_only=True))
            if name == "HUONG_DAN":
                reviewer = next((r[1] for r in rows if r and r[0] == "Người kiểm"), None)
                continue
            head = list(rows[0])
            for r in rows[1:]:
                rows_n += 1
                vals = {c: r[head.index(t)] for c, t in cols.items()}
                if any(v and v != "KHONG_CO" for v in vals.values()):
                    filled += 1
                for c, v in vals.items():
                    labels[c][v or "(trống)"] += 1
        rates = {}
        for c in cols:
            total[c].update(labels[c])
            checked = sum(n for k, n in labels[c].items() if k not in ("KHONG_CO", "(trống)"))
            err = sum(labels[c][k] for k in ERROR_LABELS)
            rates[c] = {"errors": err, "checked": checked, "rate": round(err / checked, 4) if checked else None}
        out["works"][p.name.split("_self_check")[0]] = {
            "file": p.name, "rows": rows_n, "rows_with_reviewer_label": filled, "reviewer_note": reviewer,
            "labels": {c: dict(v) for c, v in labels.items()}, "error_rate": rates,
            "status": "chưa có (người kiểm chưa điền)" if filled == 0 else "đã điền"}
    out["group"] = {}
    for c in cols:
        checked = sum(n for k, n in total[c].items() if k not in ("KHONG_CO", "(trống)"))
        err = sum(total[c][k] for k in ERROR_LABELS)
        out["group"][c] = {"errors": err, "checked": checked, "rate": round(err / checked, 4) if checked else None}
    return out


def env_info() -> dict:
    from importlib import metadata
    out = {"python_my_nlp": platform.python_version()}
    for pkg in ("torch", "transformers", "bitsandbytes", "openpyxl", "pandas", "opencc", "pdf2image", "numpy"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = None
    sp = REPO / ".venv-paddle" / "Lib" / "site-packages"
    if sp.exists():
        for pkg in ("torch", "transformers"):
            hit = sorted(sp.glob(f"{pkg}-*.dist-info"))
            out[f"{pkg}_venv_paddle"] = hit[0].name[len(pkg) + 1:-len(".dist-info")] if hit else None
    try:
        out["gpu"] = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                    capture_output=True, text=True).stdout.strip()
    except OSError:
        out["gpu"] = None
    out["models"] = MODELS
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-root", default="data")
    p.add_argument("--out", default="reports/report_stats.json")
    p.add_argument("--eval", action="store_true")
    p.add_argument("--work-dir", help="thư mục tạm cho --eval (bản sao baseline length, json chấm)")
    args = p.parse_args(argv)
    root = (REPO / args.data_root) if not Path(args.data_root).is_absolute() else Path(args.data_root)
    rep: dict = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "git_head": run(["git", "rev-parse", "--short", "HEAD"]).stdout.strip(),
                 "works": {}, "targets": {"per_member": TARGET_PER_MEMBER, "group": TARGET_GROUP}}
    for w in WORKS:
        info = {"source": source_info(root, w), "export": export_info(root, w)}
        if w in OCR_WORKS:
            info["ocr"] = ocr_info(root, w)
        info["segmentation"] = seg_info(root, w)
        info["alignment"] = align_info(root, w)
        rep["works"][w] = info
    members: dict = {}
    for w, info in rep["works"].items():
        for m, s in info["export"]["members"].items():
            t = members.setdefault(m, {"works": [], "rows": 0, "viet_cells": 0, "filled": Counter()})
            t["works"].append(w)
            t["rows"] += s["rows"]
            t["viet_cells"] += s["viet_cells"]
            t["filled"].update(s["filled"])
    for m, t in members.items():
        t["filled"] = dict(t["filled"])
        t["meets_target_rows"] = t["rows"] >= TARGET_PER_MEMBER
        t["meets_target_cells"] = t["viet_cells"] >= TARGET_PER_MEMBER
    rep["members"] = dict(sorted(members.items()))
    rep["member_ranges"] = [list(x) for x in MEMBERS]
    rep["totals"] = {
        "rows": sum(i["export"]["rows"] for i in rep["works"].values()),
        "viet_cells": sum(i["export"]["viet_cells"] for i in rep["works"].values()),
        "filled": dict(sum((Counter(i["export"]["filled"]) for i in rep["works"].values()), Counter())),
        "han_sentences": sum(i["segmentation"]["sentences"].get("han", 0) for i in rep["works"].values()),
        "pages_processed": sum(i["source"].get("pages_processed", 0) for i in rep["works"].values()),
    }
    rep["totals"]["meets_group_rows"] = rep["totals"]["rows"] >= TARGET_GROUP
    rep["totals"]["meets_group_cells"] = rep["totals"]["viet_cells"] >= TARGET_GROUP
    if args.eval:
        rep["evaluation"] = eval_info(root, Path(args.work_dir or REPO / "dist" / "_report_eval"))
    rep["self_check"] = self_check_info()
    rep["environment"] = env_info()
    text = json.dumps(rep, ensure_ascii=False, indent=1, default=lambda o: dict(o) if isinstance(o, Counter) else str(o))
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"-> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
