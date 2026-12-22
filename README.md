# write-as-me-skill

Turn your own writing into a skill that drafts new text **in your voice**, for **Claude Code**,
**OpenAI Codex** and **Grok Build** (and the Claude app). You pick the model that writes: Opus,
GPT-6.2 Sol, Grok 4.7, anything OpenCode or OpenRouter offers, or simply the model your agent
session already runs.

Every draft is written, scored against a stylometric fingerprint of your real writing, and revised
until it reads like you. What comes out is text as you would type it: keyboard characters only, and
formatted the way a person formats a document in Google Docs (a title, headings, bold, lists, a
table) where you would format it, or where you ask for it. Never the formatting only a model
produces.

This is version 2.2 of [write-as-me](https://github.com/masluny/write-as-me): the same scorer, plus
everything learned running it as a web app: a fixed write -> score -> revise loop, model choice, PDF
samples read as real paragraphs, checks against copying your samples or reusing your slips, scoring
by genre and, new in 2.2, formatted output.

## Quickstart

```bash
git clone https://github.com/masluny/write-as-me-skill && cd write-as-me-skill

# 1. your writing: 3+ texts, a few hundred words or more in all (more is better)
cp ~/my_writing/* samples/          # .txt .md .pdf .docx; put the genre in the file name

# 2. build the skill and install it into the agents you have
python3 build.py --writer "Alex" --install all
```

Then, in Claude Code, Codex or Grok Build: *"write an email to my landlord about the heating, as me"*.

Python 3.9+ is all it needs. `pip install pymupdf python-docx` only if your samples are PDF or DOCX,
and `pyspellchecker` adds the spelling-slip feature.

## Choosing the model

By default each agent writes the text itself, with whatever model its session runs, and checks
every pass with the scorer. To have a specific model write instead, name it per agent:

```bash
python3 build.py --writer "Alex" --install all \
  --claude-model opus --codex-model gpt-6.2-sol --grok-model grok-4.7 --effort high
```

| Flag | The skill in ... | writes with |
|------|------------------|-------------|
| `--claude-model opus` | Claude Code | `claude -p --model opus` |
| `--codex-model gpt-6.2-sol` | Codex | `codex exec -m gpt-6.2-sol` |
| `--grok-model grok-4.7` | Grok Build | `grok -p -m grok-4.7` |
| `--engine grok:grok-4.7` | all of them | that one engine, whichever agent you're in |

Engines: `claude`, `codex`, `grok`, `opencode` (`opencode:<provider/model>`) and `openrouter`
(`openrouter:<model>`, needs `OPENROUTER_API_KEY`). Each CLI runs with your existing sign-in, with no
tools, as a plain text generator; nothing here asks for or stores credentials. Check a CLI is signed
in with a quick `claude -p hi`, `grok -p hi` or `codex exec hi`.

You can also switch per request: *"write it as me, with grok"*. The skill passes
`--engine grok:<model>` for that one text.

## Formatting

A draft can be formatted, but only with what a person does in a document editor such as Google
Docs, from the keyboard and the toolbar. It comes as Markdown, limited to the part Google Docs
reads itself:

| In the draft | In the document |
|--------------|-----------------|
| `# Title`, `## Heading`, `### Subheading` | title and headings |
| `**bold**`, `*italics*` | bold, italics |
| `- item`, `1. item` (indent to nest) | bulleted and numbered lists |
| `\| a \| b \|` rows | a simple table |
| `[text](https://...)` | a link, only to an address your request gives |

Everything else a model likes to add goes before you see it: horizontal rules, block quotes, code,
footnotes, HTML, emoji, curly quotes, long dashes and the one-character ellipsis.

How much formatting a text gets follows **your samples and your request**:

- each format is allowed at your own rate in your samples of that genre, or at what is usual for
  such a text when your samples don't show more: an email stays plain paragraphs, an essay may get a
  title, a report a title, a few headings and a list;
- anything the request asks for in so many words is used: *"with a table"*, *"in bullet points"*,
  *"z nagłówkami"*, *"w punktach"*; *"plain text"* / *"bez formatowania"* turns it all off;
- the scorer measures your running prose only, as it does in your samples, and formatting past
  the allowance is a note to fix like any other (bold sprinkled through paragraphs, bold labels on
  list items, headings over a short email).

To put a draft into Google Docs formatted: turn on Tools > Preferences > Enable Markdown once, then
right-click > Paste from Markdown. For plain text (a form, a chat box), ask for it, add `--plain`
to `write.py` or `check.py`, or build with `--plain` to make it the default.

`.docx` samples keep their formatting when they're read (headings, lists, bold, italics, tables), so
the skill sees how you format a document. PDFs and `.txt` keep only their titles and lists.

## What `build.py` does

```
samples/                your writing (gitignored)
  │ read, with real paragraphs even from PDFs; titles and lists left out of the measuring
  ▼
build/profile.json      your fingerprint: 60+ features (sentence rhythm, connectives, first person,
  │                     hedges, quirks, signature phrases ...), per genre too
  │ calibrate           the pass score that best separates you from AI text
  ▼
STYLE.md                your style guide, written by the first model you named (--style-engine
  │                     to choose another, --restyle to write it again). Read it: you know your voice.
  ▼
dist/<name>/claude|codex|grok/<name>/   one skill per agent
dist/<name>/<name>-claude-app.zip       for the Claude app: Customize > Skills > upload
  │ --install claude,codex,grok | all
  ▼
~/.claude/skills/<name>  ~/.codex/skills/<name>  ~/.grok/skills/<name>
```

Each skill holds:

- `scripts/write.py`: the loop. Writes with the chosen engine, scores every pass, sends the notes
  back, keeps the best (3 passes at most, `--passes` to change), prints the text.
- `scripts/check.py`: for an agent writing the text itself: scores `draft.md` and lists what to fix.
- `references/STYLE.md`, `assets/profile.json`, `assets/samples.json`: your style guide, fingerprint
  and samples.

Both scripts also run on their own, outside any agent:

```bash
S=~/.claude/skills/write-as-alex/scripts
python3 $S/write.py "Report on our first sprint: 7 of 10 tasks done" --kind Report --engine codex:gpt-6.2-sol
python3 $S/write.py --change "make it shorter" --base report.txt --kind Report
python3 $S/check.py my_draft.md --kind Email --fix
python3 $S/check.py --brief --kind Report --request "report on the sprint, with a table"   # what formatting fits
python3 $S/write.py "Note for the team about Friday" --plain                               # no formatting
```

## The checks

The scorer (`tools/score.py`) compares a draft with your fingerprint, feature by feature, and adds
penalties for AI tells above your own rate. Around it, each pass is also checked for:

- **copying**: 8+ words in a row taken from one of your samples (a phrase you repeat across samples
  is a habit and passes);
- **borrowed slips**: a misspelling or odd line reused from the samples, where a real writer makes new
  ones;
- **AI patterns**: the common ones from Wikipedia's "Signs of AI writing", allowed at your own rate;
- **genre**: an email is held to your emails, not your reports; a genre you have no sample of is
  written with more slack;
- **formatting**: every draft is turned into keyboard characters and the formatting a document
  editor has before it's scored or shown, and checked against what you and the request allow (see
  [Formatting](#formatting)).

`python3 tools/eval.py` shows how well the scorer tells your writing from AI text (ROC-AUC,
leave-one-out); `build.py` runs it to set your pass score.

## Notes

- **Install one copy per agent.** Grok Build also reads `~/.claude/skills`; with both installed it
  keeps one of the two (same name), and either works.
- **In a sandbox** (Codex, Grok), the agent asks to run `write.py` outside it, since the CLI it calls
  needs the network. Without that permission it falls back to writing the text itself.
- **Privacy**: the skills contain your samples and style guide. Share them only with people you'd show
  that writing to. `samples/`, `build/`, `dist/` and `STYLE.md` are gitignored.
- No samples yet? Try the made-up writer: `python3 build.py --writer Demo --samples examples/demo_samples`.

## License

MIT
