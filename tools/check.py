#!/usr/bin/env python3
"""Check a draft you wrote yourself against the writer: the score plus the checks write.py runs.

    python3 check.py --brief --kind Report --request "report on our sprint, with a table"
    python3 check.py draft.md --kind Email --request "email to my landlord about the heating"
    python3 check.py draft.md --kind Essay --json
    python3 check.py draft.md --kind Email --fix     # first rewrite draft.md as typed text

For an agent that writes the text itself (the skill's "host" engine): --brief says what formatting
the text may have, then it writes draft.md, runs this, fixes what the notes say, and runs it again.
Exit status 0 when the draft passes, 1 when it doesn't.

A draft is typed text (typed.py): keyboard characters, and Markdown only for what a person does in
a document editor such as Google Docs (a title, headings, bold, italics, lists, tables, links).
--plain checks it as plain text instead, with no formatting at all.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import typed  # noqa: E402
from plain import plain  # noqa: E402
from write import Writer, default_skill_dir  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("draft", type=Path, nargs="?")
    ap.add_argument("--kind", help="Email, Essay, Report, Article, Answer or Other (default: Other)")
    ap.add_argument("--request", default="", help="the request, so a text about the writer may say 'I'")
    ap.add_argument("--fix", action="store_true", help="first rewrite the file as typed text (or plain, with --plain)")
    ap.add_argument("--plain", action="store_true", help="plain text: no title, headings, lists or other formatting")
    ap.add_argument("--brief", action="store_true", help="only say what formatting this text may have")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--skill-dir", type=Path, default=default_skill_dir())
    args = ap.parse_args()

    w = Writer(args.skill_dir)
    kind = (args.kind or "Other").capitalize()
    ctx = w.setup(kind, args.request, w.config.get("avoid_ai", True), args.plain or w.plain)
    if args.brief:
        print(typed.prompt_block(w.name, ctx["format"], kind) if not ctx["plain"] else
              "Plain text: paragraphs separated by one blank line, no title, headings, lists, bold or other Markdown.")
        return
    if not args.draft:
        ap.error("give the draft to check (or --brief)")
    raw = args.draft.read_text(encoding="utf-8")
    text = plain(raw) if ctx["plain"] else typed.typed(raw)
    if args.fix and text != raw.strip():
        args.draft.write_text(text + "\n", encoding="utf-8")
    res = w.check(text, ctx)
    if args.json:
        keep = ("overall", "band", "target", "pass", "n_words", "notes", "copied", "ai_penalty", "warnings")
        fmt = res.get("format") or {}
        print(json.dumps({k: res[k] for k in keep if k in res} | {
            "typed": text == raw.strip(),
            "format": {k: v for k, v in fmt.get("features", {}).items() if v and k != "words"},
            "format_over": fmt.get("over", []), "format_missing": fmt.get("missing", [])},
            ensure_ascii=False, indent=1))
    else:
        print(f"{res['overall']}/100 ({res['band']}), target {res['target']:.0f}, {res['n_words']} words"
              + (" - passes" if res["pass"] else ""))
        if text != raw.strip():
            print("- Not typed text yet (characters a keyboard doesn't type, or formatting a document editor "
                  "doesn't have" + (", or any formatting at all" if ctx["plain"] else "") + "): run with --fix.")
        for note in res["notes"][:8]:
            print(f"- {note}")
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
