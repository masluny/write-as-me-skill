"""Keeps a draft the writer's own, not a collage of their samples.

Writers don't repeat themselves the way a model imitating them does. In a writer's samples a
spelling slip ("propably") or an odd line ("But can we fix it?") usually appears once: the next
essay has different slips. A model shown those samples reuses the same ones in every draft, and
several in one, which reads as a parody. So, measured against the writer's own samples:

- borrowed slips: a misspelling from the samples used again. Allowed only for a slip the writer
  makes in two or more samples (a real habit); one they made once is theirs, not a habit.
- borrowed phrases: four-word runs found in exactly one sample (runs found in two or more are
  habits, like "on the other hand"). Allowed at the rate the writer's own samples share such runs
  with each other, measured leaving each sample out in turn.
- impersonal "you": allowed at the writer's rate in samples of the same genre (`for_kind`); with
  none, not checked, since an email or a product page speaks to its reader as "you" whatever the
  writer's essays do.

`personal(request)` says when a draft is about the writer themself, so the scorer stops reading
first-person words as overdone (an essay "about how I study" needs "I").

The word lists only serve to tell a misspelling from a word: a token near a dictionary word but not
one itself. `words.txt.gz` is Webster's Second International (1934, public domain); on its own it
took "arguably", "nonviolent", "became" or "cellphone" for slips, so a journalist who never
misspells read as making 3-7 slips per 1,000 words and was asked to invent them. `words_modern.txt.gz`
adds the 160,000 words of pyspellchecker's English frequency list (MIT licence, Tyler Barrus;
`spellchecker/resources/en.json.gz` of pyspellchecker 0.9.0), which has today's words and none of
the common misspellings (becuase, alot, recieve, seperate). A slip must also sit one letter from a
common word (or two from a very common one): "poeple" is "people", while "clade" or "anthropocene"
are rare words, not slips. Interjections and stretched words ("haha", "sooo"), closed compounds
("timespan"), British spellings ("manoeuvres") and words with accents or capitals inside
("communiqué", "iPhone") aren't slips either. On the real-author benchmark this took journalists from
5.9 "slips" per 1,000 words to under 1 while keeping the writers' real ones.

A writer whose samples show (almost) no slips spells correctly: the prompt says not to add any.
"""
from __future__ import annotations

import gzip
import re
import statistics
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

N = 4                   # phrase length, in words
CLEAN_PER_1000 = 1.0    # below this many slips per 1,000 words in the samples, the writer spells correctly
COMMON_1 = 2000         # a one-letter slip is of a word at least this frequent in the modern list...
COMMON_2 = 5000         # ...a two-letter slip of a word at least this frequent

# Words newer than the 1934 dictionary, so not taken for slips.
# Irregular verb forms: the 1934 word list has the bare verbs but not all their forms, so "paid" read
# as a misspelling of "pain" and blocked every pass of a draft about invoices (copywriting test).
IRREGULAR = set("""paid laid said bought brought caught taught thought fought sought built sent spent lent bent
meant dealt felt kept slept swept wept left lost burnt learnt spelt dreamt knelt leapt crept held told sold
found ground wound stood understood shot got forgot met led fed bled fled read heard made had did done gone
went came become began begun ran run sang sung rang rung drank drunk swam swum gave given took taken shook
shaken woke woken broke broken spoke spoken chose chosen froze frozen stole stolen wrote written rode ridden
drove driven rose risen ate eaten fell fallen saw seen knew known grew grown threw thrown flew flown drew drawn
wore worn tore torn swore sworn bore born hid hidden bit bitten forgave forgiven forbade forbidden lay lain sat
set let put cut hit hurt shut cost quit split spread bet bid cast upset struck stuck stung strung swung hung
clung flung slung dug spun won shone overpaid underpaid prepaid repaid unpaid""".split())

MODERN = set("""
internet online offline email emails website websites smartphone smartphones laptop laptops app apps
software hardware download downloads upload uploads video videos youtube instagram tiktok facebook
google wifi computer computers selfie selfies gaming gamer gamers podcast podcasts blog blogs vlog
covid pandemic lockdown homeschooling teenager teenagers multitasking screenshot screenshots
anymore addictive coordination carpool carpooling cyberbullying influencer influencers streaming
""".split())

_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
_APOS = str.maketrans({"’": "'", "‘": "'"})


@lru_cache(maxsize=1)
def _freq() -> dict[str, int]:
    """The modern list: word -> frequency."""
    out = {}
    with gzip.open(Path(__file__).with_name("words_modern.txt.gz"), "rt") as f:
        for line in f:
            w, _, c = line.partition(" ")
            out[w] = int(c or 0)
    return out


@lru_cache(maxsize=1)
def _dict() -> frozenset:
    with gzip.open(Path(__file__).with_name("words.txt.gz"), "rt") as f:
        old = {w.strip() for w in f}
    return frozenset(old) | frozenset(_freq()) | MODERN | IRREGULAR


def _common(w: str, at_least: int) -> bool:
    return _freq().get(w, 0) >= at_least or w in MODERN or w in IRREGULAR


# Informal writing, not misspellings: laughter, interjections, chat shorthand.
INFORMAL = set("""lol lmao lmfao rofl omg omfg btw idk tbh imo imho fyi smh wtf jk ikr nvm brb ttyl gonna wanna gotta
kinda sorta dunno lemme gimme gotcha ya yeah yep yup nope nah meh ugh hmm mhm uhh umm erm yay woohoo aww eww ooh ahh
whoa wow hey hiya ok okay cuz coz cos tho thru alright""".split())
_LAUGH = re.compile(r"(?:ha|he|hi|ho|ah|eh|oh|uh|hm|mm|la|xo)+h?")


SUFFIXES = [("ies", "y"), ("ier", "y"), ("iest", "y"), ("ied", "y"), ("es", ""), ("s", ""), ("ed", ""), ("ed", "e"),
            ("d", ""), ("ing", ""), ("ing", "e"), ("ly", ""), ("ily", "y"), ("er", ""), ("r", ""), ("est", ""), ("st", ""),
            ("ness", ""), ("ment", ""), ("ments", "")]


def is_word(w: str) -> bool:
    """`w` (lowercase) is an English word, inflected or not, British or American."""
    d = _dict()
    if w in d or len(w) <= 3:
        return True
    if "'" in w:  # don't, it's, writer's
        return is_word(w.split("'")[0]) if len(w.split("'")[0]) > 3 else True
    for suf, rep in SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 2:
            base = w[: -len(suf)] + rep
            if suf == "s" and base in VES:
                continue  # "lifes", "wifes": the plural is -ves
            if suf == "es" and not re.search(r"(s|x|z|ch|sh|o)$", base):
                continue  # "lifes" isn't "lif" + es
            if base in d:
                return True
            if suf in ("ed", "ing", "er", "est") and len(base) > 3 and base[-1] == base[-2] and base[:-1] in d:
                return True  # banned, running, bigger
    for a, b in (("is", "iz"), ("ys", "yz"), ("our", "or"), ("tre", "ter"), ("ence", "ense"), ("ogue", "og"), ("ise", "ice"),
                 ("oeuvre", "euver"), ("ae", "e"), ("oe", "e")):
        if a in w and w.replace(a, b) in d:
            return True  # practised, colour, centre, defence, catalogue, manoeuvre, palaeontology
    return False


VES = {"life", "wife", "knife", "leaf", "loaf", "half", "calf", "wolf", "shelf", "self", "elf", "thief", "sheaf"}


def compound(w: str) -> bool:
    """Two words written as one, each of three letters or more: "timespan", "newswire"."""
    f = _freq()
    return any(w[:i] in f and w[i:] in f for i in range(3, len(w) - 2))


_L = "abcdefghijklmnopqrstuvwxyz"


def _edits(w: str) -> set[str]:
    sp = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    return ({a + b[1:] for a, b in sp if b} | {a + b[1] + b[0] + b[2:] for a, b in sp if len(b) > 1}
            | {a + c + b[1:] for a, b in sp if b for c in _L} | {a + c + b for a, b in sp for c in _L})


def informal(w: str) -> bool:
    """Laughter, an interjection or chat shorthand ("hahaha", "lol"), or a word stretched for
    effect ("sooo", "pleaseee")."""
    if w in INFORMAL or _LAUGH.fullmatch(w):
        return True
    if re.search(r"(.)\1\1", w):
        once, twice = re.sub(r"(.)\1+", r"\1", w), re.sub(r"(.)\1\1+", r"\1\1", w)
        return is_word(once) or is_word(twice) or once in INFORMAL
    return False


@lru_cache(maxsize=20000)
def is_slip(w: str) -> bool:
    """A misspelling: not a word, but one letter away from a common word, or two from a very common
    one. A rare word ("clade", "corvids") is far from every common one."""
    if len(w) < 4 or "'" in w or not w.isascii() or is_word(w) or informal(w):
        return False
    e1 = _edits(w)
    if any(_common(x, COMMON_1) for x in e1):
        return True
    if compound(w):  # checked after: "propably" splits into "prop" + "ably" but is one letter from "probably"
        return False
    return len(w) >= 6 and any(_common(y, COMMON_2) for x in e1 for y in _edits(x))


def slips(text: str) -> list[str]:
    """The misspelled words in `text`, lowercase, in order. Words with a capital anywhere are skipped
    (names, "iPhone"), and so are words with accents (a foreign word, or "communiqué")."""
    return [m.group() for m in _WORD.finditer(text.translate(_APOS)) if m.group().islower() and is_slip(m.group())]


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower().translate(_APOS))


def _runs(text: str, grams: set[tuple]) -> list[str]:
    """The stretches of `text` made of the n-grams in `grams`, as they read in it, longest first."""
    spans = list(re.finditer(r"[A-Za-z0-9'’]+", text))
    words = [m.group().lower().translate(_APOS) for m in spans]
    runs, i = [], 0
    while i <= len(words) - N:
        if tuple(words[i:i + N]) in grams:
            j = i + N
            while j < len(words) and tuple(words[j - N + 1:j + 1]) in grams:
                j += 1
            runs.append(text[spans[i].start():spans[j - 1].end()])
            i = j
        else:
            i += 1
    return sorted(runs, key=len, reverse=True)


_COMMON = set("""the a an of to in on for and or is are was were it that this with as at by from be will would can
has have had i we you my our your me us they their there think believe so because all one some them most more
lot much many very what not do does but if then than just also these those which who people""".split())


def _distinctive(run: str) -> tuple:
    """Sort key: runs with more uncommon words, then longer ones, first."""
    w = _words(run)
    return (-sum(1 for x in w if x not in _COMMON), -len(w))


def _you_rate(text: str) -> float:
    w = _words(text)
    return 1000 * sum(1 for x in w if x in ("you", "your", "yours", "yourself", "you're", "you've", "you'll")) / max(1, len(w))


def baseline(samples: list[dict]) -> dict:
    """What the samples allow: their slips (and in how many samples each appears), their
    four-word runs (and in how many samples), and the rates the writer reuses phrases between
    their own samples, makes slips and says "you"."""
    texts = [s["text"] for s in samples]
    slip_docs: dict[str, set] = defaultdict(set)
    gram_docs: Counter = Counter()
    grams_of = []
    words = 0
    for i, t in enumerate(texts):
        for s in slips(t):
            slip_docs[s].add(i)
        w = _words(t)
        words += len(w)
        g = {tuple(w[j:j + N]) for j in range(len(w) - N + 1)}
        grams_of.append((g, len(w)))
        gram_docs.update(g)
    # Leave each sample out: how many runs does it share with exactly one other sample?
    shared = []
    for t, (g, n) in zip(texts, grams_of):
        if n < 80:
            continue
        once_elsewhere = {x for x in g if gram_docs[x] - 1 == 1}
        shared.append(1000 * len(_runs(t, once_elsewhere)) / n)
    you = [_you_rate(t) for t in texts if len(_words(t)) >= 80]
    n_slips = sum(len(v) for v in slip_docs.values())
    return {
        "words": words,
        "slip_docs": {k: len(v) for k, v in slip_docs.items()},
        "single_grams": {x for x, c in gram_docs.items() if c == 1},
        "shared_rate": statistics.mean(shared) if shared else 5.0,
        "you_mean": statistics.mean(you) if you else 0.0,
        "you_sd": statistics.stdev(you) if len(you) > 1 else 0.0,
        "slip_rate": 1000 * n_slips / words if words else 0.0,
        "kinds": slip_kinds(list(slip_docs)),
    }


def slip_kinds(found: list[str]) -> list[str]:
    """What kind of slips these are, for the prompt: described, not quoted, so a draft makes new
    ones of the same kinds instead of reusing these."""
    kinds: Counter = Counter()
    for w in found:
        fix = next((x for x in sorted(_edits(w)) if is_word(x) and x not in MODERN), None)
        if fix is None:
            kinds["a word misspelled the way it sounds"] += 1
        elif len(fix) > len(w):
            i = next((k for k in range(len(w)) if w[k] != fix[k]), len(w))
            doubled = i > 0 and fix[i] == fix[i - 1] or i + 1 < len(fix) and fix[i] == fix[i + 1]
            kinds["one consonant where English doubles it" if doubled else "a missing letter"] += 1
        elif len(fix) < len(w):
            kinds["an extra letter"] += 1
        elif sorted(fix) == sorted(w):
            kinds["two letters swapped"] += 1
        else:
            i = next(k for k in range(len(w)) if w[k] != fix[k])
            kinds["the wrong vowel" if w[i] in "aeiou" and fix[i] in "aeiou" else "a letter that sounds alike swapped in"] += 1
    return [k for k, _ in kinds.most_common()]


def check(text: str, base: dict) -> dict:
    n = max(1, len(_words(text)))
    found = slips(text)
    borrowed = [s for s in dict.fromkeys(found) if base["slip_docs"].get(s, 0) == 1]
    fresh = [s for s in found if s not in base["slip_docs"]]
    runs = sorted(_runs(text, base["single_grams"]), key=_distinctive)
    allowed = max(1, round(1.5 * base["shared_rate"] * n / 1000))
    you = _you_rate(text)
    you_ok = max(base["you_mean"] + 2 * base["you_sd"], 6.0)
    # one is always let through: a name typed in lowercase or a rare word can read as a slip
    slips_ok = max(1, round(2 * base["slip_rate"] * n / 1000))
    return {
        "borrowed_slips": borrowed,
        "fresh_slips": fresh,
        "slips_ok": slips_ok,
        "slips_over": max(0, len(fresh) - slips_ok),
        "phrases": runs,
        "phrases_allowed": allowed,
        "phrases_over": max(0, len(runs) - allowed),
        "you": round(you, 1), "you_ok": round(you_ok, 1),
        "you_over": not base.get("you_free") and you > you_ok and you - you_ok >= 4,
        "you_mean": round(base["you_mean"], 1),
    }


def excess(res: dict) -> int:
    """How far over: each borrowed slip, each borrowed phrase past the allowance, and too much "you"."""
    return len(res["borrowed_slips"]) + res["phrases_over"] + int(res["you_over"]) + res["slips_over"]


def revision_notes(res: dict, name: str) -> list[str]:
    out = []
    if res["borrowed_slips"]:
        out.append(f"Misspellings copied from {name}'s samples, where each appears only once ("
                   + ", ".join(f'"{s}"' for s in res["borrowed_slips"]) + f"): spell those words right. {name} "
                   "makes different slips each time, so if you keep any slips, make new ones of your own.")
    if res["slips_over"]:
        out.append(f"Too many spelling slips ({len(res['fresh_slips'])} vs about {res['slips_ok']} at {name}'s rate): keep one "
                   "or two and spell the rest right: " + ", ".join(f'"{s}"' for s in res["fresh_slips"]) + ".")
    if res["phrases_over"]:
        out.append(f"Lines lifted from {name}'s samples ({len(res['phrases'])} vs the ~{res['phrases_allowed']} {name} "
                   "repeats between their own texts): " + " | ".join(f'"{r}"' for r in res["phrases"][:5])
                   + ". Say these in new words; keep only their usual connectors.")
    if res["you_over"]:
        out.append(f"Too much impersonal 'you' ({res['you']:.0f} vs ~{res['you_mean']:.0f} per 1,000 words in {name}'s "
                   f"writing): say 'I', 'people' or 'students' as {name} does.")
    return out


def _short(run: str, n: int = 60) -> str:
    return run if len(run) <= n else run[:n].rsplit(" ", 1)[0] + "…"


def table_notes(res: dict) -> list[str]:
    """Worded like the scorer's notes, so the score table reads each back as a row."""
    out = []
    if res["borrowed_slips"]:
        out.append(f"Slips copied from the samples ({len(res['borrowed_slips'])} vs ~0) — "
                   + ", ".join(f"“{s}”" for s in res["borrowed_slips"][:5]))
    if res["slips_over"]:
        out.append(f"Spelling slips ({len(res['fresh_slips'])} vs ~{res['slips_ok']}) — too many at once; keep one or two")
    if res["phrases_over"]:
        out.append(f"Lines lifted from the samples ({len(res['phrases'])} vs ~{res['phrases_allowed']}) — "
                   + ", ".join(f"“{_short(r)}”" for r in res["phrases"][:3]))
    if res["you_over"]:
        out.append(f"Impersonal “you” ({res['you']:.0f} vs ~{res['you_mean']:.0f}/1000) — say I or people")
    return out


def for_kind(base: dict, samples: list[dict], kind: str) -> dict:
    """The baseline for a draft of this kind: "you" is allowed at the writer's rate in samples of
    the same genre; without one long enough to measure, "you" isn't checked (`you_free`)."""
    known = any(s["genre"] == kind for s in samples)
    you = [_you_rate(s["text"]) for s in samples if s["genre"] == kind and len(_words(s["text"])) >= 80]
    if not you:
        return {**base, "you_free": True, "kind_known": known}
    return {**base, "you_mean": statistics.mean(you), "you_sd": statistics.stdev(you) if len(you) > 1 else 0.0,
            "kind_known": True}


def prompt_block(name: str, base: dict) -> str:
    rate = base["slip_rate"]
    kinds = base["kinds"][:4]
    habit = [s for s, c in base["slip_docs"].items() if c >= 2]
    if rate < CLEAN_PER_1000 or len(base["slip_docs"]) < 2:
        slip_lines = f"- {name} spells correctly: don't add misspellings.\n"
    else:
        every = f"about {round(rate * 0.3)} per 300 words" if rate * 0.3 >= 1 else f"about one every {round(1000 / rate, -2):.0f} words"
        slip_lines = (f"- Make your own slips at their rate: {every}"
                      + (f", of these kinds: {'; '.join(kinds)}" if kinds else "")
                      + ". Pick ordinary words to misspell, one slip per sentence at most, and don't stack them.\n"
                      + (f"- Slips they do repeat, which may stay: {', '.join(habit)}.\n" if habit else ""))
    return (
        f"{name} doesn't repeat themself. In their samples nearly every spelling slip and every unusual line appears "
        "once; the next text has different ones. So:\n"
        "- Never reuse a misspelling or an unusual sentence from the samples or the style guide's quotes, however "
        "characteristic it looks. Those are examples of the kind of thing they do, not text to put back.\n"
        + slip_lines
        # A sample of this kind (or no kind given) shows its structure and ending; without one they'd be another genre's.
        + ("- Keep their structure and connectors (those are their habits), but write every sentence new.\n"
           if base.get("kind_known", True) else "- Keep the way they build sentences, but write every sentence new.\n")
        + ("- Write from their point of view: 'I' for their own experience, and 'you' where this kind of text speaks to "
           "its reader.\n" if base.get("you_free") else
           "- Write from their point of view: 'I' for their own experience; generic 'you' only as often as they use it.\n")
        + ("- End the way their samples end, without a moral for everyone or a neat summary of three points."
           if base.get("kind_known", True) else "- End without a moral for everyone or a neat summary of three points.")
    )


_PERSONAL = re.compile(r"\b(I|I'm|I've|I'd|me|my|mine|myself)\b", re.I)


def personal(request: str) -> bool:
    """The request is about the writer: "…how I study", "my landlord"."""
    return bool(_PERSONAL.search(request.translate(_APOS)))
