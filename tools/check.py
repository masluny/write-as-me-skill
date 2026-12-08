#!/usr/bin/env python3
"""Check a draft you wrote yourself against the writer: the score plus the checks write.py runs.

    python3 check.py draft.md --kind Email
    python3 check.py draft.md --kind Essay --json
    python3 check.py draft.md --kind Email --fix     # rewrite draft.md as plain keyboard text first

For an agent that writes the text itself (the skill's "host" engine): it writes draft.md, runs this,
fixes what the notes say, and runs it again. Exit status 0 when the draft passes, 1 when it doesn't.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from plain import plain  # noqa: E402
from write import Writer, default_skill_dir  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("draft", type=Path)
    ap.add_argument("--kind", help="Email, Essay, Report, Article, Answer or Other (default: Other)")
    ap.add_argument("--request", default="", help="the request, so a text about the writer may say 'I'")
    ap.add_argument("--fix", action="store_true", help="first rewrite the file as plain keyboard text")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--skill-dir", type=Path, default=default_skill_dir())
    args = ap.parse_args()

    w = Writer(args.skill_dir)
    raw = args.draft.read_text(encoding="utf-8")
    text = plain(raw)
    if args.fix and text != raw.strip():
        args.draft.write_text(text + "\n", encoding="utf-8")
    kind = (args.kind or "Other").capitalize()
    res = w.check(text, w.setup(kind, args.request, w.config.get("avoid_ai", True)))
    if args.json:
        keep = ("overall", "band", "target", "pass", "n_words", "notes", "copied", "ai_penalty", "warnings")
        print(json.dumps({k: res[k] for k in keep if k in res} | {"plain": text == raw.strip()}, ensure_ascii=False, indent=1))
    else:
        print(f"{res['overall']}/100 ({res['band']}), target {res['target']:.0f}, {res['n_words']} words"
              + (" - passes" if res["pass"] else ""))
        if text != raw.strip():
            print("- Not plain keyboard text yet (Markdown, a title, curly quotes or long dashes): run with --fix.")
        for note in res["notes"][:8]:
            print(f"- {note}")
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
