"""A draft as plain typed text: what someone writes on an ordinary keyboard, nothing more.

Models hand back text with things a person typing never produces: a title in Markdown bold, an
email's "Subject:" line, section headings, bullet markers, curly quotes, long dashes, a one-
character ellipsis, non-breaking or zero-width spaces and other invisible characters. Every draft
goes through `plain` before it is scored, shown or copied, so what the user gets is paragraphs of
ordinary characters separated by blank lines.

Letters stay as they are (é, ą and the like are typed on a keyboard too); punctuation, spaces and
symbols become their keyboard forms or go.
"""
from __future__ import annotations

import re
import unicodedata

# Punctuation and symbols with a keyboard form.
_KEYS = {
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'", "ʼ": "'", "´": "'", "`": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"', "«": '"', "»": '"',
    "‹": "'", "›": "'",
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "−": "-", "⁃": "-",
    "—": " - ", "―": " - ",
    "…": "...",
    "•": "-", "·": "-", "‣": "-", "▪": "-", "●": "-", "∙": "-",
    "×": "x", "→": "->", "←": "<-", "↔": "<->", "⇒": "=>",
    "≈": "~", "≤": "<=", "≥": ">=", "≠": "!=",
}
_KEEP = set("\n")


def _char(ch: str) -> str:
    if ch in _KEYS:
        return _KEYS[ch]
    if ch == "\t":
        return " "
    if " " <= ch <= "~" or ch in _KEEP:
        return ch
    cat = unicodedata.category(ch)
    if cat == "Zs":                     # no-break, thin, em... spaces
        return " "
    if cat in ("Cc", "Cf", "Co", "Cn", "Cs", "Zl", "Zp", "Mn", "Me", "Sk"):
        return ""                       # invisible marks, controls, stray accents
    if cat[0] == "L" or cat == "Nd" or cat == "Sc":
        return ch                       # letters, digits and currency signs are typed as they are
    return ""                           # emoji, arrows without a mapping, decorative symbols


_TITLE = re.compile(r"^(#{1,6}\s+.*|\*\*[^*]+\*\*|__[^_]+__|subject\s*:.*|title\s*:.*)$", re.I)
_LIST = re.compile(r"^\s*([-*+]|\d+[.)])\s+")


_GREETING = re.compile(r"^(dear|hi|hello|hey|good (morning|afternoon|evening)|to whom)\b", re.I)
_CLOSING = re.compile(r"^(sincerely|regards|best|kind regards|warm regards|thanks|thank you|cheers|yours|all the best|see you)\b", re.I)


def _marked(par: str) -> bool:
    """A title in so many words: '# Intro', '**Title**', '1. What we did', 'Subject: ...'."""
    s = par.strip()
    return "\n" not in s and bool(_TITLE.match(s) or re.fullmatch(r"\d+(\.\d+)*[.)]?\s+[^.!?]{1,60}", s))


def _short(par: str) -> bool:
    """A short unpunctuated line, as a plain title is ('Next steps'). A greeting ('Dear Sir') and
    a sign-off ('Sincerely', 'Alex') look the same and are not titles."""
    s = par.strip()
    return ("\n" not in s and len(s.split()) <= 10 and not re.search(r"[.!?:;,\"')]$", s)
            and not _GREETING.match(s) and not _CLOSING.match(s))


def _headings(pars: list[str]) -> set[int]:
    """Which paragraphs are titles: marked ones, and short lines standing over prose, alone or in
    a run ('Report on our sprint' / 'Overview' / the first paragraph)."""
    out = {i for i, p in enumerate(pars) if _marked(p)}
    i = 0
    while i < len(pars):
        j = i
        while j < len(pars) and (j in out or _short(pars[j])):
            j += 1
        if j > i and j < len(pars) and len(pars[j].split()) >= 8:
            out.update(range(i, j))
        i = j + 1 if j == i else j
    return out


def plain(text: str) -> str:
    """`text` as plain keyboard text: no Markdown, titles, headings or list markers, only keyboard
    characters, single spaces, and one blank line between paragraphs."""
    text = unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n"))
    # The decomposed accents NFKC leaves on Latin letters are composed by NFC.
    text = unicodedata.normalize("NFC", "".join(_char(c) for c in text))
    pars = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out = []
    # Titles and headings are the document's furniture, not its writing. The last paragraph is
    # never one (an email's signature, "Alex", stands alone like a title does).
    titles = _headings(pars) - {len(pars) - 1}
    for i, par in enumerate(pars):
        if i in titles:
            continue
        lines = []
        rows = par.split("\n")
        # A heading on the line straight above its text ("1. How it is going" / "Firstly, ...").
        while len(rows) > 1 and (_marked(rows[0]) or _short(rows[0])) and len(rows[1].split()) >= 8:
            rows = rows[1:]
        # A list the model wrote without markers: two or more lowercase lines, none with a stop.
        unmarked = (len(rows) > 1 and sum(r.strip()[:1].islower() for r in rows) >= 2
                    and not any(re.search(r"[.!?:;,]$", r.strip()) for r in rows))
        for line in rows:
            # A list item is said as a sentence of its own: capital first, a stop at the end.
            bare = unmarked and line.strip()[:1].islower()
            if _LIST.match(line) or bare:
                line = _LIST.sub("", line).strip()
                line = line[:1].upper() + line[1:]
                if line and not re.search(r"[.!?:;]$", line):
                    line += "."
            line = re.sub(r"^#{1,6}\s+", "", line)
            # A numbered heading run into the text when the line breaks got lost:
            # "... in a few points. 1. How it is going Firstly, I think ..." loses "1. How it is going".
            line = re.sub(r"(?<=[.!?:] )\d{1,2}[.)] [A-Z][A-Za-z' ]{2,60}? (?=[A-Z][a-z]+, )", "", line)
            line = re.sub(r"(\*\*|__)(.+?)\1", r"\2", line)
            line = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"\1", line)
            line = re.sub(r"[ ]{2,}", " ", line).strip()
            line = re.sub(r" +([,.;:!?])", r"\1", line)
            if line:
                lines.append(line)
        if lines:
            out.append("\n".join(lines))
    return "\n\n".join(out)
