"""The writers a draft can be written by: a coding agent's CLI run headless, or OpenRouter.

    claude      Claude Code:  claude -p --model <model>         (opus, sonnet, claude-opus-5-5, ...)
    codex       OpenAI Codex: codex exec -m <model>             (gpt-6.2-sol, gpt-6.2-astra, ...)
    grok        Grok Build:   grok -p -m <model>                (grok-4.7, grok-4.6, ...)
    opencode    OpenCode:     opencode run -m <provider/model>  (any model OpenCode is set up for)
    openrouter  the OpenRouter API, with OPENROUTER_API_KEY     (deepseek/deepseek-v4.1-flash-1017, ...)

Each CLI runs with no tools, as a plain text generator: the prompt goes in, the text comes out. It
uses the account that CLI is already signed in with; nothing here stores or asks for credentials
(OpenRouter reads its key from the environment).

A spec names an engine and, after a colon, a model: "claude:opus", "codex:gpt-6.2-sol",
"grok:grok-4.7". Without a model the CLI's own default is used.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

NAMES = ("claude", "codex", "grok", "opencode", "openrouter")
TIMEOUT = 600  # seconds for one draft


class EngineError(Exception):
    pass


def parse(spec: str) -> tuple[str, str | None]:
    """'grok:grok-4.7' -> ('grok', 'grok-4.7'); 'claude' -> ('claude', None)."""
    engine, _, model = spec.strip().partition(":")
    engine = engine.lower()
    if engine not in NAMES:
        raise EngineError(f"unknown engine {engine!r}: use one of {', '.join(NAMES)}")
    return engine, (model or None)


def _which(engine: str) -> str | None:
    found = shutil.which(engine)
    if found:
        return found
    # Installed with an app rather than on PATH.
    home = Path.home()
    extra = {
        "codex": ["/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex",
                  "/Applications/Codex.app/Contents/Resources/codex", str(home / ".codex/bin/codex")],
        "grok": [str(home / ".grok/bin/grok")],
        "claude": [str(home / ".claude/local/claude"), str(home / ".local/bin/claude")],
        "opencode": [str(home / ".opencode/bin/opencode")],
    }.get(engine, [])
    return next((p for p in extra if Path(p).is_file()), None)


def available() -> dict[str, str | None]:
    """Each engine and where it is (None when it isn't installed or, for OpenRouter, has no key)."""
    out = {e: _which(e) for e in NAMES if e != "openrouter"}
    out["openrouter"] = "api" if os.environ.get("OPENROUTER_API_KEY") else None
    return out


def _run(cmd: list[str], stdin: str | None = None, cwd: str | None = None) -> str:
    try:
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=TIMEOUT, cwd=cwd)
    except FileNotFoundError as e:
        raise EngineError(f"{cmd[0]} not found") from e
    except subprocess.TimeoutExpired as e:
        raise EngineError(f"{Path(cmd[0]).name} took longer than {TIMEOUT} s") from e
    if p.returncode != 0:
        tail = (p.stderr or p.stdout).strip().splitlines()[-3:]
        raise EngineError(f"{Path(cmd[0]).name} exited {p.returncode}: " + " / ".join(tail))
    return p.stdout


def write(spec: str, system: str, prompt: str, effort: str | None = None) -> str:
    """One completion from the engine in `spec`: the system text sets who is writing, the prompt
    asks for the text. Returns the model's answer, as is."""
    engine, model = parse(spec)
    if engine == "openrouter":
        return _openrouter(model, system, prompt, effort)
    exe = _which(engine)
    if not exe:
        raise EngineError(f"{engine} is not installed (or not on PATH)")
    # A scratch folder as the working directory: the agent sees no project, and nothing it might
    # write lands anywhere that matters.
    with tempfile.TemporaryDirectory(prefix="write-as-me-") as tmp:
        if engine == "claude":
            cmd = [exe, "-p", "--tools", "", "--disable-slash-commands", "--no-session-persistence",
                   "--output-format", "text", "--append-system-prompt", system]
            if model:
                cmd += ["--model", model]
            if effort:
                cmd += ["--effort", effort]
            return _run(cmd, stdin=prompt, cwd=tmp)
        if engine == "codex":
            out = Path(tmp) / "answer.txt"
            cmd = [exe, "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "-o", str(out)]
            if model:
                cmd += ["-m", model]
            if effort:
                cmd += ["-c", f"model_reasoning_effort={effort}"]
            _run(cmd + ["-"], stdin=f"{system}\n\n---\n\n{prompt}", cwd=tmp)
            return out.read_text(encoding="utf-8") if out.exists() else ""
        if engine == "grok":
            f = Path(tmp) / "prompt.md"
            f.write_text(f"{system}\n\n---\n\n{prompt}", encoding="utf-8")
            cmd = [exe, "--prompt-file", str(f), "--output-format", "plain", "--max-turns", "1",
                   "--disable-web-search", "--no-auto-update", "--cwd", tmp]
            if model:
                cmd += ["-m", model]
            if effort:
                cmd += ["--effort", effort]
            return _run(cmd, cwd=tmp)
        if engine == "opencode":
            cmd = [exe, "run"]
            if model:
                cmd += ["-m", model]
            if effort:
                cmd += ["--variant", effort]
            return _run(cmd + [f"{system}\n\n---\n\n{prompt}"], cwd=tmp)
    raise EngineError(f"unknown engine {engine!r}")


def _openrouter(model: str | None, system: str, prompt: str, effort: str | None) -> str:
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise EngineError("set OPENROUTER_API_KEY to write with openrouter")
    body = {
        "model": model or "deepseek/deepseek-v4.1-flash-1017",
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        # covers hidden reasoning too: a tight cap cuts drafts off mid-sentence
        "max_tokens": 16000,
        "reasoning": {"effort": effort or "low"},
        # samples are private writing: only providers that don't train on prompts
        "provider": {"data_collection": "deny"},
    }
    delay = 2.0
    for attempt in range(4):
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
                                     data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                              "X-Title": "write-as-me-skill"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = json.load(r)
            choice = data["choices"][0]
            if choice.get("finish_reason") == "length":
                body["max_tokens"] = int(body["max_tokens"] * 1.5)
                raise EngineError("the answer came back cut off")
            text = (choice["message"].get("content") or "").strip()
            if text:
                return text
            raise EngineError("empty answer")
        except urllib.error.HTTPError as e:
            if e.code in (401, 402, 403) or attempt == 3:
                raise EngineError(f"OpenRouter error {e.code}") from e
        except (urllib.error.URLError, TimeoutError, EngineError) as e:
            if attempt == 3:
                raise EngineError(str(e)) from e
        time.sleep(delay)
        delay *= 2
    raise EngineError("OpenRouter unreachable")
