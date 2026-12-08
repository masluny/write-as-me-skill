"""Shared pieces of the write -> score -> revise loop: how samples are read into paragraphs,
how a draft is checked against them, and the prompt blocks that describe the writer.

Ported from the write-as-me web app (server/writer.py), so the skill and the app write the same way.
"""
from __future__ import annotations

import re

from plain import plain

SAMPLE_WORDS_IN_PROMPT = 700


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-zÀ-ſ']+", text))


def clean(text: str) -> str:
    """Whitespace only: the writer's slips and quirks are the voice, so nothing else changes."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


_END = re.compile(r"[.!?…][\"')\]”’]*$")


_ITEM = re.compile(r"^([-*•–]\s|\d+[.)]\s|[a-z][.)]\s)")


def _is_heading(line: str) -> bool:
    """A title line, not prose: '# Essay', '1. The problem', 'Introduction'."""
    s = line.strip()
    if s.startswith("#") or re.fullmatch(r"\d+(\.\d+)*[.)]?", s):
        return True
    return len(s.split()) <= 8 and not re.search(r"[.!?:,;…\"'”’]$", s) and s[:1].isupper() | s[:1].isdigit()


def reflow(text: str) -> str:
    """Gives a pasted sample real paragraphs (blank lines between them), whatever it came as.

    The measurements split paragraphs on blank lines only, so a sample pasted from a PDF (a
    newline at every line end, nothing between paragraphs) read as one 2,000-word paragraph, and
    a paste with one paragraph per line as one block. Within each blank-line block: lines that
    run to a common width are a hard-wrapped paragraph, joined, with a paragraph ending at a short
    line or a sentence that stops well short of the width; lines far longer than any page are
    whole paragraphs each. Titles and list items always stand on their own."""
    out = []
    for block in re.split(r"\n\s*\n", text):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if len(lines) < 2:
            out += lines
            continue
        widths = sorted(len(l) for l in lines)
        width = widths[int(0.9 * (len(widths) - 1))]
        if width > 130:
            out += lines
            continue
        para: list[str] = []
        for i, line in enumerate(lines):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if _is_heading(line) or (_ITEM.match(line) and para):
                if para:
                    out.append(" ".join(para))
                    para = []
                if _is_heading(line):
                    out.append(line)
                    continue
            para.append(line)
            ends = (len(line) < 0.5 * width or (_END.search(line) and len(line) < 0.85 * width)
                    or not nxt or _is_heading(nxt) or _ITEM.match(nxt))
            if ends:
                out.append(" ".join(para))
                para = []
        if para:
            out.append(" ".join(para))
    return "\n\n".join(out)


def prose(text: str) -> str:
    """The sample's running prose, without titles and list items: what the measurements read."""
    return "\n\n".join(p for p in text.split("\n\n") if not _is_heading(p) and not _ITEM.match(p))


def _samples_block(samples: list[dict], budget_words: int) -> str:
    out, used = [], 0
    for s in samples:
        words = s["text"].split()
        take = words[:max(0, min(len(words), budget_words - used, SAMPLE_WORDS_IN_PROMPT))]
        if not take:
            break
        used += len(take)
        body = " ".join(take) if len(take) < len(words) else s["text"]
        out.append(f'<sample name="{s["name"]}" genre="{s["genre"]}">\n{body}\n</sample>')
    return "\n\n".join(out)


def _numbers(fp: dict) -> str:
    f = fp["features"]
    rows = [
        ("average sentence length", "mean_sentence_len", "words"),
        ("commas per sentence", "comma_per_sentence", ""),
        ("discourse markers (however, so, also, besides that…)", "discourse_marker_rate", "per 1,000 words"),
        ("paragraphs opening with a connective", "pct_para_initial_connective", "%"),
        ("first-person words", "first_person_rate", "per 1,000 words"),
        ("'I think' framing", "i_think_rate", "per 1,000 words"),
        ("hedges", "hedge_rate", "per 1,000 words"),
        ("intensifiers", "intensifier_rate", "per 1,000 words"),
        ("contractions", "contraction_rate", "per 1,000 words"),
        ("em dashes", "em_dash_rate", "per 1,000 words"),
    ]
    lines = [f"- {name}: about {f[k]['mean']:.1f} {unit}".rstrip() for name, k, unit in rows if k in f]
    sig = fp.get("signature_ngrams") or []
    if sig:
        lines.append("- phrases this writer reuses: " + ", ".join(f'"{g}"' for g in sig[:10]))
    return "\n".join(lines)


def for_genre(fp: dict, kind: str) -> dict:
    """The fingerprint as the writer writes this genre: each feature's mean from their samples of
    the same genre when there are any (an email is more personal than a report), the spread and
    everything else from all of them."""
    g = (fp.get("by_genre") or {}).get(kind.lower())
    if not g:
        return fp
    means = g["features"]
    return {**fp, "features": {k: {**v, "mean": means.get(k, v["mean"])} for k, v in fp["features"].items()}}


COPY_RUN = 8


def copied(text: str, samples: list[dict]) -> list[str]:
    """Runs of COPY_RUN or more words the draft takes word for word from a sample: habits should
    come through, sentences shouldn't. A run the writer repeats in their own samples is a habit
    (their stock conclusion, say) and passes. Returned as they read in the draft, longest first."""
    from collections import Counter
    norm = lambda t: re.findall(r"[a-z0-9']+", t.lower())
    count: Counter = Counter()
    for smp in samples:
        w = norm(smp["text"])
        count.update(tuple(w[i:i + COPY_RUN]) for i in range(len(w) - COPY_RUN + 1))
    seen = {g for g, c in count.items() if c == 1}
    spans = list(re.finditer(r"[A-Za-z0-9']+", text))
    words = [m.group().lower() for m in spans]
    runs, i = [], 0
    while i <= len(words) - COPY_RUN:
        if tuple(words[i:i + COPY_RUN]) in seen:
            j = i + COPY_RUN
            while j < len(words) and tuple(words[j - COPY_RUN + 1:j + 1]) in seen:
                j += 1
            runs.append(text[spans[i].start():spans[j - 1].end()])
            i = j
        else:
            i += 1
    return sorted(runs, key=len, reverse=True)


def pick_samples(samples: list[dict], kind: str, k: int = 2) -> list[dict]:
    same = [s for s in samples if s["genre"] == kind]
    rest = [s for s in samples if s["genre"] != kind]
    return (same + rest)[:k]


def _strip(text: str) -> str:
    """Drop a code fence or a 'Here is…' line the model sometimes wraps the draft in."""
    text = text.strip()
    m = re.fullmatch(r"```[a-z]*\n(.*?)\n```", text, re.S)
    if m:
        text = m.group(1).strip()
    first, _, rest = text.partition("\n")
    if re.match(r"(?i)^(here('s| is)|sure[,!])", first) and rest.strip():
        text = rest.strip()
    # Plain typed text only: no title, headings, Markdown or characters a keyboard doesn't type.
    return plain(clean(text))
