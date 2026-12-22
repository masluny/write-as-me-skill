#!/usr/bin/env python3
"""Write a text in the writer's voice: write -> score -> revise, with the model you choose.

    python3 write.py "Email to my landlord: the heating has not worked since Monday"
    python3 write.py "Essay on remote work" --kind Essay --engine grok:grok-4.7
    python3 write.py "Report on our first sprint" --engine codex:gpt-6.2-sol --effort high --out report.txt
    python3 write.py --change "make it shorter" --base draft.txt --kind Email

The engine (see engines.py) writes; this script scores every pass against the writer's profile,
sends the scorer's notes back for a rewrite, and keeps the best pass: at most --passes passes,
stopping as soon as one reaches the writer's target or two in a row don't improve. The best text
goes to stdout (and to --out); progress and the final score go to stderr.

Run it from a skill folder (scripts/write.py) or point --skill-dir at one. The skill's
assets/config.json gives the defaults (engine, effort, passes); flags override them.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ai_patterns  # noqa: E402
import engines  # noqa: E402
import genres  # noqa: E402
import kit  # noqa: E402
import score as scorer  # noqa: E402
import typed  # noqa: E402
import voice_checks  # noqa: E402
from plain import plain  # noqa: E402

KIND_WORDS = [
    ("Email", r"\b(e-?mail|letter|message|reply|note to)\b"),
    ("Report", r"\b(report|summary|update|minutes)\b"),
    ("Article", r"\b(article|blog|post|column)\b"),
    ("Essay", r"\b(essay|opinion|argument)\b"),
    ("Answer", r"\b(answer|reply to the question|question)\b"),
]


class Writer:
    """Everything a draft is measured against, read from one skill folder."""

    def __init__(self, skill_dir: Path):
        self.dir = skill_dir
        assets = skill_dir / "assets"
        self.config = json.loads((assets / "config.json").read_text(encoding="utf-8"))
        self.name = self.config["writer"]
        self.fp_all = json.loads((assets / "profile.json").read_text(encoding="utf-8"))
        self.samples = json.loads((assets / "samples.json").read_text(encoding="utf-8"))
        style = skill_dir / "references" / "STYLE.md"
        self.style = style.read_text(encoding="utf-8") if style.exists() else None
        self.plain = bool(self.config.get("plain"))
        self.formats = typed.baseline(self.samples)

    def kinds(self) -> list[str]:
        return sorted({s["genre"] for s in self.samples})

    def kind_for(self, request: str) -> str:
        """The genre a request asks for, by its words; 'Other' when nothing says."""
        low = request.lower()
        for kind, rx in KIND_WORDS:
            if re.search(rx, low):
                return kind
        return "Other"

    def setup(self, kind: str, request: str, avoid_ai: bool, plain_text: bool | None = None) -> dict:
        """The measures for one draft of this kind (see genres.py, voice_checks.py and typed.py)."""
        fp = genres.fingerprint(kit.for_genre(self.fp_all, kind), self.samples, kind)
        if voice_checks.personal(request):
            # a text about the writer needs "I" however impersonal their samples of this genre are
            fp = {**fp, "features": {k: v for k, v in fp["features"].items() if k != "first_person_rate"}}
        return {
            "kind": kind,
            "fp": fp,
            "voice": voice_checks.for_kind(voice_checks.baseline(self.samples), self.samples, kind),
            "ai": ai_patterns.baseline(self.samples) if avoid_ai else None,
            "mirrored": kit.pick_samples(self.samples, kind),
            "plain": self.plain if plain_text is None else plain_text,
            "format": typed.allowance(self.formats, kind, request),
        }

    def system(self, ctx: dict) -> str:
        name, kind = self.name, ctx["kind"]
        genre_note = genres.prompt_block(name, self.samples, kind, bool(self.style))
        return (
            f"You are ghostwriting as {name}. Match their style exactly, including the quirks in the guide "
            "and samples. Do NOT polish the voice away, and don't overdo it either: a caricature fails just "
            "like a generic AI draft. Mirror the structure, paragraphing and rhythm of the samples of the same "
            "genre.\n\nThe samples and the guide's quotes show habits, not text to reuse: never copy their sentences or "
            "distinctive fragments (a slip belongs to the sentence it was in). Write new sentences about the new "
            "topic, with the same habits.\n\nUse only facts from the request. Never invent personal details (names, "
            "dates, places, events) the request doesn't give, nor specific events, numbers or causes it doesn't "
            "mention; keep those parts general. "
            + ("" if ctx["ai"] else "Avoid AI-tell words (delve, pivotal, underscore, showcase, tapestry, crucial...), "
               "em dashes and 'not only X but also Y' unless the writer uses them.")
            + "\n\nAnswer with the text only: no preamble, no notes, no subject line. "
            + ("Plain text, as typed in a simple text box: paragraphs separated by one blank line; no title, headings, "
               "bullet or numbered lists, bold, italics or other Markdown. " if ctx["plain"] else "")
            + "Use only characters on an ordinary keyboard: straight quotes ' and \", "
            "a plain hyphen - (never long dashes), three dots ... (never the single ellipsis character), ordinary "
            "spaces, no emoji. Do not use any tools: just answer with the text.\n\n"
            + ("" if ctx["plain"] else typed.prompt_block(name, ctx["format"], kind) + "\n\n")
            + voice_checks.prompt_block(name, ctx["voice"]) + "\n\n"
            + (genre_note + "\n\n" if genre_note else "")
            + (ai_patterns.prompt_block(name, ctx["ai"]) + "\n\n" if ctx["ai"] else "")
            + f"How {name} writes, measured:\n{kit._numbers(ctx['fp'])}\n\n"
            + (f"Style guide:\n{self.style}\n\n" if self.style else "")
            + f"Real writing by {name}, unedited:\n\n{kit._samples_block(ctx['mirrored'], 2 * kit.SAMPLE_WORDS_IN_PROMPT)}"
        )

    def check(self, text: str, ctx: dict) -> dict:
        """Score a draft and run the checks the scorer alone can't: copying, borrowed slips, AI
        patterns, formatting. The scorer reads the running prose only, as it did in the samples; the
        other checks read every word. Returns the scorer's result with the extra notes in front and
        `rank`, what the best pass is chosen by."""
        res = scorer.score(typed.measured(text), ctx["fp"])
        words = typed.unmark(text)
        copies = kit.copied(words, self.samples)
        if copies:
            res["pass"] = False
            res["notes"].insert(0, "Copied word for word from the samples; say it in new words: "
                                + " | ".join(f'"{c}"' for c in copies[:4]))
        vc = voice_checks.check(words, ctx["voice"])
        vx = voice_checks.excess(vc)
        if vx:
            for note in reversed(voice_checks.revision_notes(vc, self.name)):
                res["notes"].insert(0, note)
            if vc["borrowed_slips"] or vx >= 2:
                res["pass"] = False
        ai = ai_patterns.check(text, ctx["ai"]) if ctx["ai"] else None
        if ai and ai["excess"]:
            res["notes"].insert(0, ai_patterns.revision_note(ai))
            if ai["excess"] >= 2:
                res["pass"] = False
        fmt = None if ctx["plain"] else typed.check(text, ctx["format"])
        if fmt and fmt["excess"]:
            for note in reversed(typed.revision_notes(fmt, self.name, ctx["kind"])):
                res["notes"].insert(0, note)
            res["pass"] = False
        res["copied"] = copies
        res["format"] = fmt
        res["rank"] = (res["overall"] - 5.0 * len(copies) - 3.0 * vx - (3.0 * ai["excess"] if ai else 0.0)
                       - (3.0 * fmt["excess"] if fmt else 0.0))
        return res


def default_skill_dir() -> Path:
    """The skill this script sits in (scripts/ -> the skill folder)."""
    return HERE.parent


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("request", nargs="?", default="", help="what to write")
    ap.add_argument("--kind", help="Email, Essay, Report, Article, Answer or Other (default: from the request)")
    ap.add_argument("--engine", help="engine:model, e.g. claude:opus, codex:gpt-6.2-sol, grok:grok-4.7")
    ap.add_argument("--effort", help="reasoning effort, if the engine takes one (low, medium, high, ...)")
    ap.add_argument("--passes", type=int, help="most passes (default from config, 3)")
    ap.add_argument("--change", help="a change to make to --base instead of a new text")
    ap.add_argument("--base", type=Path, help="the text to change, with --change")
    ap.add_argument("--plain", action="store_true", help="plain text: no title, headings, lists or other formatting")
    ap.add_argument("--out", type=Path, help="also write the best text here")
    ap.add_argument("--json", action="store_true", help="print a JSON summary instead of the text")
    ap.add_argument("--skill-dir", type=Path, default=default_skill_dir())
    args = ap.parse_args()

    if not args.request and not args.change:
        ap.error("say what to write (or give --change with --base)")
    w = Writer(args.skill_dir)
    cfg = w.config
    spec = args.engine or cfg.get("engine") or "claude"
    effort = args.effort or cfg.get("effort")
    passes = max(1, args.passes or cfg.get("passes", 3))
    request = args.request or ""
    kind = (args.kind or w.kind_for(request + " " + (args.change or ""))).capitalize()
    ctx = w.setup(kind, request + " " + (args.change or ""), cfg.get("avoid_ai", True), args.plain or w.plain)
    system = w.system(ctx)
    tidy = plain if ctx["plain"] else typed.typed

    if args.change:
        if not args.base or not args.base.exists():
            ap.error("--change needs --base, the text to change")
        base = tidy(args.base.read_text(encoding="utf-8"))
        first = (f"Here is a {kind.lower()} written as {w.name}:\n\n{base}\n\nChange it: {args.change}\n\n"
                 f"Keep everything else, and keep it in {w.name}'s voice.")
    else:
        first = f"Write this {kind.lower()} as {w.name}: {request}"

    log(f"Writing as {w.name}: {kind.lower()}, with {spec}" + (f" ({effort})" if effort else ""))
    runs, best, flat = [], None, 0
    prompt = first
    for n in range(1, passes + 1):
        try:
            text = kit._strip(engines.write(spec, system, prompt, effort), ctx["plain"])
        except engines.EngineError as e:
            if best is not None:
                log(f"  pass {n}: {e}; keeping the best so far")
                break
            sys.exit(f"write-as-me: {e}")
        if not text:
            sys.exit("write-as-me: the engine answered with no text")
        res = w.check(text, ctx)
        runs.append({"pass": n, "text": text, "overall": res["overall"], "band": res["band"],
                     "target": res["target"], "passed": res["pass"], "words": res["n_words"],
                     "notes": res["notes"][:8], "rank": res["rank"],
                     "format": {k: v for k, v in (res["format"] or {}).get("features", {}).items()
                                if v and k not in ("words", "urls")}})
        shape = ", ".join("title" if k == "title" else f"{v} {k[:-1] if v == 1 and k in ('headings', 'lists', 'links') else k}"
                          for k, v in runs[-1]["format"].items())
        log(f"  pass {n}: {res['overall']}/100 ({res['band']}), {res['n_words']} words"
            + (f" ({shape})" if shape else "") + (", above target" if res["pass"] else ""))
        if best is None or res["rank"] > best["rank"]:
            best, flat = runs[-1], 0
        else:
            flat += 1
        if res["pass"] or flat >= 2 or n == passes:
            break
        notes = "\n".join(f"- {note}" for note in res["notes"][:8])
        prompt = (f"{first}\n\nYour last version:\n\n{text}\n\n"
                  f"A stylometric scorer compared it with {w.name}'s real writing: {res['overall']}/100, "
                  f"target {res['target']:.0f}. Fix these, biggest first. An overdone note matters as much as a "
                  f"missing one; never stuff phrases or quirks.\n{notes}\n\n"
                  "Rewrite the whole text with the fixes. Same content. Text only.")

    if args.out:
        args.out.write_text(best["text"] + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps({"writer": w.name, "kind": kind, "engine": spec, "best": best["pass"],
                          "overall": best["overall"], "band": best["band"], "passed": best["passed"],
                          "text": best["text"], "passes": runs}, ensure_ascii=False, indent=1))
    else:
        print(best["text"])
    log(f"Resemblance: {best['overall']}/100 ({best['band']}), pass {best['pass']} of {len(runs)}")


if __name__ == "__main__":
    main()
