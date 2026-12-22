"""A draft as a person types it: keyboard characters, and only the formatting a person gives a
text in a document editor such as Google Docs.

Drafts come back in the part of Markdown that Google Docs reads itself (Tools > Preferences >
Enable Markdown, then right-click > Paste from Markdown), which is also what a person does there
with the keyboard and the toolbar:

    # Title, ## Heading, ### Subheading
    **bold** and *italics*
    - bulleted and 1. numbered lists, nested by indenting
    | a simple | table |
    [a link](https://example.com)

Everything else a model likes to add goes: horizontal rules, block quotes, code blocks and code
spans, strikethrough, HTML tags, footnotes, images, emoji, and the characters no keyboard types
(curly quotes, long dashes, the one-character ellipsis; see plain.py). A line break inside a
paragraph becomes a new paragraph, as pressing Enter in a document makes one.

How much of that a draft may use is up to the writer and the request (`allowance`, `check`): an
email is plain paragraphs, a report may have a title and headings, a table comes when it's asked
for. What the scorer measures is the running prose only (`prose`), as it is in the samples.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from plain import _char, _headings, plain

# ---------------------------------------------------------------------------------------------
# Lines

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
ITEM = re.compile(r"^(\s*)([-*+]|\d{1,3}[.)])\s+(.*)$")
ROW = re.compile(r"^\|.*\|$")
SEP_ROW = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$")
RULE = re.compile(r"^([-*_])(\s*\1){2,}$")
LABEL = re.compile(r"^(\*\*[^*\n]+\*\*:?|\d+(\.\d+)*[.)]?)$")      # a bold line or a bare "2." over text
# A list item as samples have it (PDF bullets and dashes, "a)" items too).
LIST_LINE = re.compile(r"^([-*•–]\s|\d+[.)]\s|[a-z][.)]\s)")
_LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)")
_BOLD = re.compile(r"\*\*(?=\S)([^\n]+?)(?<=\S)\*\*")
_ITALIC = re.compile(r"(?<![\w*])\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?![\w*])")


def is_heading_line(par: str) -> bool:
    """A title line in a sample, not prose: '# Essay', '1. The problem', 'Introduction', '2.'."""
    s = par.strip()
    if s.startswith("#") or re.fullmatch(r"\d+(\.\d+)*[.)]?", s):
        return True
    return len(s.split()) <= 8 and not re.search(r"[.!?:,;…\"'”’]$", s) and s[:1].isupper() | s[:1].isdigit()


# ---------------------------------------------------------------------------------------------
# Typed text

_TAGS = "br|p|div|span|u|ins|mark|sup|sub|small|big|b|strong|i|em|s|del|strike|font|center|hr|a"


def _pre(text: str) -> str:
    """What has to go before the characters are mapped: code, HTML, images, footnotes."""
    text = re.sub(r"^[ \t]*(```|~~~).*$\n?", "", text, flags=re.M)            # code fences
    text = re.sub(r"(`+)([^`\n]+?)\1", r"\2", text)                            # code spans
    text = re.sub(r"!\[[^\]\n]*\]\([^)\n]*\)", "", text)                       # images
    text = re.sub(r"<((?:https?://|mailto:)[^>\s]+)>", r"\1", text)            # <autolinks>
    text = re.sub(r"(?i)<(b|strong)>(.+?)</\1>", r"**\2**", text)
    text = re.sub(r"(?i)<(i|em)>(.+?)</\1>", r"*\2*", text)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(rf"(?i)</?(?:{_TAGS})\b[^>\n]*>", "", text)
    text = re.sub(r"^\[\^[^\]\n]+\]:.*$", "", text, flags=re.M)                # footnotes
    text = re.sub(r"\[\^[^\]\n]+\]", "", text)
    text = re.sub(r"^[ \t]*\[[^\]\n]+\]:[ \t]+\S+.*$", "", text, flags=re.M)   # link references
    text = re.sub(r"\[([^\]\n]+)\]\[[^\]\n]*\]", r"\1", text)
    return text


def _keyboard(text: str) -> str:
    """Keyboard characters only (plain.py's mapping), keeping the indentation of nested lists."""
    text = unicodedata.normalize("NFKC", text)
    lines = []
    for line in text.split("\n"):
        lead = re.match(r"[ \t]*", line).group()
        lines.append(lead.replace("\t", "    ") + "".join(_char(c) for c in line[len(lead):]))
    return unicodedata.normalize("NFC", "\n".join(lines))


def _inline(s: str) -> str:
    s = re.sub(r"~~(.+?)~~", r"\1", s)
    s = re.sub(r"(?<![\w*])__(?=\S)(.+?)(?<=\S)__(?![\w*])", r"**\1**", s)
    s = re.sub(r"(?<![\w*_])_(?=[^\s_])([^_\n]+?)(?<=[^\s_])_(?![\w*_])", r"*\1*", s)
    s = re.sub(r"\*{4,}", "", s)
    s = re.sub(r"(?<=\S)[ ]{2,}", " ", s.strip())
    s = re.sub(r"(?<=\S) +([,.;:!?])(?=\s|$)", r"\1", s)
    return s.strip()


def _unbold(s: str) -> str:
    m = re.fullmatch(r"(\*\*|\*)([^*]+)\1:?", s.strip())
    return m.group(2).strip() if m else s.strip()


def typed(text: str) -> str:
    """`text` as a person types it: keyboard characters, Markdown only for a title and headings,
    bold, italics, lists, tables and links, one blank line between blocks, and each line of a
    paragraph a paragraph of its own (as Enter makes in a document)."""
    text = _keyboard(_pre(text.replace("\r\n", "\n").replace("\r", "\n")))
    lines: list[tuple[str, str]] = []           # (kind, line): heading, item, row, text, blank
    stack: list[int] = []                       # indents of the open list levels
    seen_text = False
    for raw in text.split("\n"):
        indent = len(raw) - len(raw.lstrip(" "))
        s = re.sub(r"^(>\s?)+", "", raw.strip()).strip()        # block quotes lose their marker
        if not s:
            lines.append(("blank", ""))
            continue
        prev = lines[-1][0] if lines else "blank"
        if (re.fullmatch(r"=+|-+", s) and prev == "text" and len(lines[-1][1].split()) <= 12
                and not re.search(r"[.!?,;]$", lines[-1][1])):          # Setext underline
            lines[-1] = ("heading", ("# " if s[0] == "=" else "## ") + _unbold(lines[-1][1]))
            continue
        if RULE.match(s.replace(" ", "")):                        # horizontal rule
            continue
        if not seen_text:
            seen_text = True
            m = re.match(r"(?i)^(\*\*)?(subject|title)\s*:\s*(\*\*)?\s*(.*)$", s)
            if m:
                body = _unbold(m.group(4))
                if m.group(2).lower() == "title" and body:
                    lines.append(("heading", "# " + _inline(body)))
                continue                                         # an email's subject isn't its text
        m = HEADING.match(s)
        if m:
            body = _inline(_unbold(m.group(2)))
            if body:
                lines.append(("heading", m.group(1) + " " + body))
            continue
        m = ITEM.match(" " * indent + s)
        if m:
            rest = re.sub(r"^\[[ xX]\]\s+", "", m.group(3)).strip()
            if not rest:
                continue
            last_item = next((k for k, _ in reversed(lines) if k != "blank"), None) == "item"
            if not last_item or not stack:
                stack = [indent]
            elif indent > stack[-1] + 1:
                stack.append(indent)
            else:
                while len(stack) > 1 and indent < stack[-1] - 1:
                    stack.pop()
            level = min(2, len(stack) - 1)
            marker = "-" if m.group(2) in "-*+" else m.group(2)[:-1] + "."
            lines.append(("item", "    " * level + marker + " " + _inline(rest)))
            continue
        if ROW.match(s):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if SEP_ROW.match(s) and prev == "row":
                lines.append(("sep", "| " + " | ".join("---" for _ in cells) + " |"))
            else:
                lines.append(("row", "| " + " | ".join(_inline(c) for c in cells) + " |"))
            continue
        s = _inline(s)
        if s:
            lines.append(("text", s))

    blocks: list[list[str]] = []
    kinds: list[str] = []
    for i, (kind, line) in enumerate(lines):
        prev = next((k for k, _ in reversed(lines[:i]) if k != "blank"), None)
        gap = i > 0 and lines[i - 1][0] == "blank"
        if kind == "blank":
            continue
        if (kind == "item" and kinds and kinds[-1] == "list" and prev == "item"
                and (line.startswith(" ") or line[:1].isdigit() == blocks[-1][-1].lstrip()[:1].isdigit()
                     or blocks[-1][-1].startswith(" "))):
            blocks[-1].append(line)                               # blank lines inside a list go
        elif kind == "text" and kinds and kinds[-1] == "list" and not gap:
            blocks[-1][-1] += " " + line                          # an item running on
        elif kind in ("row", "sep") and kinds and kinds[-1] == "table" and not gap:
            blocks[-1].append(line)
        elif (kind == "text" and kinds and kinds[-1] == "text" and not gap
              and len(blocks[-1][-1]) >= 60 and not re.search(r"[.!?:;,]$", blocks[-1][-1])
              and re.match(r"[a-z0-9(]", line)):
            blocks[-1][-1] += " " + line                          # a hard-wrapped paragraph
        else:
            blocks.append([line])
            kinds.append({"item": "list", "row": "table", "sep": "table"}.get(kind, kind))
    out = []
    for kind, block in zip(kinds, blocks):
        if kind == "table" and (len(block) < 2 or not SEP_ROW.match(block[1])):
            if len(block) < 2:
                kind, block = "text", [_inline(" ".join(c.strip() for c in block[0].strip("|").split("|")))]
            else:
                n = block[0].count("|") - 1
                block.insert(1, "| " + " | ".join("---" for _ in range(n)) + " |")
        out.append("\n".join(block))
    return "\n\n".join(b for b in out if b.strip())


# ---------------------------------------------------------------------------------------------
# Without the formatting

def unmark_line(s: str) -> str:
    s = _LINK.sub(r"\1", s)
    s = _BOLD.sub(r"\1", s)
    return _ITALIC.sub(r"\1", s)


def unmark(text: str) -> str:
    """Every word of the text with the formatting taken off: headings and list items as lines,
    table rows as their cells. For the checks that read all the words (copying, slips)."""
    out = []
    for line in text.split("\n"):
        s = line.strip()
        if "|" in s and SEP_ROW.match(s):
            continue
        m = HEADING.match(s)
        if m:
            s = m.group(2)
        m = ITEM.match(s)
        if m:
            s = m.group(3)
        if ROW.match(s):
            s = " ".join(c.strip() for c in s.strip("|").split("|") if c.strip())
        out.append(unmark_line(s))
    return "\n".join(out)


def prose(text: str) -> str:
    """The running prose of a text, without titles, headings, list items and tables: what the
    measurements read, in the samples and in a draft alike."""
    pars = []
    for block in re.split(r"\n\s*\n", text):
        keep = [l.strip() for l in block.split("\n")
                if l.strip() and not (HEADING.match(l.strip()) or LIST_LINE.match(l.strip())
                                      or ITEM.match(l) or ROW.match(l.strip()))]
        par = "\n".join(unmark_line(l) for l in keep)
        if par and not is_heading_line(par):
            pars.append(par)
    return "\n\n".join(pars)


def measured(text: str) -> str:
    """What the scorer reads of a draft: its prose, or, when lists and tables carry most of it,
    the whole text said as sentences."""
    p = prose(text)
    if len(p.split()) >= 0.5 * len(unmark(text).split()):
        return p
    rows = []
    for line in text.split("\n"):
        s = line.strip()
        if ROW.match(s):
            if not SEP_ROW.match(s):
                rows.append(", ".join(c.strip() for c in s.strip("|").split("|") if c.strip()) + ".")
        else:
            rows.append(line)
    return plain("\n".join(rows))


# ---------------------------------------------------------------------------------------------
# What a text uses

FORMATS = ("title", "headings", "lists", "bold", "italics", "table", "links")
_ONE = {"title": "a title", "headings": "a heading", "lists": "a list", "bold": "a bold phrase",
        "italics": "a phrase in italics", "table": "a table", "links": "a link"}
_MANY = {"title": "titles", "headings": "headings", "lists": "lists", "bold": "bold phrases",
         "italics": "phrases in italics", "table": "tables", "links": "links"}
# Only a .docx or Markdown sample shows bold, italics, tables and links; a PDF or a .txt loses them.
RICH = {".docx", ".md", ".markdown"}
INLINE = {"bold", "italics", "table", "links"}


def _count(fmt: str, n: int) -> str:
    return _ONE[fmt] if n == 1 else f"{n} {_MANY[fmt]}"


def features(text: str) -> dict:
    """How much formatting a text uses: a title (0 or 1), headings, lists, bold phrases, phrases in
    italics, tables and links, plus the URLs and the number of words."""
    t = typed(text)
    blocks = [b for b in re.split(r"\n\s*\n", t) if b.strip()]
    kinds = []
    for b in blocks:
        first = b.split("\n")[0]
        if HEADING.match(first.strip()):
            kinds.append("heading")
        elif ITEM.match(first):
            kinds.append("list")
        elif ROW.match(first.strip()):
            kinds.append("table")
        elif LABEL.match(first.strip()) and "\n" not in b:
            kinds.append("label")
        else:
            kinds.append("text")
    flat = [unmark(b) for b in blocks]
    bare = {i for i in _headings(flat) if kinds[i] == "text"} - {len(blocks) - 1}
    heads = sorted({i for i, k in enumerate(kinds) if k == "heading"}
                   | {i for i, k in enumerate(kinds) if k == "label" and i + 1 < len(blocks)} | bare)
    title = 1 if heads and heads[0] == 0 and not re.fullmatch(r"\d+(\.\d+)*[.)]?", blocks[0].strip()) else 0
    # a plain title that wraps onto a second line is still one title
    n_heads = len(heads) - title - (1 if title and 0 in bare and 1 in bare else 0)
    body = "\n\n".join(b for b, k in zip(blocks, kinds) if k not in ("heading", "label"))
    return {
        "title": title,
        "headings": max(0, n_heads),
        "lists": kinds.count("list"),
        "bold": len(_BOLD.findall(body)),
        "italics": len(_ITALIC.findall(_BOLD.sub(r"\1", body))),
        "table": kinds.count("table"),
        "links": len(_LINK.findall(t)),
        "urls": [u for _, u in _LINK.findall(t)],
        "words": len(re.findall(r"[^\W_]+(?:'[^\W_]+)?", unmark(t))),
    }


def baseline(samples: list[dict]) -> list[dict]:
    """Each sample's formatting, with its genre and whether its file could show bold and tables."""
    return [{**features(s["text"]), "genre": s["genre"], "rich": Path(s.get("name", "")).suffix.lower() in RICH}
            for s in samples]


# ---------------------------------------------------------------------------------------------
# What a draft may use

# What a person might do in a document of each kind without being asked, when the writer's own
# samples don't show more: per format (in any text, more per 1,000 words). The writer's habit
# raises it; the request can ask for anything.
USUAL = {
    "report": {"title": (1, 0), "headings": (1, 5), "lists": (1, 2), "bold": (0, 2)},
    "article": {"title": (1, 0), "headings": (0, 3), "lists": (0, 1), "bold": (0, 1)},
    "essay": {"title": (1, 0)},
    "email": {"lists": (0, 2)},
    "answer": {"lists": (0, 2), "bold": (0, 1)},
    "other": {"title": (1, 0), "headings": (0, 2), "lists": (1, 0), "bold": (0, 1)},
}

_ASK = {
    "title": r"\b(with|add|give it|and|plus) (a |an )?(title|headline)\b|\btitled\b|\b(z|ze) tytułem\b|\bzatytułuj\w*|\bzatytułowan\w*|\btytuł\b",
    "headings": r"\b(sub)?(headings?|headers?|headlines)\b|\bsections\b|\bnagłówk\w*|\bnagłówek\b|\bsekcj\w*|\bśródtytuł\w*|\brozdział\w*",
    "lists": (r"\bbullet(ed)?( points?| list)?\b|\b(numbered|bulleted|ordered)\b|\b(as|in|with|into|make|plus) (a )?(short )?"
              r"(list|points|steps)\b|\bchecklist\b|\blist (of|the|them|it)\b|\bwypunkt\w*|\bw punktach\b|\bpunkt(y|ach|ami)\b"
              r"|\blist[aęyą]\b|\bnumerowan\w*|\bkrok(i|ach|ami)\b"),
    "bold": r"\bbold\w*|\bhighlight\w* (the )?(key|main|important)\b|\bpogrub\w*|\bwytłuszcz\w*|\bboldem\b",
    "italics": r"\bitalic\w*|\bkursyw\w*",
    "table": (r"\b(in|as|with|into|add|make|include|using|plus) (a |an |the )?(simple |short |small |comparison )?tables?\b"
              r"|\btables? (of|with|comparing|showing)\b|\btabel\w*|\btabelk\w*"),
}
_FORMATTED = r"\bformatted\b|\bwith formatting\b|\bformat it\b|\bsformatowan\w*|\bz formatowaniem\b|\bsformatuj\w*"
_PLAIN = (r"\bplain text\b|\bno formatting\b|\bwithout (any )?formatting\b|\bunformatted\b|\bbez formatowania\b"
          r"|\bzwykł\w* tekst\w*|\bczyst\w* tekst\w*|\bsam tekst\b")
_URL = re.compile(r"(?:https?://|www\.)[^\s<>()\"']+[^\s<>()\"'.,;:!?]")


def asked(request: str) -> set[str]:
    """The formats a request asks for in so many words ("with a table", "w punktach"), or "plain"."""
    low = (request or "").lower()
    if re.search(_PLAIN, low):
        return {"plain"}
    out = {f for f, rx in _ASK.items() if re.search(rx, low)}
    if re.search(_FORMATTED, low):
        out |= {"title", "headings", "lists", "bold"}
    return out


def allowance(base: list[dict], kind: str, request: str = "") -> dict:
    """What a draft of this kind may use: for each format, the writer's rate in their samples of
    the kind (all samples when none is of it), what is usual in such a text, and whether the
    request asks for it."""
    k = kind.lower()
    pool = [b for b in base if b["genre"].lower() == k] or base
    want = asked(request)
    formats = {}
    for f in FORMATS:
        shows = [b for b in pool if f not in INLINE or b["rich"]]
        words = sum(b["words"] for b in shows)
        used = sum(b[f] for b in shows)
        formats[f] = {
            "asked": f in want,
            "known": bool(shows),
            "share": used / len(shows) if (f == "title" and shows) else None,
            "rate": 1000 * used / words if words else 0.0,
            "used": used,
            "usual": USUAL.get(k, USUAL["other"]).get(f, (0, 0)),
        }
    urls = [_site(u) for u in _URL.findall(request or "")]
    return {"kind": kind, "plain": "plain" in want, "formats": formats, "urls": urls,
            "same_kind": any(b["genre"].lower() == k for b in base),
            "length": round(sum(b["words"] for b in pool) / len(pool)) if pool else 300}


def _site(url: str) -> str:
    return re.sub(r"^(https?://)?(www\.)?", "", url.lower()).rstrip("/")


def limit(a: dict, f: str, words: int) -> int | None:
    """How many of format `f` a draft of `words` words may have; None for as many as it needs."""
    if a["plain"]:
        return 0
    spec = a["formats"][f]
    if f == "links":
        return None if spec["asked"] else 0       # links are checked against the request's URLs
    if spec["asked"]:
        return None
    fixed, per_k = spec["usual"]
    usual = int(fixed + per_k * words / 1000)
    if f == "title":
        mine = 1 if spec["used"] else 0
    else:
        mine = max(1, round(2 * spec["rate"] * words / 1000)) if spec["used"] else 0
    return min(1, max(mine, usual)) if f == "title" else max(mine, usual)


def check(text: str, a: dict) -> dict:
    """The formatting a draft uses beyond its allowance (`over`), and what the request asked for
    that it lacks (`missing`). `excess` counts both."""
    feat = features(text)
    words = max(1, feat["words"])
    over, missing = [], []
    for f in FORMATS:
        if f == "links":
            stray = [u for u in feat["urls"] if _site(u) not in a["urls"]] if not a["plain"] else feat["urls"]
            if stray and not a["formats"]["links"]["asked"]:
                over.append({"format": f, "found": len(stray), "allowed": len(feat["urls"]) - len(stray), "urls": stray})
            continue
        cap = limit(a, f, words)
        if cap is not None and feat[f] > cap:
            over.append({"format": f, "found": feat[f], "allowed": cap})
        if a["formats"][f]["asked"] and not feat[f] and f in ("title", "headings", "lists", "table"):
            missing.append(f)
    excess = sum(o["found"] - o["allowed"] for o in over) + len(missing)
    return {"features": feat, "over": over, "missing": missing, "excess": excess}


def _plural(kind: str) -> str:
    k = kind.lower()
    return {"other": "texts", "writing": "pieces of writing"}.get(k, k + ("es" if k.endswith("s") else "s"))


def revision_notes(res: dict, name: str, kind: str) -> list[str]:
    notes = []
    if res["over"]:
        parts = []
        for o in res["over"]:
            if o["format"] == "links":
                parts.append("links the request doesn't give (" + ", ".join(o["urls"][:3]) + "): leave them out")
            elif o["allowed"] == 0:
                parts.append(f"{_count(o['format'], o['found'])} (none here)")
            else:
                parts.append(f"{_count(o['format'], o['found'])} (up to {o['allowed']} here)")
        notes.append(f"More formatting than {name} would give {_a(kind)} like this: " + "; ".join(parts)
                     + ". Turn it back into plain sentences and paragraphs; keep only what helps the reader.")
    for f in res["missing"]:
        notes.append(f"The request asks for {_ONE[f]}, and the text has none; add it.")
    return notes


def _a(kind: str) -> str:
    k = kind.lower()
    if k == "other":
        return "a text"
    return ("an " if k[:1] in "aeiou" else "a ") + k


def _habits(name: str, a: dict, kind: str) -> str:
    fm = a["formats"]
    whose = f"{name}'s {_plural(kind)}" if a["same_kind"] else f"{name}'s samples"
    used = []
    for f in ("title", "headings", "lists", "bold", "italics", "table"):
        if fm[f]["used"]:
            used.append(_MANY[f] if f != "title" else "titles")
    if used:
        return f"{whose} use " + ", ".join(used) + "."
    return f"{whose} are plain paragraphs, with no title, headings or lists."


def prompt_block(name: str, a: dict, kind: str) -> str:
    """What the model is told about formatting this draft."""
    if a["plain"]:
        return ("Formatting: the request asks for plain text, so none: paragraphs separated by one blank line, no "
                "title, headings, lists, bold, italics or other Markdown.")
    n = max(200, 50 * round(a["length"] / 50))
    may, never = [], []
    for f in ("title", "headings", "lists", "bold", "italics", "table"):
        cap = limit(a, f, n)
        if cap is None:
            may.append(f"{_MANY[f]} (the request asks for them)" if f != "title" else "a title (the request asks for one)")
        elif cap == 0:
            never.append(_MANY[f] if f != "title" else "title")
        elif f == "title":
            may.append("a title")
        else:
            may.append(f"up to {cap} {_MANY[f] if cap > 1 else _ONE[f][2:]} in about {n} words")
    links = ("links only to the addresses the request gives" if a["urls"] else "no links")
    what = kind.lower() if kind.lower() != "other" else "text"
    if may:
        allowed = (f"- For this {what}, it may have: " + ", ".join(may) + "; "
                   + ("not " + ", ".join(never) + "; " if never else "") + links + ".")
    else:
        allowed = f"- For this {what}: plain paragraphs only, no " + ", ".join(never) + "; " + links + "."
    return (
        f"Formatting: write it the way {name} would type it in a document editor such as Google Docs, written as "
        "Markdown, and only with what a person does there: # for a title, ## and ### for headings, **bold**, *italics*, "
        "'- ' or '1. ' at the start of a list item, | between table cells, [text](address) for a link. Nothing else: no "
        "horizontal rules, block quotes, code, footnotes, emoji or symbols. Each paragraph is one line; a blank line "
        "between paragraphs.\n"
        f"- {_habits(name, a, kind)}\n"
        f"{allowed}\n"
        "- Plain paragraphs are always right. Format where a person would, to help the reader find their way, never by "
        "reflex: no bold phrases sprinkled through paragraphs, no bold labels opening list items (\"**Cost:** ...\"), "
        "no headings over a short text, no list where the writer would write sentences."
    )
