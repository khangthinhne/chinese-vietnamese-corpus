"""Áp kết quả review toàn bộ (reports/review_full) lên file nộp CPO_18–20 bằng một danh sách thao tác có cấu trúc.

    python scripts/apply_review_edits.py [--edits reports/review_full/edits.tsv] [--work-id CPO_18,CPO_19,CPO_20] [--check]

Nguồn: data/<W>/07_export/pipeline/<W>_parallel.tsv (bản pipeline xuất ra, chép một lần trước khi sửa; không bao giờ ghi
đè). Đích: data/<W>/07_export/<W>_parallel.tsv + .xlsx (sheet DONG_HANG; TSV thô = XLSX), nhật ký
data/<W>/07_export/review_edits_log.tsv. Chạy lại luôn ra cùng kết quả (idempotent).

edits.tsv (tab, dòng '#' là chú thích; dòng TSV tính cả dòng tiêu đề, theo bản pipeline):
    work  line  col  op  arg  [target]  [source]  [note]
    col: han | am | nghia | tho (bỏ trống cho delrow)
    op:
      fix      arg = "CŨ => MỚI"   thay; CŨ phải có đúng một lần trong ô (nguyên văn hoặc theo từ, bỏ qua dấu câu)
      del      arg = CHUỖI        xoá chuỗi (đúng một lần)
      mv       arg = CHUỖI, target = dòng đích   cắt chuỗi, chèn vào ô cùng cột của hàng đích
      cutfrom  arg = CHUỖI, target            cắt từ CHUỖI tới hết ô, chèn vào hàng đích
      cutto    arg = CHUỖI, target            cắt từ đầu ô tới hết CHUỖI, chèn vào hàng đích
      delfrom / delto   arg = CHUỖI        xoá từ CHUỖI tới hết ô / từ đầu ô tới hết CHUỖI
      set      arg = NỘI DUNG MỚI (rỗng = để trống ô)
      prepend / append   arg = CHUỖI thêm vào đầu / cuối ô
      delrow   xoá hàng (ô Việt phải đã trống hoặc đã chuyển đi trước đó)
      insrow   target = số hàng mới dạng thập phân (vd 212.5): chèn một hàng trống, các thao tác sau gọi hàng đó bằng số này
      resplit  arg = các cụm mở đầu ngăn bởi '//', target = dòng cuối: gộp khối rồi chia lại ranh giới câu
    Chèn vào hàng đích: đích ở SAU nguồn -> thêm vào ĐẦU ô đích; đích ở TRƯỚC nguồn -> thêm vào CUỐI ô đích; nhiều
    đoạn cùng chèn vào một ô giữ thứ tự dòng nguồn. Thao tác không áp được (không thấy / thấy > 1 lần) -> lỗi, dừng.

Hai tầng (--stage):
    review (mặc định)  gốc 07_export/pipeline/, edits reports/review_full/edits.tsv, nhật ký review_edits_log.tsv.
    final              gốc 07_export/manual/<W>_parallel.tsv = bản nhóm sửa tay trong XLSX (commit 927cbaf, chụp một lần
                       từ XLSX), edits reports/final_check/edits.tsv, nhật ký final_edits_log.tsv. Dòng tính theo hàng
                       Excel của bản sửa tay. Khi đã có manual/, tầng review từ chối ghi (sẽ xoá mất sửa tay) trừ khi --force.
    handcheck          gốc 07_export/handcheck/<W>_parallel.tsv = file nộp sau tầng final (chụp một lần), edits
                       reports/review_final/edits.tsv (3 thành viên kiểm tay toàn bộ, scripts/review_split_final.py),
                       nhật ký handcheck_edits_log.tsv. Dòng = cột "Hàng (file nộp)" của sheet kiểm. Khi đã có
                       handcheck/, tầng final từ chối ghi trừ khi --force.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.alignment.export import read_raw_tsv, write_raw_tsv  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
WORKS = ("CPO_18", "CPO_19", "CPO_20", "CPO_26")
STAGES = {
    "review": ("pipeline", REPO / "reports" / "review_full" / "edits.tsv", "review_edits_log.tsv"),
    "final": ("manual", REPO / "reports" / "final_check" / "edits.tsv", "final_edits_log.tsv"),
    "handcheck": ("handcheck", REPO / "reports" / "review_final" / "edits.tsv", "handcheck_edits_log.tsv"),
}
LATER = {"review": "manual", "final": "handcheck"}   # tầng sau đã có gốc -> tầng trước không được ghi đè
COLS = {"han": 0, "am": 1, "nghia": 2, "tho": 3}
HEADER = ["Hán", "Dịch âm", "Dịch nghĩa", "Dịch thơ"]
TOK = re.compile(r"[^\W_]+")
CLOSERS = ".,;:!?…”\"'»)》」』"


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def locate(cell: str, q: str, han: bool = False) -> tuple[int, int] | None:
    """(a, b) của q trong cell: nguyên văn đúng 1 lần, hoặc theo từ (bỏ qua dấu câu/khoảng trắng) đúng 1 lần."""
    cell, q = nfc(cell), nfc(q).strip()
    if not q:
        return None
    if cell.count(q) == 1:
        a = cell.index(q)
        return a, a + len(q)
    if han:
        chars = [(i, c) for i, c in enumerate(cell) if TOK.match(c)]
        s, t = "".join(c for _, c in chars), "".join(TOK.findall(q))
        hits = [m.start() for m in re.finditer(re.escape(t), s)] if t else []
        if len(hits) != 1:
            return None
        return chars[hits[0]][0], chars[hits[0] + len(t) - 1][0] + 1
    qw = [w.lower() for w in TOK.findall(q)]
    spans = [(m.start(), m.end(), m.group(0).lower()) for m in TOK.finditer(cell)]
    words = [x[2] for x in spans]
    hits = [i for i in range(len(words) - len(qw) + 1) if qw and words[i:i + len(qw)] == qw]
    if len(hits) != 1:
        return None
    i = hits[0]
    a, b = spans[i][0], spans[i + len(qw) - 1][1]
    if q and q[-1] in CLOSERS:                      # chuỗi trích kết thúc bằng dấu câu: lấy cả dấu câu của ô
        while b < len(cell) and cell[b] in CLOSERS:
            b += 1
    return a, b


def word_fix(cell: str, old: str, new: str, han: bool) -> str | None:
    """Thay CŨ bằng MỚI; nếu số từ bằng nhau thì thay từng từ, giữ dấu câu của ô."""
    pos = locate(cell, old, han)
    if pos is None:
        return None
    a, b = pos
    cell, new = nfc(cell), nfc(new)
    seg = cell[a:b]
    if not han:
        ow, nw = TOK.findall(seg), TOK.findall(new)
        if len(ow) == len(nw) and nfc(old).strip() not in cell:
            out, last, k = [], 0, 0
            for m in TOK.finditer(seg):
                out.append(seg[last:m.start()])
                out.append(nw[k])
                k += 1
                last = m.end()
            out.append(seg[last:])
            return cell[:a] + "".join(out) + cell[b:]
    return cell[:a] + new + cell[b:]


def multi_fix(cell: str, pairs: list[tuple[str, str]], han: bool) -> tuple[str, list[bool]]:
    """Áp nhiều sửa CŨ->MỚI trên cùng một ô, mỗi sửa định vị trong văn bản GỐC; sửa giữ số từ thì thay theo vị trí
    từng từ (các sửa chồng nhau cộng dồn), sửa đổi số từ / chữ Hán thì thay cả cụm sau cùng."""
    cell = nfc(cell)
    spans = [(m.start(), m.end()) for m in TOK.finditer(cell)]
    words = [cell[a:b] for a, b in spans]
    low = [x.lower() for x in words]
    new_words = dict()
    ok, phrase_ops = [], []
    for old, new in pairs:
        ow, nw = [x.lower() for x in TOK.findall(nfc(old))], TOK.findall(nfc(new))
        hits = [i for i in range(len(low) - len(ow) + 1) if ow and low[i:i + len(ow)] == ow] if not han else []
        if not han and len(hits) == 1 and len(ow) == len(nw):
            for k in range(len(ow)):
                if nw[k].lower() != ow[k]:
                    new_words[hits[0] + k] = nw[k]
            ok.append(True)
        else:
            phrase_ops.append((old, new))
            ok.append(None)
    out, last = [], 0
    for i, (a, b) in enumerate(spans):
        out.append(cell[last:a])
        out.append(new_words.get(i, words[i]))
        last = b
    out.append(cell[last:])
    res = "".join(out)
    it = iter(phrase_ops)
    for k, v in enumerate(ok):
        if v is None:
            old, new = next(it)
            r = word_fix(res, old, new, han)
            ok[k] = r is not None
            if r is not None:
                res = r
    return res, ok


def tidy(s: str) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    s = re.sub(r"\s+([,.;:!?…])", r"\1", s)
    return s


class Table:
    """Hàng theo dòng TSV gốc; ô = phần chèn đầu + thân + phần chèn cuối (để giữ thứ tự khi gộp nhiều đoạn)."""

    def __init__(self, rows: list[list[str]]):
        self.body = {k + 2: list((r + [""] * 4)[:4]) for k, r in enumerate(rows)}
        self.touched: set[tuple[int, int]] = set()     # ô có thao tác: chỉ các ô này được chuẩn hoá khoảng trắng
        self.pre = defaultdict(list)                  # (line, col) -> [(src_line, text)]
        self.post = defaultdict(list)
        self.deleted: set[int] = set()
        self.seq = 0                                  # thứ tự chèn (nhiều đoạn từ cùng một dòng nguồn)

    def cell(self, line: int, col: int) -> str:
        if line not in self.body:
            raise ValueError(f"không có dòng TSV {line}")
        return nfc(self.body[line][col])

    def put(self, line: int, col: int, text: str) -> None:
        self.body[line][col] = text
        self.touched.add((line, col))

    def insert(self, src: int, dst: int, col: int, text: str) -> None:
        if dst not in self.body:
            raise ValueError(f"không có dòng đích {dst}")
        self.seq += 1
        (self.pre if dst > src else self.post)[(dst, col)].append((src, self.seq, text))
        self.touched.add((dst, col))

    def rows(self) -> list[list[str]]:
        out = []
        for line in sorted(self.body):
            if line in self.deleted:
                continue
            cells = []
            for col in range(4):
                if (line, col) not in self.touched:
                    cells.append(self.body[line][col])
                    continue
                parts = [t for *_, t in sorted(self.pre[(line, col)])] + [self.body[line][col]] + \
                        [t for *_, t in sorted(self.post[(line, col)])]
                sep = "" if col == 0 else " "
                cells.append(tidy(sep.join(p for p in parts if p.strip())) if col else "".join(p.strip() for p in parts))
            out.append(cells)
        return out


def resplit(t: Table, first: int, col: int, last: int, arg: str) -> str:
    """Gộp ô `col` của các dòng first..last rồi chia lại theo cụm mở đầu của từng dòng first+1..last (ngăn bởi '//';
    '-' = dòng đó để trống). Mỗi cụm phải xuất hiện đúng một lần sau điểm cắt trước."""
    lines = sorted(ln for ln in t.body if first <= ln <= last and ln not in t.deleted)
    if any(t.pre.get((ln, col)) or t.post.get((ln, col)) for ln in lines):
        raise ValueError("resplit: khối đã có đoạn chuyển đến, đặt resplit trước các mv")
    text = tidy(" ".join(t.cell(ln, col) for ln in lines if t.cell(ln, col).strip()))
    heads = [h.strip() for h in arg.split("//")]
    if len(heads) != len(lines) - 1:
        raise ValueError(f"resplit: cần {len(lines) - 1} cụm mở đầu, có {len(heads)}")
    cuts, start = [], 0
    for h in heads:
        if h == "-":
            cuts.append(None)
            continue
        pos = locate(text[start:], h, col == 0)
        if pos is None:
            raise ValueError(f"resplit: không thấy đúng một lần {h!r} sau vị trí {start}")
        start += pos[0]
        cuts.append(start)
    ends = [c for c in cuts if c is not None] + [len(text)]
    t.put(first, col, text[:ends[0]].strip())
    k = 0
    for ln, c in zip(lines[1:], cuts):
        if c is None:
            t.put(ln, col, "")
        else:
            t.put(ln, col, text[c:ends[k + 1]].strip())
            k += 1
    return f"chia lại {first}..{last}"


def apply_op(t: Table, op: dict) -> str:
    line, col, kind, arg = op["line"], COLS.get(op["col"], -1), op["op"], op["arg"]
    han = col == 0
    if kind == "delrow":
        if any(t.body[line][c].strip() for c in (1, 2, 3)) or any(t.pre[(line, c)] or t.post[(line, c)] for c in (1, 2, 3)):
            raise ValueError("delrow: ô Việt chưa trống")
        t.deleted.add(line)
        return "xoá hàng"
    if kind == "insrow":
        dst = num(op["target"])
        if dst in t.body:
            raise ValueError(f"insrow: hàng {dst} đã có")
        t.body[dst] = ["", "", "", ""]
        return f"chèn hàng {dst}"
    if kind == "resplit":
        return resplit(t, line, col, num(op["target"]), arg)
    cell = t.cell(line, col)
    if kind == "fix":
        old, _, new = arg.partition("=>")
        res = word_fix(cell, old.strip(), new.strip(), han)
        if res is None:
            raise ValueError(f"fix: không thấy đúng một lần {old.strip()!r}")
        t.put(line, col, res)
        return f"{old.strip()} => {new.strip()}"
    if kind == "set":
        t.put(line, col, nfc(arg))
        return f"đặt lại: {arg[:60]}"
    if kind in ("prepend", "append"):
        t.put(line, col, (nfc(arg) + ("" if han else " ") + cell) if kind == "prepend" else (cell + ("" if han else " ") + nfc(arg)))
        return f"{kind}: {arg[:60]}"
    pos = locate(cell, arg, han)
    if pos is None:
        raise ValueError(f"{kind}: không thấy đúng một lần {arg!r}")
    a, b = pos
    if kind in ("cutfrom", "delfrom"):
        a, b = a, len(cell)
    elif kind in ("cutto", "delto"):
        a, b = 0, b
        while b < len(cell) and cell[b] in CLOSERS:
            b += 1
    piece = cell[a:b]
    t.put(line, col, cell[:a] + ("" if han else " ") + cell[b:])
    if kind in ("del", "delfrom", "delto"):
        return f"xoá: {piece[:60]}"
    if kind in ("mv", "cutfrom", "cutto"):
        t.insert(line, num(op["target"]), col, piece.strip())
        return f"chuyển sang dòng {op['target']}: {piece[:60]}"
    raise ValueError(f"thao tác lạ {kind}")


def num(x: str) -> int | float:
    """Số dòng: nguyên (dòng có sẵn) hoặc thập phân (hàng chèn bằng insrow)."""
    return float(x) if "." in str(x) else int(x)


def read_edits(path: Path) -> list[dict]:
    out = []
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.startswith("#") or raw.startswith("work\t"):
            continue
        c = raw.split("\t") + [""] * 8
        out.append({"n": n, "work": c[0].strip(), "line": num(c[1]), "col": c[2].strip(), "op": c[3].strip(),
                    "arg": c[4], "target": c[5].strip(), "source": c[6].strip(), "note": c[7].strip()})
    return out


def read_xlsx(path: Path) -> list[list[str]]:
    """Sheet DONG_HANG -> các hàng dữ liệu (bỏ tiêu đề), ô rỗng = ''."""
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True)["DONG_HANG"]
    out = [[("" if v is None else str(v)) for v in (list(r) + [None] * 4)[:4]] for r in ws.iter_rows(values_only=True)]
    return out[1:]


def write_xlsx(path: Path, rows: list[list[str]]) -> None:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "DONG_HANG"
    ws.append(HEADER)
    for r in rows:
        ws.append(r)
    for col in "ABCD":
        ws.column_dimensions[col].width = 60
    wb.save(path)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--stage", choices=sorted(STAGES), default="review")
    p.add_argument("--edits", default=None, help="mặc định theo --stage")
    p.add_argument("--force", action="store_true", help="tầng review vẫn ghi dù đã có bản sửa tay manual/")
    p.add_argument("--work-id", default=",".join(WORKS))
    p.add_argument("--data-root", default=str(REPO / "data"))
    p.add_argument("--check", action="store_true", help="chỉ kiểm tra thao tác, không ghi file")
    args = p.parse_args(argv)
    base_dir, default_edits, log_name = STAGES[args.stage]
    edits = read_edits(Path(args.edits or default_edits))
    status = 0
    for w in [x.strip() for x in args.work_id.split(",") if x.strip()]:
        exp = Path(args.data_root) / w / "07_export"
        base = exp / base_dir / f"{w}_parallel.tsv"
        later = exp / LATER.get(args.stage, "")
        if args.stage in LATER and later.exists() and not args.check and not args.force:
            print(f"{w}: đã có {later} (gốc của tầng sau); tầng {args.stage} sẽ ghi đè mất, dùng tầng sau")
            status = 1
            continue
        if not base.exists():                        # lần đầu: giữ bản gốc của tầng
            base.parent.mkdir(parents=True, exist_ok=True)
            if args.stage in ("review", "handcheck"):
                shutil.copy2(exp / f"{w}_parallel.tsv", base)
            else:                                    # bản sửa tay nằm trong XLSX
                write_raw_tsv(base, HEADER, read_xlsx(exp / f"{w}_parallel.xlsx"))
        rows = read_raw_tsv(base)
        t = Table(rows[1:])
        log, errors = [], []
        ops = [e for e in edits if e["work"] == w]
        # 1) mọi fix của một ô định vị theo VĂN BẢN GỐC của ô (nhiều sửa chồng lên cùng một cụm vẫn áp được)
        fixes = defaultdict(list)
        for e in ops:
            if e["op"] == "fix":
                fixes[(e["line"], COLS[e["col"]])].append(e)
        for (line, col), group in fixes.items():
            try:
                orig = t.cell(line, col)
            except ValueError as exc:
                errors += [f"edits.tsv:{e['n']} {w} dòng {line}: {exc}" for e in group]
                continue
            res, ok = multi_fix(orig, [(e["arg"].partition("=>")[0].strip(), e["arg"].partition("=>")[2].strip())
                                       for e in group], col == 0)
            for e, good in zip(group, ok):
                if good:
                    log.append((e["n"], line, e["col"], "fix", e["arg"], e["source"], e["note"]))
                else:
                    errors.append(f"edits.tsv:{e['n']} {w} dòng {line} {e['col']} fix: không thấy đúng một lần "
                                  f"{e['arg'].partition('=>')[0].strip()!r}")
            if res != orig:
                t.put(line, col, res)
        # 2) các thao tác khác theo thứ tự trong file
        for e in ops:
            if e["op"] == "fix":
                continue
            try:
                log.append((e["n"], e["line"], e["col"], e["op"], apply_op(t, e), e["source"], e["note"]))
            except (ValueError, KeyError) as exc:
                errors.append(f"edits.tsv:{e['n']} {w} dòng {e['line']} {e['col']} {e['op']}: {exc}")
        final = t.rows()
        print(f"{w}: {len(ops)} thao tác, {len(errors)} lỗi, {len(rows) - 1} -> {len(final)} hàng; "
              f"{dict(Counter(e['op'] for e in ops))}")
        for msg in errors[:30]:
            print("  LỖI", msg)
        if errors:
            status = 1
        if args.check or errors:
            continue
        write_raw_tsv(exp / f"{w}_parallel.tsv", HEADER, final)
        write_xlsx(exp / f"{w}_parallel.xlsx", final)
        with open(exp / log_name, "w", encoding="utf-8", newline="") as fh:
            wr = csv.writer(fh, delimiter="\t", lineterminator="\n")
            wr.writerow(["edits_row", "line", "col", "op", "result", "source", "note"])
            wr.writerows(log)
    return status


if __name__ == "__main__":
    sys.exit(main())
