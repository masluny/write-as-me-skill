## Writing it yourself

1. **Read** `references/STYLE.md`, and the samples of the same genre in `assets/samples.json`
   (each has `genre` and `text`). Mirror their structure, paragraphing and rhythm, not their topic.
   See what formatting this text may have:
   ```bash
   python3 "{{DIR}}/scripts/check.py" --brief --kind <Genre> --request "<the request>"
   ```
2. **Write** the text as {{WRITER}} and save it to `draft.md`: paragraphs with a blank line between
   them, only keyboard characters, and only the formatting step 1 allows (see "Formatting" below).
3. **Check** it:
   ```bash
   python3 "{{DIR}}/scripts/check.py" draft.md --kind <Genre> --request "<the request>" --fix
   ```
   `--fix` first turns the file into typed text (keyboard characters, the Markdown a document editor
   has); add `--plain` for plain text. The notes are ranked: fix the first ones first, and edit the
   sentences they quote. An *overdone* note matters as much as a *missing* one;
   never stuff phrases or quirks to raise the score, and never copy sentences from the samples.
4. **Keep the best.** Up to {{PASSES}} passes: stop when it passes (exit status 0), or when two passes
   in a row don't beat the best score. More passes after a plateau make the text worse.
