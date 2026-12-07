# tidy-apple-notes

Rewrite Apple Notes with an LLM in a controlled way.

`tan` copies a folder of notes out to Markdown files, so an agent (or you, in
Zed) can tidy them, and later writes the result back. It never deletes anything:
notes you replace are renamed `[tan-archived <date>] …` and left in place for
you to remove when you are satisfied.

```bash
pipx install tidy-apple-notes
cd ~/somewhere
tan export --folder "Ctrl Thinking"     # -> ./tan-working-2026-12-07T1530/
$EDITOR tan-working-*/work/*.md
tan status                              # what changed
tan diff --open                         # two-pane diff in Zed
```

**Status: export and review are implemented; `apply`, `undo` and `verify` are
not yet.** Nothing in the current release writes to Notes.

## What a round looks like

```
tan-working-2026-12-07T1530/
  RUNBOOK.md                 instructions for the agent
  index.md                   every note: words, images
  meta.json                  slug -> note id, title, timestamps
  before/Alpha.md            pristine export (the diff target)
  work/Alpha.md              the editable copy, with one `tan-slug` key
  images/Beta/1-…png         pictures, linked from work/ as ../images/…
```

## Design rules

- **The write surface is two calls:** create a note, rename a note. `tan` never
  deletes a note, never moves one, and never creates, renames or deletes a
  folder. Replaced notes are archived in place:
  `[tan-archived 2026-12-07T1530] Original title`.
- **The filename is the note's title.** Rename the file to rename the note.
- **Body writes are not used.** Notes.app cannot rewrite a note without
  destroying its images, so a change is expressed as *create the new note,
  archive the old one*.
- **Archived notes are skipped on export** (`^\[tan-(?:[\w]+-)?archived\b`), so
  repeated rounds do not tidy the archives.
- **One folder per run.** Sub-folders are not supported.
- **A file with no `tan-slug` is a new note; deleting a file archives it.** That
  is how split, merge and drop are expressed — no extra metadata.

## Images

Pictures are extracted to `images/<Note>/` and linked, so both you and the agent
can see them. They cannot be written back: an image still linked when a round is
applied is replaced by its alt text, and the original — with its pictures —
survives in the archived note.

## Commands

| | |
|---|---|
| `tan export --folder NAME` | copy a folder into a new round in the cwd |
| `tan status` | unchanged / edited / new / dropped / stale, per note |
| `tan diff [--open]` | changed notes, optionally as a Zed diff |

Rounds resolve to the current directory if it is a round, otherwise the single
`tan-*` directory beneath it; `--run` disambiguates.

## Develop

```bash
uv sync
uv run pytest            # no Notes needed; uses an in-memory backend
uv run pytest --live     # integration tests that write to Notes (archives only)
```

Integration tests are marked `live` and deselected by default.

## Licence

MIT.
