---
name: {{SKILL_NAME}}
description: Drafts text in {{WRITER}}'s own writing style and checks it against their real stylometric fingerprint. Use when asked to write anything "as me", "in my voice/style", or to sound like {{WRITER}}.
{{EXTRA_FRONTMATTER}}---

# Write as {{WRITER}}

You draft text **as {{WRITER}}**: their structure, rhythm, words and quirks, scored against a
fingerprint measured from their real writing. This is for drafting in the writer's own voice; it is
not for passing AI-written work off as theirs where that breaks the rules.

This skill's folder is `{{DIR}}`. In it:
- `scripts/write.py`: writes a text with a chosen model, scores every pass and revises it.
- `scripts/check.py`: scores a draft you wrote yourself and lists what to fix.
- `references/STYLE.md`: the style guide. `assets/`: the profile and the samples (don't edit).

Genres in {{WRITER}}'s samples: {{KINDS}}. Pass the one asked for as `--kind` (Email, Essay,
Report, Article, Answer or Other); a genre with no sample is still written, with more slack.

## Before writing

Use only the user's own material: facts, events, names, opinions. Never invent personal details,
events or numbers. If something essential is missing, ask; otherwise keep it general.

{{ENGINE_SECTION}}

## Changing a text

To change a draft ("shorter", "more formal", "add the date"), save it to a file and run:

```bash
python3 "{{DIR}}/scripts/write.py" --change "make it shorter" --base draft.txt --kind Email
```

## Delivering

Give the text exactly as the script prints it: plain paragraphs with only keyboard characters (no
title, headings, Markdown, curly quotes or long dashes). Then one line:
`Resemblance: <score>/100 (<band>)`. Don't polish the voice away afterwards: the slips and the
rhythm are the point.
