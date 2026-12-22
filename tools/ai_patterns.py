"""Common AI-writing patterns, measured against the writer's own samples.

Distilled from Wikipedia's "Signs of AI writing" field guide (the parts that apply to general
prose, not to Wikipedia editing). Each pattern is counted in the draft and in the writer's
samples: a pattern the writer uses is allowed at their rate (about double, at least once), one
they never use is allowed zero times. So "In conclusion" stays for a writer who ends essays that
way, and an em dash stays for one who uses them.

The point is a draft that reads like the writer, not like a language model's defaults; the list
is a style check, not proof of anything (the guide itself says so).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

W = r"(?:s|es|ed|d|ing)?"  # verb endings


@dataclass(frozen=True)
class Pattern:
    key: str            # what the prompt and the notes call it
    group: str          # which family it belongs to
    regex: re.Pattern
    slack: int = 0      # hits allowed even if the samples never do it


def _p(key: str, group: str, rx: str, slack: int = 0, flags: int = re.I) -> Pattern:
    return Pattern(key, group, re.compile(rx, flags), slack)


GROUPS = {
    "words": ("AI-favourite words", "use the plain word the writer would"),
    "puffery": ("Puffed-up significance", "say what happened, not how important it is"),
    "ing_tail": ("“…, highlighting X” endings", "end the sentence; make the point plainly or drop it"),
    "contrast": ("“Not X but Y” lines", "just say Y"),
    "triplets": ("Lists of three", "use the one or two things that matter"),
    "dashes": ("Em dashes", "use commas or full stops"),
    "filler": ("Signposting and filler", "cut it and get to the point"),
    "chatbot": ("Chatbot phrases", "write it as a person would, or cut it"),
    "closers": ("Summing-up closers", "end the way the writer ends"),
    "vague": ("Vague authorities", "name who, or leave it out"),
    "formatting": ("Formatting by reflex", "start the item with its words, unbolded, or write it as a sentence"),
}

PATTERNS: list[Pattern] = [
    # words (one pattern each, so a writer who uses "crucial" keeps it and loses nothing else)
    *[_p(label, "words", rf"\b{rx}\b") for label, rx in [
        ("delve", rf"delv{W}"), ("tapestry", r"tapestr(?:y|ies)"), ("testament", r"testament"), ("pivotal", r"pivotal"),
        ("underscore", rf"underscor{W}"), ("showcase", rf"showcas{W}"), ("meticulous", r"meticulous(?:ly)?"),
        ("intricate", r"intricate(?:ly)?|intricac(?:y|ies)"), ("interplay", r"interplay"), ("vibrant", r"vibrant"),
        ("bolster", rf"bolster{W}"), ("garner", rf"garner{W}"), ("foster", rf"foster{W}"), ("enhance", rf"enhanc{W}"),
        ("robust", r"robust"), ("crucial", r"crucial(?:ly)?"), ("multifaceted", r"multifaceted"), ("leverage", rf"leverag{W}"),
        ("seamless", r"seamless(?:ly)?"), ("nestled", r"nestled"), ("groundbreaking", r"groundbreaking"), ("renowned", r"renowned"),
        ("realm", r"realms?"), ("plethora", r"plethora"), ("paramount", r"paramount"), ("unwavering", r"unwavering"),
        ("ever-evolving", r"ever-(?:evolving|changing)"), ("commendable", r"commendable"), ("deep dive", r"deep dive"),
        ("align with", rf"align{W} with"), ("resonate with", rf"resonat{W} with"), ("valuable insights", r"valuable insights?"),
        ("boasts", r"boasts"), ("landscape", r"(?:evolving|digital|modern|changing|competitive|ever-changing) landscape|landscape of"),
        ("navigate the complexities", rf"navigat{W} the (?:complexit(?:y|ies)|challenges)"), ("embark on", r"embark(?:s|ed|ing)? on"),
    ]],
    # puffery
    _p("stands/serves as", "puffery", r"\b(?:stands?|serves?|serving|standing) as an?\b"),
    _p("is a testament to", "puffery", r"\b(?:is|was|are|stands as) a (?:true |powerful )?(?:testament|reminder) (?:to|of|that)\b"),
    _p("plays a key role", "puffery", r"\bplay(?:s|ed|ing)? an? (?:crucial|pivotal|vital|key|significant|important|central) role\b"),
    _p("reflects broader", "puffery", r"\breflect(?:s|ed|ing)? (?:a |the )?broader\b"),
    _p("setting the stage", "puffery", r"\b(?:setting|set|sets|paving|paved|paves) (?:the stage|the way)\b"),
    _p("marks a shift", "puffery", r"\bmark(?:s|ed|ing)? a (?:shift|turning point|new chapter|milestone)\b"),
    _p("lasting legacy", "puffery", r"\b(?:enduring|lasting|indelible) (?:legacy|mark|impact|impression)\b"),
    _p("deeply rooted", "puffery", r"\bdeeply rooted\b"),
    _p("rich heritage", "puffery", r"\brich (?:cultural )?(?:heritage|history|tradition)\b"),
    _p("in today's world", "puffery", r"\bin today's (?:fast-paced |digital |modern |ever-changing |rapidly changing )?(?:world|society|age)\b"),
    # comma + participle tacked on to comment on the sentence
    _p("…, highlighting", "ing_tail", r",\s(?:highlighting|underscoring|emphasi[sz]ing|ensuring|reflecting|symboli[sz]ing|"
       r"showcasing|fostering|cultivating|encompassing|enhancing|contributing to|solidifying|cementing|"
       r"demonstrating|illustrating|signaling|signalling|making it (?:a|an|the))\b"),
    # negative parallelism
    _p("not just X but Y", "contrast", r"\bnot (?:only|just|merely|simply)\b[^.!?]{0,80}?\bbut\b"),
    _p("it's not X, it's Y", "contrast", r"\b(?:it|this|that)(?:'s| is|’s) not (?:just |only |merely |about )?[^.!?,;]{1,50}[,;—–-] ?(?:it|this|that)(?:'s| is|’s)\b"),
    _p("isn't just", "contrast", r"\b(?:isn't|isn’t|aren't|doesn't|don't) (?:just|only|merely|simply)\b"),
    _p("no X, no Y, just Z", "contrast", r"\bno \w+(?: \w+)?, no \w+(?: \w+)?,? (?:just|only)\b"),
    _p("Y rather than X", "contrast", r"\brather than\b", slack=1),
    # rule of three: "a, b, and c" of short items
    _p("lists of three", "triplets", r"\b\w+(?: \w+)?, \w+(?: \w+)?,? and \w+(?: \w+)?\b", slack=1),
    # dashes
    _p("em dash", "dashes", r"—| – | -- ", flags=0),
    # signposting and filler
    _p("it's important to note", "filler", r"\bit(?:'s|’s| is) (?:important|worth|crucial|essential) (?:to (?:note|remember|mention|highlight)|noting|mentioning)\b"),
    _p("in this essay I will", "filler", r"\bin this (?:essay|article|report|post|piece),? (?:i|we) will\b"),
    _p("let's dive in", "filler", r"\blet(?:'s|’s| us) (?:dive|delve|explore|take a closer look)\b"),
    # chatbot leftovers
    _p("I hope this email finds you well", "chatbot", r"\bi hope (?:this|my) (?:email|message|letter) finds you well\b"),
    _p("I hope this helps", "chatbot", r"\bi hope this helps\b"),
    _p("feel free to", "chatbot", r"\b(?:please )?feel free to\b"),
    _p("don't hesitate to", "chatbot", r"\bdo(?:n't|n’t| not) hesitate to\b"),
    _p("if you have any questions", "chatbot", r"\bif you have any (?:further |other |more )?questions\b"),
    _p("Certainly!", "chatbot", r"^(?:certainly|absolutely|of course|great question)[!,.]", flags=re.I | re.M),
    _p("as an AI", "chatbot", r"\bas an ai\b|\bas a (?:large )?language model\b"),
    # summing-up closers and upbeat outlooks
    _p("In conclusion", "closers", r"^(?:in conclusion|in summary|to sum up|to summari[sz]e|overall|ultimately|all in all|in short)\b",
       flags=re.I | re.M),
    _p("despite these challenges", "closers", r"\bdespite (?:these|the|its|their) (?:challenges|obstacles|difficulties)\b"),
    _p("the future looks bright", "closers", r"\bthe future (?:looks|is) (?:bright|promising)\b|\bcontinues? to (?:evolve|thrive)\b"),
    # vague authorities
    _p("experts say", "vague", r"\b(?:experts|critics|observers|scholars|researchers) (?:say|argue|agree|believe|suggest|note|have noted)\b"),
    _p("studies show", "vague", r"\b(?:studies|research) (?:shows?|suggests?|has shown|indicates?)\b"),
    # Formatting (how much of it a text may have is typed.py's check; this is the AI habit)
    _p("bold labels on list items", "formatting", r"^[ \t]*(?:[-*]|\d+\.)[ \t]+\*\*[^*\n]+\*\*", flags=re.M),
]


def _texts(text: str) -> tuple[str, str]:
    """The text as typed (for the formatting patterns) and with the formatting off (for the rest)."""
    from typed import typed, unmark
    t = typed(text)
    return t, unmark(t)


def _words(text: str) -> int:
    return max(1, len(re.findall(r"[A-Za-z0-9'’]+", text)))


def baseline(samples: list[dict]) -> dict:
    """How often the writer does each pattern: hits and words over all their samples."""
    from typed import typed, unmark
    raw = "\n\n".join(s["text"] for s in samples)
    formatted = "\n\n".join(typed(s["text"]) for s in samples)
    flat = unmark(raw)
    return {"words": _words(flat),
            "hits": {p.key: len(p.regex.findall(formatted if p.group == "formatting" else flat)) for p in PATTERNS}}


def allowed(p: Pattern, base: dict, draft_words: int) -> int:
    used = base["hits"].get(p.key, 0)
    if not used:
        return p.slack
    expected = used * draft_words / base["words"]
    return max(1, round(2 * expected), p.slack)


def check(text: str, base: dict) -> dict:
    """The draft's patterns above the writer's rate, by family, with what was found."""
    formatted, flat = _texts(text)
    n = _words(flat)
    groups: dict[str, dict] = {}
    total = excess = 0
    expected = 0.0
    for p in PATTERNS:
        expected += base["hits"].get(p.key, 0) * n / base["words"]
        found = [m.group(0).strip().strip(",").strip()
                 for m in p.regex.finditer(formatted if p.group == "formatting" else flat)]
        if not found:
            continue
        total += len(found)
        over = len(found) - allowed(p, base, n)
        if over <= 0:
            continue
        excess += over
        g = groups.setdefault(p.group, {"group": p.group, "label": GROUPS[p.group][0], "fix": GROUPS[p.group][1], "over": 0, "found": []})
        g["over"] += over
        for f in found:
            f = f if len(f) <= 60 else f[:57] + "…"
            if f.lower() not in (x.lower() for x in g["found"]):
                g["found"].append(f)
    return {"total": total, "excess": excess, "expected": round(expected), "groups": sorted(groups.values(), key=lambda g: -g["over"])}


def writer_uses(base: dict) -> list[str]:
    """Patterns from the list the writer does use, so the prompt keeps them."""
    out = []
    for p in PATTERNS:
        if base["hits"].get(p.key, 0) and p.group not in ("triplets",) and p.key != "Y rather than X":
            out.append(p.key)
    return out


CHECKLIST = """Write like a person, not a language model. Things models overuse that people rarely write:
- inflated words: delve, pivotal, crucial, tapestry, testament, underscore, showcase, foster, enhance, robust, seamless, vibrant, intricate, multifaceted, leverage, realm, "landscape" for a field, "align with", "resonate with", "embark on"
- puffing up significance: "plays a crucial role", "stands as / serves as", "is a testament to", "reflects broader", "paves the way", "a lasting legacy", "in today's fast-paced world"; say what happened instead
- a comma plus an -ing clause that comments on the sentence ("…, highlighting the importance of…", "…, ensuring that…")
- "not just X but Y", "it's not X, it's Y", "no X, no Y, just Z"
- lists of three adjectives or phrases by reflex
- em dashes
- signposting: "it's important to note", "it's worth mentioning", "in this essay I will explore"
- chatbot lines: "I hope this email finds you well", "feel free to", "don't hesitate to", "if you have any questions"
- a last paragraph that sums everything up ("In conclusion", "Overall", "Ultimately") or an upbeat outlook ("despite these challenges", "the future looks bright")
- vague authorities: "experts say", "studies show"
- formatting by reflex: bold phrases sprinkled through paragraphs, bold labels opening list items ("**Speed:** ..."), headings over a short text, a list where a person would write sentences
- swapping in synonyms to avoid repeating a word; repeat the plain word like people do
Prefer plain verbs (is, has, use, try, help) and the concrete fact over the impressive-sounding one."""


def prompt_block(name: str, base: dict) -> str:
    keep = writer_uses(base)
    tail = (f"\n{name}'s own samples do use some of these, so keep them at their rate: "
            + ", ".join(f'"{k}"' for k in keep) + "." if keep else "")
    return CHECKLIST + tail


def revision_note(res: dict) -> str | None:
    """The fix request for the revision pass, or None when the draft is clean."""
    if not res["excess"]:
        return None
    parts = [f'{g["label"]} ({", ".join(chr(34) + f + chr(34) for f in g["found"][:4])}): {g["fix"]}' for g in res["groups"]]
    return "Common AI-writing patterns the writer doesn't use; rewrite those sentences: " + "; ".join(parts)


def table_note(res: dict) -> str | None:
    """The same, worded like the scorer's notes so the score table reads it back as a row."""
    if not res["excess"]:
        return None
    found = [f for g in res["groups"] for f in g["found"]][:5]
    return (f"AI patterns ({res['total']} vs the writer's ~{res['expected']} for this length) — "
            + "found " + ", ".join(f"“{f}”" for f in found))
