## Writing

The text is written by **{{ENGINE_LABEL}}**, chosen when this skill was built. Run:

```bash
python3 "{{DIR}}/scripts/write.py" "<the request, in the user's words>" --kind <Genre>
```

It writes, scores and revises on its own (up to {{PASSES}} passes, keeping the best), prints the
text on stdout and the score on stderr. It takes a minute or two; don't write the text yourself
meanwhile.

Add `--plain` when the user wants plain text with no formatting.

If the user names another model for this request ("write it with grok", "use 6.2 sol", "do it with
opus"), add `--engine <engine>:<model>`: `claude:opus`, `codex:gpt-6.2-sol`, `grok:grok-4.7`,
`opencode:<provider/model>` or `openrouter:<model>`. `--effort low|medium|high` sets reasoning
effort where the engine has one.

The script runs another CLI, which talks to its model over the network: if your commands run in a
sandbox (Codex, Grok), run it with permission to leave the sandbox, asking the user if you must.

If the script fails because that CLI isn't installed or signed in, or the sandbox blocks it, say so and offer to write the text
yourself the way the next section ("Writing it yourself") describes.

{{HOST_SECTION}}
