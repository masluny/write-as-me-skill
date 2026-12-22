#!/usr/bin/env python3
"""Ingest your writing samples (PDF / DOCX / TXT / MD) into build/corpus.jsonl.

Text is extracted *verbatim* — nothing is corrected or cleaned up, because the
quirks in your writing are exactly the fingerprint we want to capture.

Put your samples in ./samples (see samples/README.md) and run:

    python3 tools/corpus_ingest.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import kit  # noqa: E402
ROOT = TOOLS_DIR.parent
DEFAULT_CORPUS = ROOT / "samples"
BUILD_DIR = ROOT / "build"

# filename keyword -> genre label (checked in order). Name your files with one
# of these keywords (e.g. email_to_landlord.txt, uni_essay_2024.pdf) so drafts
# can be matched to the right kind of sample.
GENRE_KEYWORDS = [
    ("email", "email"),
    ("letter", "email"),
    ("essay", "essay"),
    ("report", "report"),
    ("article", "article"),
    ("blog", "article"),
    ("answer", "answer"),
    ("writing", "writing"),
]


def infer_genre(name: str) -> str:
    low = name.lower()
    for kw, genre in GENRE_KEYWORDS:
        if kw in low:
            return genre
    return "other"


def extract_pdf(path: Path) -> str:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        sys.exit("PDF input needs pymupdf:  pip install pymupdf")
    parts = []
    with fitz.open(path) as doc:
        for page in doc:
            parts.append(page.get_text("text"))
    return "\n".join(parts)


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _numbering(d) -> dict:
    """(numId, level) -> its number format ('bullet', 'decimal', ...) from the document's lists."""
    try:
        root = d.part.numbering_part.element
    except Exception:  # noqa: BLE001 - a document with no lists has no numbering part
        return {}
    levels = {}
    for an in root.findall(_W + "abstractNum"):
        fmts = {}
        for lvl in an.findall(_W + "lvl"):
            f = lvl.find(_W + "numFmt")
            fmts[int(lvl.get(_W + "ilvl", 0))] = f.get(_W + "val") if f is not None else "bullet"
        levels[an.get(_W + "abstractNumId")] = fmts
    out = {}
    for num in root.findall(_W + "num"):
        a = num.find(_W + "abstractNumId")
        if a is not None:
            for ilvl, fmt in levels.get(a.get(_W + "val"), {}).items():
                out[(int(num.get(_W + "numId")), ilvl)] = fmt
    return out


def _runs_md(par) -> str:
    """A paragraph's text with its bold, italics and links written as Markdown."""
    from docx.text.run import Run
    parts = []
    items = par.iter_inner_content() if hasattr(par, "iter_inner_content") else par.runs
    for it in items:
        if isinstance(it, Run):
            text, bold, italic = it.text, bool(it.bold), bool(it.italic)
        else:  # a hyperlink
            url = getattr(it, "url", "") or getattr(it, "address", "")
            text, bold, italic = (f"[{it.text}]({url})" if url and it.text.strip() else it.text), False, False
        if parts and parts[-1][1:] == (bold, italic):
            parts[-1][0] += text
        else:
            parts.append([text, bold, italic])
    out = []
    for text, bold, italic in parts:
        mark = ("**" if bold else "") + ("*" if italic else "")
        core = text.strip()
        if not mark or not core:
            out.append(text)
            continue
        lead, tail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
        out.append(f"{lead}{mark}{core}{mark[::-1]}{tail}")
    return "".join(out)


def extract_docx(path: Path) -> str:
    """The text of a .docx with the formatting its writer gave it, as Markdown: headings, bulleted
    and numbered lists, bold, italics, links and tables. So the samples show how they format a
    document; the measurements still read only the running prose."""
    try:
        import docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError:
        sys.exit("DOCX input needs python-docx:  pip install python-docx")
    d = docx.Document(str(path))
    fmts = _numbering(d)
    counters: dict = {}
    out = []
    for el in d.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "tbl":
            rows = [[" ".join(c.text.split()).replace("|", "/") for c in r.cells] for r in Table(el, d).rows]
            if rows:
                lines = ["| " + " | ".join(r) + " |" for r in rows]
                lines.insert(1, "| " + " | ".join("---" for _ in rows[0]) + " |")
                out.append("\n".join(lines))
            continue
        if tag != "p":
            continue
        par = Paragraph(el, d)
        text = _runs_md(par).strip()
        if not text:
            continue
        style = (par.style.name if par.style is not None else "") or ""
        m = re.match(r"(?i)heading (\d)", style)
        if style.lower() in ("title", "subtitle") or m:
            level = 1 if style.lower() == "title" else 2 if style.lower() == "subtitle" else min(6, int(m.group(1)))
            out.append("#" * level + " " + par.text.strip())
            continue
        ppr = el.pPr
        num = ppr.numPr if ppr is not None else None
        if num is not None and num.numId is not None and num.numId.val:
            nid, lvl = num.numId.val, num.ilvl.val if num.ilvl is not None else 0
            fmt = fmts.get((nid, lvl), "bullet")
        elif "list bullet" in style.lower() or "list number" in style.lower():
            nid, lvl, fmt = style, 0, "decimal" if "number" in style.lower() else "bullet"
        else:
            out.append(text)
            continue
        n = counters[(nid, lvl)] = counters.get((nid, lvl), 0) + 1
        for key in [k for k in counters if k[0] == nid and k[1] > lvl]:
            del counters[key]
        marker = "-" if fmt in ("bullet", "none") else f"{n}."
        out.append("    " * min(lvl, 2) + f"{marker} {text}")
    return "\n\n".join(out)


def extract_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


EXTRACTORS = {
    ".pdf": extract_pdf,
    ".docx": extract_docx,
    ".txt": extract_text_file,
    ".md": extract_text_file,
}


def clean(text: str) -> str:
    """Normalise whitespace only — content stays byte-for-byte otherwise."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)  # collapse big gaps to one blank line
    return text.strip()


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z']+", text))


def ingest(corpus_dir: Path) -> list[dict]:
    docs: list[dict] = []
    for path in sorted(corpus_dir.iterdir()):
        if path.name.startswith(".") or path.suffix.lower() not in EXTRACTORS:
            continue
        if path.name.lower() == "readme.md":
            continue  # the folder's instructions, not the writer's writing
        try:
            raw = EXTRACTORS[path.suffix.lower()](path)
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001 - report and continue
            print(f"  ! skipped {path.name}: {e}", file=sys.stderr)
            continue
        # Real paragraphs whatever the file came as (a PDF breaks every line and leaves no blank
        # line between paragraphs), then the running prose without titles and list items: what
        # the measurements read. `shown` keeps the titles, for the samples the model sees.
        shown = kit.reflow(clean(raw))
        text = kit.prose(shown)
        n = word_count(text)
        if n < 20:
            print(
                f"  ! skipped {path.name}: only {n} words (likely image-only PDF)",
                file=sys.stderr,
            )
            continue
        # a file's mtime says when it was copied, not written — only trust a
        # year in the filename (e.g. uni_essay_2024.pdf)
        m = re.search(r"(?<!\d)(?:19|20)\d{2}(?!\d)", path.stem)
        year = int(m.group(0)) if m else None
        docs.append(
            {
                "path": str(path),
                "name": path.name,
                "genre": infer_genre(path.name),
                "year": year,
                "weight": 1.0,
                "n_words": n,
                "n_chars": len(text),
                "text": text,
                "shown": shown,
            }
        )
    return docs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS,
                    help="folder with your writing samples (default: ./samples)")
    ap.add_argument("--out", type=Path, default=BUILD_DIR / "corpus.jsonl")
    args = ap.parse_args()

    if not args.corpus.exists():
        sys.exit(f"corpus dir not found: {args.corpus}")

    docs = ingest(args.corpus)
    if not docs:
        sys.exit(
            "no documents ingested — put .txt/.md/.pdf/.docx samples in "
            f"{args.corpus} (see samples/README.md)"
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")

    total = sum(d["n_words"] for d in docs)
    print(f"Ingested {len(docs)} documents ({total} words) -> {args.out}")
    for d in docs:
        print(f"  {d['name']:<36} {d['genre']:<8} {d['year'] or '-':<4}  {d['n_words']:>5}w")
    if len(docs) < 6:
        print("\n  Tip: 8+ samples across a few genres gives a much sharper fingerprint.")


if __name__ == "__main__":
    main()
