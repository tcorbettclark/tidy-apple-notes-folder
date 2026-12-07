# tanf

Tidy an Apple Notes folder with an LLM, in a controlled way.

Install `tidy-apple-notes-folder`; you get the `tanf` command. It copies a folder
of notes out to Markdown files so an agent (or you, in Zed) can tidy them, and
later writes the result back. It never deletes anything:
notes you replace are renamed `[tanf-archived <date>] …` and left in place for
you to remove when you are satisfied.

```bash
pipx install tidy-apple-notes-folder
cd ~/somewhere
tanf export --folder "Ctrl Thinking"     # -> ./tanf-working-2026-12-07T1530/
$EDITOR tanf-working-*/work/*.md
tanf status                              # what changed
tanf diff --open                         # two-pane diff in Zed
```

**Status: `export`, `status`, `diff`, `apply`, `undo` and `verify` all work.**

## What a round looks like

```
tanf-working-2026-12-07T1530/
  AGENTS.md                  fixed instructions, auto-loaded by agents
  meta.json                  slug -> note id, title, timestamps
  before/Alpha.md            pristine export (the diff target)
  work/Alpha.md              the editable copy, with one `tan-slug` key
  images/Beta/1-…png         pictures, linked from work/ as ../images/…
```

## Design rules

- **The write surface is two calls:** create a note, rename a note. `tanf` never
  deletes a note, never moves one, and never creates, renames or deletes a
  folder. Replaced notes are archived in place:
  `[tanf-archived 2026-12-07T1530] Original title`.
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
| `tanf export --folder NAME` | copy a folder into a new round in the cwd |
| `tanf status` | unchanged / edited / new / dropped / stale, per note |
| `tanf diff [--open]` | changed notes, optionally as a Zed diff |
| `tanf apply [--dry-run]` | re-create every note, archive the originals |
| `tanf undo` | restore the originals, rename the creations `[tanf-undone …]` |
| `tanf verify` | read the created notes back and compare with what was sent |

Working directories resolve to the current directory if it is a round, otherwise the single
`tan-*` directory beneath it; `--run` disambiguates.

## Applying

`tanf apply --dry-run` prints exactly what would happen, separating notes you
(or an agent) edited from notes re-created only to normalise their formatting.
`tanf apply` then does it, all of it or none of it:

1. any note that changed in Notes since the export aborts the whole round, so you
   never get a half-applied folder;
2. **every** note in the round becomes a new note in the same folder, with images
   replaced by their alt text — including notes nobody edited, because
   re-normalising their formatting is half the point;
3. each original is renamed `[tanf-archived <date>] …`, in place, keeping its
   images;
4. the round is marked applied and its directory renamed `tanf-applied-…`.

A file renamed since export renames the note; a file deleted means "archive this
note"; a file with no `tan-slug` is a new note. That is the whole of split, merge
and drop.

`tanf verify` closes the loop: it reads each created note back out of Notes,
converts it to Markdown and compares it with the file that was sent. Differences
are classified as *formatting* (same words, different markup — headings become
bold text because Notes has no heading style) or *differs* (the content really
did change), with a unified diff. That check is how a bug was caught where the
note title was being written twice.

`tanf undo` reverses it: originals get their names back, and the notes `apply`
created are renamed `[tanf-undone <date>] …` and left for you to delete in Notes.
Nothing is ever deleted by this tool, and no folder is ever created, renamed,
moved or removed.

## Develop

```bash
uv sync
uv run pytest               # no Notes needed; uses an in-memory backend
uv run pytest --live        # read-only against the real Notes app, folder TEST only
uv run pytest --live-write  # also apply/undo in TEST; leaves [tanf-undone …] notes behind
```

Live tests are marked `live` (or `live_write`) and deselected by default. They
refuse to run against any folder other than `TEST`.

## Naming

The PyPI package is `tidy-apple-notes-folder`; the command and import are `tanf`
— the same split as `beautifulsoup4`/`bs4` and `Pillow`/`PIL`. The distribution
name says what it does; the short name is what you type.

## Licence

MIT.
