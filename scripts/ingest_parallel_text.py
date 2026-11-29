"""Nạp nguồn văn bản Hán–Việt ĐÃ DÓNG THEO ĐOẠN (TXT, không OCR) thành câu đã làm sạch để dóng hàng.

    python scripts/ingest_parallel_text.py --work-id CPO_26 [--data-root data] [--source-dir 01_source]

Đầu vào: `<W>/<source-dir>/han/<quyển>.han.txt` và `viet/<quyển>.viet.txt` (cùng tiền tố quyển, ví dụ `011`). Hai file
cùng một quyển phải có cùng số dòng và dòng trống ở cùng vị trí: dòng i (không trống) của file Hán và file Việt là MỘT
cặp đoạn. Kiểm tra lệch thì dừng, không đoán.

Đầu ra:
- `05_cleaning/han.xml`, `05_cleaning/nghia.xml`: câu tách bằng bộ tách câu của pipeline
  (`src.segmentation.sentences.make_sentences`, chế độ `punct`: Hán theo 。！？；, Việt theo . ? ! ;).
  Mỗi cặp đoạn là một "tài liệu" (`<W>.<NNN>`, đánh số liên tục qua các quyển) để bước dóng không vượt đoạn.
  `PAGES` = số quyển (011 -> 11) vì nguồn không có trang; `SOURCE_IDS` = `<quyển>.han|viet.L<dòng>` (truy vết về dòng).
- `02_extraction/metadata.json` (layers.ingest): tệp nguồn, SHA-256, số đoạn, số câu.
Văn bản giữ nguyên (chỉ bỏ khoảng trắng đầu/cuối dòng); không chuẩn hoá thêm.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.cleaning.model import RawLine  # noqa: E402
from src.common.corpus import DataLayout  # noqa: E402
from src.common.sentences import save_sentences  # noqa: E402
from src.segmentation.sentences import SentenceConfig, make_sentences  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_pairs(src: Path) -> tuple[list[tuple[str, int, int, str, str]], list[dict]]:
    """[(quyển, số quyển, dòng, đoạn Hán, đoạn Việt)], thông tin tệp. Dừng nếu hai file lệch dòng."""
    pairs, files = [], []
    for han_file in sorted((src / "han").glob("*.han.txt")):
        book = han_file.name.split(".")[0]
        viet_file = src / "viet" / f"{book}.viet.txt"
        if not viet_file.exists():
            raise SystemExit(f"Thiếu {viet_file}")
        h = han_file.read_text(encoding="utf-8-sig").splitlines()
        v = viet_file.read_text(encoding="utf-8-sig").splitlines()
        if len(h) != len(v):
            raise SystemExit(f"{book}: số dòng Hán {len(h)} != Việt {len(v)}")
        bad = [k + 1 for k, (x, y) in enumerate(zip(h, v)) if bool(x.strip()) != bool(y.strip())]
        if bad:
            raise SystemExit(f"{book}: dòng trống lệch ở dòng {bad[:10]}")
        n = 0
        for k, (x, y) in enumerate(zip(h, v), 1):
            if x.strip():
                pairs.append((book, int(book), k, x.strip(), y.strip()))
                n += 1
        for f in (han_file, viet_file):
            files.append({"path": f.relative_to(src.parent).as_posix(), "sha256": sha256(f), "bytes": f.stat().st_size})
        files[-1]["paragraphs"] = files[-2]["paragraphs"] = n
    if not pairs:
        raise SystemExit(f"Không có cặp *.han.txt / *.viet.txt trong {src}")
    return pairs, files


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--work-id", required=True)
    p.add_argument("--data-root", default="data")
    p.add_argument("--source-dir", default="01_source")
    args = p.parse_args(argv)
    layout = DataLayout(Path(args.data_root), args.work_id)
    pairs, files = read_pairs(layout.work_dir / args.source_dir)
    lines = {"han": [], "nghia": []}
    for d, (book, page, k, han, viet) in enumerate(pairs, 1):
        doc = f"{args.work_id}.{d:03d}"
        lines["han"].append(RawLine(f"{doc}.P{page:04d}.S001", page, han, raw_text=han,
                                    source_ids=[f"{book}.han.L{k:03d}"], document_id=doc))
        lines["nghia"].append(RawLine(f"{doc}.P{page:04d}.L001", page, viet, raw_text=viet,
                                      source_ids=[f"{book}.viet.L{k:03d}"], document_id=doc))
    counts = {}
    for layer, raw in lines.items():
        sents, dropped = make_sentences(args.work_id, layer, raw, SentenceConfig(layer=layer, split="punct"))
        save_sentences(layout, layer, sents)
        counts[layer] = {"sentences": len(sents), "dropped": len(dropped)}
        print(f"{layer}: {len(raw)} đoạn -> {len(sents)} câu (bỏ {len(dropped)})")
    meta_path = layout.metadata_path
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {"work_id": args.work_id,
                                                                                             "layers": {}}
    meta.setdefault("layers", {})["ingest"] = {
        "script": "scripts/ingest_parallel_text.py", "source_dir": args.source_dir, "files": files,
        "paragraph_pairs": len(pairs), "counts": counts, "split": "punct",
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(pairs)} cặp đoạn -> {layout.cleaning_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
