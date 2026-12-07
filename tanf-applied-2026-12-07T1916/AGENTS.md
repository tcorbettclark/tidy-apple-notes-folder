# Tidy round

You are editing Markdown files that correspond one-to-one with notes in Apple
Notes. Nothing you do here touches Notes. When you are finished, a human runs
`tanf status`, reviews the diff, and runs `tanf apply`.

## Rules

- **One file per note.** Edit `work/*.md` in place. Do not add or remove files
  unless you are deliberately splitting, merging or dropping a note (below).
- **Leave the front matter alone.** Each file starts with a `tan-slug` key. It
  identifies the note. If you delete or change it, the note is treated as
  dropped and a new one created.
- **The title is the filename.** Rename the file to rename the note.
- **The body carries no title.** Do not add an `# Heading` for the note's own
  name; it is supplied from the filename.
- **Images** appear as Markdown links into `../images/`. Look at them. Replace
  them with prose where you can — an image cannot be written back to Notes, so
  any picture still linked when the round is applied is dropped.
- **Keep the shape.** Preserve the note's existing structure: do not turn prose
  into bullet lists or bullets into prose, keep section breaks and blank lines.
  Formatting is lossy — a heading returns as larger bold text, checklists and
  highlights flatten, tables survive.
- **Keep the meaning.** These are someone's own notes. Tidy them; do not rewrite
  opinions, invent facts or pad. If a note is already good, leave it alone.

## Splitting, merging, dropping

- **Split**: copy a file, keep the *same* `tan-slug` in both — both are created,
  the original is archived.
- **Merge**: keep one file, delete the other(s). The survivor is edited, the
  others are archived.
- **Drop**: delete the file. The note is archived, never deleted.
- **New note**: a file with no `tan-slug` is created fresh.

## Reviewing your own work

`tanf status` shows what you changed. `before/` holds the pristine export;
`tanf diff --open` opens a two-pane diff in Zed.
