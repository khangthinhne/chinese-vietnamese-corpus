"""docs/report/BAO_CAO.md -> BAO_CAO.html -> BAO_CAO.docx + BAO_CAO.pdf (Microsoft Word qua COM, Windows).

    python scripts/build_report.py [--src docs/report/BAO_CAO.md] [--out dist/report]

Bộ chuyển Markdown tối giản (đủ cho báo cáo): tiêu đề #/##, đoạn văn, bảng `|...|`, **đậm**, `mã`. Không cần pandoc.
In số trang PDF (pypdfium2). Máy không có Word: chỉ ghi HTML.
"""

from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

CSS = """
@page WordSection1 { size: 595.3pt 841.9pt; margin: 45pt 45pt 45pt 45pt; }
div.WordSection1 { page: WordSection1; }
body { font-family: 'Times New Roman'; font-size: 11pt; line-height: 1.15; }
h1 { font-size: 15pt; text-align: center; margin: 0 0 4pt 0; }
h2 { font-size: 12.5pt; margin: 8pt 0 3pt 0; }
p { margin: 0 0 4pt 0; text-align: justify; }
table { border-collapse: collapse; width: 100%; margin: 2pt 0 5pt 0; }
th, td { border: 0.5pt solid #555; padding: 1pt 3pt; font-size: 9pt; vertical-align: top; }
th { background: #e8e8e8; }
code { font-family: 'Consolas'; font-size: 8.5pt; }
"""


def inline(text: str) -> str:
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    return t


def md_to_html(md: str) -> str:
    out, para, lines = [], [], md.splitlines()

    def flush():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if ln.startswith("# "):
            flush(); out.append(f"<h1>{inline(ln[2:])}</h1>")
        elif ln.startswith("## "):
            flush(); out.append(f"<h2>{inline(ln[3:])}</h2>")
        elif ln.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            body = [r for r in rows[2:]] if len(rows) > 1 and set("".join(rows[1])) <= set("-: ") else rows[1:]
            t = ["<table>", "<tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr>"]
            t += ["<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body]
            out.append("\n".join(t + ["</table>"]))
            continue
        elif not ln.strip():
            flush()
        else:
            para.append(ln.strip())
        i += 1
    flush()
    return ("<html><head><meta charset='utf-8'><style>" + CSS + "</style></head><body><div class='WordSection1'>"
            + "\n".join(out) + "</div></body></html>")


def word_convert(html_path: Path, docx: Path, pdf: Path) -> None:
    ps = f"""
$w = New-Object -ComObject Word.Application; $w.Visible = $false
try {{
  $d = $w.Documents.Open('{html_path}')
  $d.SaveAs2('{docx}', 16)
  $d.SaveAs2('{pdf}', 17)
  $d.Close($false)
}} finally {{ $w.Quit() }}
"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src", default="docs/report/BAO_CAO.md")
    p.add_argument("--out", default="dist/report")
    args = p.parse_args(argv)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    h = out / "BAO_CAO.html"
    h.write_text(md_to_html(Path(args.src).read_text(encoding="utf-8")), encoding="utf-8")
    docx, pdf = out / "BAO_CAO.docx", out / "BAO_CAO.pdf"
    try:
        word_convert(h, docx, pdf)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Không chuyển được bằng Word ({exc}); chỉ có {h}")
        return 1
    import pypdfium2
    n = len(pypdfium2.PdfDocument(str(pdf)))
    print(f"{docx}\n{pdf}\nSố trang PDF: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
