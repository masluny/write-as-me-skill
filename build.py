#!/usr/bin/env python3
"""Turn your writing in samples/ into a "write as me" skill for Claude Code, Codex and Grok Build.

    python3 build.py --writer "Alex"                        # build, the agents write the text themselves
    python3 build.py --writer "Alex" --install all          # ... and install into every agent found
    python3 build.py --writer "Alex" --install all \\
        --claude-model opus --codex-model gpt-6.2-sol --grok-model grok-4.7

Steps: read your samples -> measure your fingerprint -> calibrate the pass score -> have a model
write your style guide (STYLE.md) -> package one skill per agent -> install the ones you ask for.

Who writes the text, per agent:
  --claude-model / --codex-model / --grok-model X   that agent's skill has the text written by its
                                                    own CLI with model X (claude -p --model X, ...)
  (none given)                                      the agent writes the text itself, with whatever
                                                    model its session runs, and checks it
  --engine engine:model                             every skill uses this one writer (any engine,
                                                    e.g. grok:grok-4.7 even inside Claude Code)
At request time a user can still name another model ("write it with grok"); see the skill.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / "tools"
TEMPLATES = ROOT / "templates"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
sys.path.insert(0, str(TOOLS))

import analyze  # noqa: E402
import corpus_ingest  # noqa: E402
import engines  # noqa: E402
import kit  # noqa: E402

VERSION = "2.2.0"
MIN_SAMPLES, MIN_WORDS = 3, 300
SCRIPTS = ["write.py", "check.py", "engines.py", "kit.py", "plain.py", "typed.py", "voice_checks.py", "ai_patterns.py",
           "genres.py", "score.py", "stylometry.py", "words.txt.gz", "words_modern.txt.gz"]
HOME = Path.home()
AGENTS = {
    # agent: (install folder, the engine its own CLI is, label)
    "claude": (HOME / ".claude" / "skills", "claude", "Claude Code"),
    "codex": (HOME / ".codex" / "skills", "codex", "Codex"),
    "grok": (HOME / ".grok" / "skills", "grok", "Grok Build"),
}
LABELS = {"claude": "Claude Code", "codex": "Codex", "grok": "Grok Build", "opencode": "OpenCode",
          "openrouter": "OpenRouter"}


def say(msg: str) -> None:
    print(msg, flush=True)


def slug(writer: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", writer.lower()).strip("-") or "me"
    return f"write-as-{s}"[:64].rstrip("-")


def check_name(name: str) -> None:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
        sys.exit(f"--name {name!r}: use lowercase letters, digits and single hyphens, up to 64 characters")
    if re.search(r"(?:^|-)(?:claude|anthropic)(?:-|$)", name):
        sys.exit(f"--name {name!r}: 'claude' and 'anthropic' are reserved in skill names")


# 1-3: samples, fingerprint, calibration ------------------------------------------------------

def measure(samples_dir: Path) -> tuple[list[dict], dict]:
    docs = corpus_ingest.ingest(samples_dir)
    words = sum(d["n_words"] for d in docs)
    if len(docs) < MIN_SAMPLES or words < MIN_WORDS:
        sys.exit(f"{samples_dir} has {len(docs)} usable texts and {words} words; add at least {MIN_SAMPLES} "
                 f"texts and {MIN_WORDS} words of your own writing (see samples/README.md).")
    BUILD.mkdir(exist_ok=True)
    with (BUILD / "corpus.jsonl").open("w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    profile = analyze.build_profile(docs)
    (BUILD / "profile.json").write_text(json.dumps(profile, indent=2), encoding="utf-8")
    genres = sorted({d["genre"] for d in docs})
    say(f"1. Samples: {len(docs)} texts, {words} words ({', '.join(genres)})")
    say(f"2. Fingerprint: {len(profile['features'])} features, signature phrases: "
        + ", ".join(f'"{g}"' for g in profile["signature_ngrams"][:5]))
    return docs, profile


def calibrate() -> dict:
    """The pass score that best separates the writer from AI text (tools/eval.py)."""
    p = subprocess.run([sys.executable, str(TOOLS / "eval.py"), "--corpus", str(BUILD / "corpus.jsonl"),
                        "--write-calibration", str(BUILD / "profile.json"), "--json"],
                       capture_output=True, text=True)
    profile = json.loads((BUILD / "profile.json").read_text(encoding="utf-8"))
    cal = profile.get("calibration")
    if p.returncode == 0 and cal:
        say(f"3. Calibration: pass score {cal.get('target')}")
    else:
        say("3. Calibration: skipped (too few samples to test against AI text); the pass score stays 80")
    return profile


# 4: the style guide --------------------------------------------------------------------------

def style_guide(writer: str, docs: list[dict], profile: dict, spec: str | None, again: bool) -> Path | None:
    out = ROOT / "STYLE.md"
    if out.exists() and not again:
        say(f"4. Style guide: keeping {out.name} (--restyle writes a new one)")
        return out
    if not spec:
        say("4. Style guide: no model to write it with. Give your agent templates/STYLE_PROMPT.md, or pass "
            "--style-engine claude:opus (or codex:..., grok:...); the skill works without one meanwhile.")
        return out if out.exists() else None
    samples = [{"name": d["name"], "genre": d["genre"].capitalize(), "text": d["shown"]} for d in docs]
    prompt = (
        f"Below are real writing samples by {writer} and numbers measured from them. Write a style guide that "
        f"lets another writer draft new text indistinguishable in style from {writer}'s.\n\n"
        "Treat quirks as features to preserve, not errors to fix: unusual grammar, punctuation habits, "
        "spelling slips, capitalisation, filler phrases. Say how often each appears.\n\n"
        "Sections: 1. The non-negotiables (5-8 habits that show in all their genres). 2. Structure by genre (how they "
        "open, develop and close each genre in the samples, with their actual phrases, and the formatting they give it: "
        "a title, headings, lists, bold, or none; a habit seen in one genre only belongs to that genre, so say which). 3. Sentences and rhythm. 4. Voice and stance. 5. Vocabulary they use, "
        "and fancy synonyms to avoid. 6. Quirks to preserve: the kinds of slips and odd constructions they make and "
        "how often, one quoted example per kind. Say that each specific slip or odd line appears once in the samples, "
        "so a draft should make new ones of the same kind, never reuse these. 7. Anti-patterns that would give away "
        "an AI draft. 8. A quick self-check.\n\n"
        "Quote real fragments throughout. Keep it under 100 lines of Markdown. Output only the guide.\n\n"
        f"Measured numbers:\n{kit._numbers(profile)}\n\n{kit._samples_block(samples, 5000)}"
    )
    say(f"4. Style guide: written by {spec} ...")
    try:
        text = engines.write(spec, "You write style guides for ghostwriters. Do not use any tools.", prompt)
    except engines.EngineError as e:
        say(f"   ! {e}. Skipped; the skill works without a guide. Retry with --restyle --style-engine <engine:model>.")
        return out if out.exists() else None
    text = text.strip()
    m = re.search(r"^#", text, re.M)          # drop anything said before the guide itself
    out.write_text((text[m.start():] if m else text) + "\n", encoding="utf-8")
    say(f"   -> {out.name}, {len(text.splitlines())} lines. Read it: you know your voice best.")
    return out


# 5-6: packaging and installing ---------------------------------------------------------------

def render(writer: str, name: str, kinds: list[str], dir_text: str, spec: str, passes: int, agent: str) -> str:
    fill = lambda t: (t.replace("{{SKILL_NAME}}", name).replace("{{WRITER}}", writer)
                      .replace("{{DIR}}", dir_text).replace("{{PASSES}}", str(passes)))
    host = fill((TEMPLATES / "engine_host.md").read_text(encoding="utf-8"))
    if spec == "host":
        section = host
    else:
        engine, model = engines.parse(spec)
        label = LABELS[engine] + (f" with {model}" if model else " with its default model")
        section = fill((TEMPLATES / "engine_model.md").read_text(encoding="utf-8")) \
            .replace("{{ENGINE_LABEL}}", label).replace("{{HOST_SECTION}}", host)
    extra = ""
    if agent == "claude" and not dir_text.startswith("$"):
        extra = (f'allowed-tools: Bash(python3 "{dir_text}/scripts/write.py" *), '
                 f'Bash(python3 "{dir_text}/scripts/check.py" *)\n')
    elif agent == "claude":
        extra = 'allowed-tools: Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/check.py" *)\n'
    if agent == "grok":
        extra = f"when-to-use: The user asks for text written as {writer}, in their voice or style, or \"as me\".\n"
    md = fill((TEMPLATES / "SKILL.template.md").read_text(encoding="utf-8"))
    return md.replace("{{EXTRA_FRONTMATTER}}", extra).replace("{{KINDS}}", ", ".join(kinds)) \
        .replace("{{ENGINE_SECTION}}", section)


def package(dst: Path, *, writer: str, name: str, docs: list[dict], profile: dict, style: Path | None,
            spec: str, effort: str | None, passes: int, avoid_ai: bool, plain: bool, agent: str,
            dir_text: str) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    for sub in ("scripts", "assets", "references"):
        (dst / sub).mkdir(parents=True)
    samples = [{"name": d["name"], "genre": d["genre"].capitalize(), "words": d["n_words"], "text": d["shown"]}
               for d in docs]
    kinds = sorted({s["genre"] for s in samples})
    (dst / "SKILL.md").write_text(render(writer, name, kinds, dir_text, spec, passes, agent), encoding="utf-8")
    for f in SCRIPTS:
        shutil.copy2(TOOLS / f, dst / "scripts" / f)
    (dst / "assets" / "profile.json").write_text(json.dumps(profile, indent=1), encoding="utf-8")
    (dst / "assets" / "samples.json").write_text(json.dumps(samples, ensure_ascii=False, indent=1), encoding="utf-8")
    config = {"writer": writer, "engine": spec, "effort": effort, "passes": passes, "avoid_ai": avoid_ai,
              "plain": plain, "agent": agent, "built_by": "write-as-me-skill", "version": VERSION}
    (dst / "assets" / "config.json").write_text(json.dumps(config, indent=1), encoding="utf-8")
    if style:
        shutil.copy2(style, dst / "references" / "STYLE.md")
    if agent == "codex":
        (dst / "agents").mkdir()
        (dst / "agents" / "openai.yaml").write_text(
            f'interface:\n  display_name: "Write as {writer}"\n'
            f'  short_description: "Draft text in {writer}\'s own voice, scored against their writing."\n'
            f'  default_prompt: "Use ${name} to write "\n', encoding="utf-8")


def ours(path: Path) -> bool:
    """A folder this tool built (so replacing it loses nothing of anyone else's)."""
    try:
        return json.loads((path / "assets" / "config.json").read_text())["built_by"] == "write-as-me-skill"
    except (OSError, ValueError, KeyError):
        return False


def zip_dir(src: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(src.rglob("*")):
            if "__pycache__" not in p.parts and p.name != ".DS_Store":
                zf.write(p, p.relative_to(src.parent))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--writer", required=True, help='your name as the skill says it, e.g. "Alex"')
    ap.add_argument("--name", help="skill name (default write-as-<writer>)")
    ap.add_argument("--samples", type=Path, default=ROOT / "samples", help="folder with your writing")
    ap.add_argument("--claude-model", help="Claude Code's skill writes with claude -p --model X (opus, sonnet, ...)")
    ap.add_argument("--codex-model", help="Codex's skill writes with codex exec -m X (gpt-6.2-sol, ...)")
    ap.add_argument("--grok-model", help="Grok Build's skill writes with grok -m X (grok-4.7, ...)")
    ap.add_argument("--engine", help="one writer for every skill, engine:model (e.g. grok:grok-4.7)")
    ap.add_argument("--effort", help="reasoning effort for the writer (low, medium, high, ...)")
    ap.add_argument("--passes", type=int, default=3, help="most write/score/revise passes per text (default 3)")
    ap.add_argument("--style-engine", help="engine:model that writes STYLE.md (default: the first writer set "
                                           "above, else the first agent installed)")
    ap.add_argument("--restyle", action="store_true", help="write a new STYLE.md even if there is one")
    ap.add_argument("--no-avoid-ai", action="store_true", help="don't check drafts for common AI patterns")
    ap.add_argument("--plain", action="store_true", help="the skills write plain text, with no title, headings, "
                                                         "lists or bold (without it they format the way the writer "
                                                         "does; write.py --plain does it for one text)")
    ap.add_argument("--install", default="", help="claude, codex, grok (comma-separated) or all")
    args = ap.parse_args()

    name = args.name or slug(args.writer)
    check_name(name)
    if args.engine:
        engines.parse(args.engine)
    found = engines.available()
    specs = {}
    for agent, (_, engine, _) in AGENTS.items():
        model = getattr(args, f"{agent}_model")
        specs[agent] = args.engine or (f"{engine}:{model}" if model else "host")

    docs, profile = measure(args.samples)
    profile = calibrate()
    style_spec = args.style_engine or next((s for s in specs.values() if s != "host"), None) \
        or next((f"{e}" for e in ("claude", "codex", "grok") if found.get(e)), None)
    style = style_guide(args.writer, docs, profile, style_spec, args.restyle)

    wanted = [a.strip() for a in args.install.split(",") if a.strip()]
    if wanted == ["all"]:
        wanted = [a for a, (_, engine, _) in AGENTS.items() if found.get(engine) or (HOME / f".{a}").exists()]
    for a in wanted:
        if a not in AGENTS:
            sys.exit(f"--install {a!r}: use claude, codex, grok or all")

    out = DIST / name
    out.mkdir(parents=True, exist_ok=True)
    common = dict(writer=args.writer, name=name, docs=docs, profile=profile, style=style, effort=args.effort,
                  passes=args.passes, avoid_ai=not args.no_avoid_ai, plain=args.plain)
    say("5. Skills:")
    for agent, (home_dir, _, label) in AGENTS.items():
        target = home_dir / name
        built = out / agent / name
        package(built, spec=specs[agent], agent=agent, dir_text=str(target), **common)
        who = "the agent itself" if specs[agent] == "host" else specs[agent]
        say(f"   {label:12} {built.relative_to(ROOT)}  (writer: {who})")
    app = out / "claude-app" / name
    package(app, spec="host", agent="claude", dir_text="${CLAUDE_SKILL_DIR}", **common)
    zip_dir(app, out / f"{name}-claude-app.zip")
    say(f"   {'Claude app':12} {(out / (name + '-claude-app.zip')).relative_to(ROOT)}  (upload in Customize > Skills)")

    if wanted:
        say("6. Installed:")
    for agent in wanted:
        home_dir, _, label = AGENTS[agent]
        target = home_dir / name
        if target.exists() and not ours(target):
            say(f"   ! {target} exists and wasn't built by this tool; left alone. Pick another --name.")
            continue
        if target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(out / agent / name, target)
        say(f"   {label:12} -> {target}")
    if not wanted:
        say("6. Not installed. Copy the folder for your agent into its skills folder, or run again with --install:")
        for agent, (home_dir, _, label) in AGENTS.items():
            say(f"   {label:12} cp -r dist/{name}/{agent}/{name} {home_dir}/")
    say(f"\nThen ask your agent: \"write an email to my landlord as me\". The skills hold your samples and style "
        "guide: share them only with people you'd show that writing to.")


if __name__ == "__main__":
    main()
