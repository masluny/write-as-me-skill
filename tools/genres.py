"""What in a profile is the person, and what is the genre they happened to write in.

People paste what they have (school essays, work emails) and then ask for any kind of text. Measured
across all their samples, the habits of one genre turn into rules for every other: an essay opener
("These days...") starts a product page, and the rare "you" of their essays makes a revision swap an
email reader's "you" for "the user". So for a draft of kind K (the kind picked next to the request):

- samples of kind K, when there are any, set the genre's habits: openings and closings, how the text
  speaks to its reader, how formal it is, set phrases, paragraphing;
- all the samples set what stays with a person in any genre: spelling and slips, word choice,
  sentence length and rhythm, punctuation.

Without a sample of kind K the genre's habits aren't known, so they aren't scored or pushed at all,
and the rest is scored with more slack.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

# Features that move with the genre more than with the person (an email has more "I", "you" and
# contractions than a report; an essay opens paragraphs with "Firstly"): measured only on samples of
# the same genre.
GENRE_FEATURES = {
    "first_person_rate", "i_think_rate", "contraction_rate", "hedge_rate",
    "discourse_marker_rate", "pct_para_initial_connective", "pct_sent_start_so_also_and",
    "mean_paragraph_sentences", "signature_ngram_rate",
    # sentence length too: a journalist's posts run a third the length of their articles' sentences,
    # and pushing the article's rhythm onto them was most of what revisions did (benchmark, 2026-11-22)
    "mean_sentence_len", "std_sentence_len", "pct_long_sentences", "comma_per_sentence",
}
# Without a sample of the genre the person's other features are known less well for it.
WIDEN = 1.5


def same(samples: list[dict], kind: str) -> list[dict]:
    return [s for s in samples if s["genre"] == kind]


def _norm(text: str) -> str:
    return " " + " ".join(re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))) + " "


def phrases(sig: list[str], samples: list[dict], kind: str) -> list[str]:
    """The writer's recurring phrases that belong in this genre: found in a sample of it or, when
    there is none, in samples of two or more genres (a habit of the person, not of one genre)."""
    texts = [(s["genre"], _norm(s["text"])) for s in samples]
    has_kind = any(g == kind for g, _ in texts)
    keep = []
    for p in sig:
        where = {g for g, t in texts if f" {p} " in t}
        if (kind in where) if has_kind else len(where) >= 2:
            keep.append(p)
    return keep


def _first_words(text: str, n: int = 2) -> str | None:
    for line in text.split("\n"):
        if re.match(r"\s*(#|\||[-*•]\s|\d+[.)]\s)", line):
            continue  # a heading, a table row or a list item isn't how the text opens either
        w = re.findall(r"[A-Za-z']+", line)
        if len(w) >= 4:  # a title or a lone greeting line isn't how the text opens
            return " ".join(w[:n]).lower()
    return None


def openers(samples: list[dict], kind: str) -> list[tuple[str, str]]:
    """How the writer opens texts of another genre when it's a habit there (two or more samples
    of that genre open the same way) and no sample of this genre opens like that.
    Returned as (opening, genre)."""
    by: dict[str, Counter] = defaultdict(Counter)
    for s in samples:
        w = _first_words(s["text"])
        if w:
            by[s["genre"]][w] += 1
    mine = set(by.get(kind, {}))
    out = []
    for genre, c in sorted(by.items()):
        if genre == kind:
            continue
        out += [(w, genre) for w, k in c.most_common() if k >= 2 and w not in mine]
    return out


def fingerprint(fp: dict, samples: list[dict], kind: str) -> dict:
    """The fingerprint a draft of this kind is scored against (after `writer.for_genre` has put
    in this genre's means). The recurring phrases are cut to those of this genre; without a sample
    of it, the genre's features are dropped and the rest get more slack."""
    import stylometry  # from the write-as-me tools, on the path once writer.py is imported

    sig = phrases(fp.get("signature_ngrams") or [], samples, kind)
    feats = dict(fp["features"])
    mine = same(samples, kind)
    if mine:
        if "signature_ngram_rate" in feats and sig != fp.get("signature_ngrams"):
            rates = [stylometry.features(s["text"], sig)["signature_ngram_rate"] for s in mine]
            feats["signature_ngram_rate"] = {**feats["signature_ngram_rate"], "mean": sum(rates) / len(rates)}
    else:
        feats = {k: v if k.startswith("fw_") else {**v, "std": v["std"] * WIDEN}
                 for k, v in feats.items() if k not in GENRE_FEATURES}
    return {**fp, "features": feats, "signature_ngrams": sig}


def _a(kind: str) -> str:
    k = kind.lower()
    return "a text of this kind" if k == "other" else ("an " if k[0] in "aeiou" else "a ") + k


def _plural(kind: str) -> str:
    k = kind.lower()
    return "other texts" if k == "other" else k + "s"


def prompt_block(name: str, samples: list[dict], kind: str, has_style: bool) -> str:
    """What the prompt says about the genre; empty when every sample is of this kind."""
    k = kind.lower()
    mine = same(samples, kind)
    if len(mine) == len(samples):
        return ""
    others = sorted({s["genre"] for s in samples if s["genre"] != kind})
    others_txt = ", ".join(_plural(g) for g in others)
    guide = (f" The style guide covers all their genres: take its advice on structure, openings and closings only "
             f"where it is about {_plural(kind)}." if has_style else "")
    if mine:
        return (f"Genre: {len(mine)} of {name}'s samples {'is ' + _a(kind) if len(mine) == 1 else 'are ' + _plural(kind)}. Those show how they write one: take the openings and closings, "
                f"how it speaks to its reader, its formality and set phrases from them. Their other samples ({others_txt}) "
                f"show their spelling, words and sentences, not how {_a(kind)} goes." + guide)
    op = openers(samples, kind)
    return (f"Genre: none of {name}'s samples is {_a(kind)}; they are {others_txt}. From them take what stays with a person "
            "in every genre: spelling and slips, word choice, sentence length and rhythm, punctuation, how plainly they "
            f"put things. Leave what belongs to those genres: their openings and closings, set phrases, structure and "
            f"how they address the reader. Write {'it' if k == 'other' else 'this ' + k} the way {name} would." + guide
            + (" Don't open the way their " + "; ".join(f"{_plural(g)} do (\"{w.capitalize()}...\")" for w, g in op) + "."
               if op else ""))
