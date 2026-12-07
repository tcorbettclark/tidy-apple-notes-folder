"""A round: export a Notes folder to files, let something edit them, apply later.

The directory *is* the state. Nothing is held in memory between commands, so a
run survives restarts, editor crashes and agent sessions.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

from . import convert
from .backend import AppScriptBackend, NotesBackend, NotesError
from .names import is_archived, new_slug, safe_filename

RUN_PREFIX = "tan-working-"
APPLIED_PREFIX = "tan-applied-"
META_FILE = "meta.json"
DIRS = ("before", "work", "images")
WORK_AFTER = "../images/"


# --------------------------------------------------------------------- frontmatter


def read_front(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    try:
        meta = yaml.safe_load(text[4:end]) or {}
    except yaml.YAMLError:
        return {}, text
    if not isinstance(meta, dict):
        return {}, text
    return meta, text[end + 5 :]


def render_front(meta: dict, body: str) -> str:
    head = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).rstrip()
    body = body.lstrip("\n")
    return f"---\n{head}\n---\n\n{body}" if body else f"---\n{head}\n---\n"


def body_hash(text: str) -> str:
    import hashlib

    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()


# -------------------------------------------------------------------------- types


@dataclass
class NoteStatus:
    state: str  # unchanged | edited | new | dropped | stale | unknown
    title: str
    filename: str
    slug: str | None = None
    words: int = 0
    images: int = 0
    detail: str = ""

    @property
    def changed(self) -> bool:
        return self.state in {"edited", "new", "dropped"}


@dataclass
class Round:
    path: Path
    meta: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ properties

    @property
    def id(self) -> str:
        return self.meta.get("run", self.path.name)

    @property
    def folder(self) -> str:
        return self.meta.get("folder", "")

    @property
    def state(self) -> str:
        return self.meta.get("state", "working")

    @property
    def notes(self) -> dict:
        return self.meta.setdefault("notes", {})

    # -------------------------------------------------------------------- creation

    @classmethod
    def export(
        cls,
        folder: str,
        *,
        parent: Path | None = None,
        backend: NotesBackend | None = None,
        extract_images: bool = True,
    ) -> "Round":
        backend = backend or AppScriptBackend()
        parent = Path(parent or Path.cwd())
        run_id = datetime.now().strftime("%Y-%m-%dT%H%M")
        path = parent / f"{RUN_PREFIX}{run_id}"
        suffix = 1
        while path.exists():
            suffix += 1
            path = parent / f"{RUN_PREFIX}{run_id}-{suffix}"

        all_notes = backend.folder_notes(folder)
        if not all_notes:
            raise NotesError(f"folder {folder!r} has no notes")
        # Bodies are indexed against the whole folder, so fetch all of them and
        # then drop the archived ones.
        bodies = backend.bodies(folder, len(all_notes))

        meta = {
            "version": 1,
            "run": path.name[len(RUN_PREFIX) :],
            "folder": folder,
            "created": datetime.now().astimezone().isoformat(timespec="seconds"),
            "state": "working",
            "notes": {},
        }
        run = cls(path=path, meta=meta)
        for d in DIRS:
            (path / d).mkdir(parents=True, exist_ok=True)

        for note, html in zip(all_notes, bodies):
            if is_archived(note.title):
                continue
            run._add_note(note, html, extract_images)
        run.save()
        run._write_runbook()
        run._write_index()
        return run

    def _add_note(self, note, html: str, extract_images: bool) -> None:
        title = note.title or "untitled"
        stem = safe_filename(title)
        filename = f"{stem}.md"
        html = convert.strip_leading_h1(html)

        images: list[str] = []
        if extract_images:
            rel = f"{WORK_AFTER}{stem}/"
            html, images = convert.extract_inline_images(
                html, self.path / "images" / stem, rel
            )
        body = convert.html_to_md(html)

        slug = new_slug()
        (self.path / "before" / filename).write_text(body, encoding="utf-8")
        (self.path / "work" / filename).write_text(
            render_front({"tan-slug": slug}, body), encoding="utf-8"
        )
        self.notes[slug] = {
            "id": note.id,
            "title": title,
            "filename": filename,
            "created": note.created.isoformat(timespec="seconds"),
            "modified": note.modified.isoformat(timespec="seconds"),
            "images": images,
            "words": len(body.split()),
        }

    # ------------------------------------------------------------------- persistence

    def save(self) -> None:
        (self.path / META_FILE).write_text(
            json.dumps(self.meta, indent=1, ensure_ascii=False), encoding="utf-8"
        )

    @classmethod
    def open(cls, path: Path | str) -> "Round":
        path = Path(path).resolve()
        meta_file = path / META_FILE
        if not meta_file.exists():
            raise NotesError(f"not a round: {path} has no {META_FILE}")
        return cls(path=path, meta=json.loads(meta_file.read_text(encoding="utf-8")))

    @classmethod
    def find(cls, where: Path | str | None = None) -> "Round":
        """A round in ``where`` itself, or the single one beneath it."""
        where = Path(where or Path.cwd()).resolve()
        if (where / META_FILE).exists():
            return cls.open(where)
        dirs = sorted(p for p in where.iterdir() if p.is_dir() and (p / META_FILE).exists())
        dirs = [d for d in dirs if d.name.startswith(("tan-working-", APPLIED_PREFIX))]
        if not dirs:
            raise NotesError(f"no round here or in {where} (run `tan export` first)")
        if len(dirs) > 1:
            names = ", ".join(d.name for d in dirs)
            raise NotesError(f"several rounds here — pick one with --run: {names}")
        return cls.open(dirs[0])

    def mark(self, state: str) -> None:
        self.meta["state"] = state
        self.save()

    def mark_applied(self) -> Path:
        """working/ → applied/, so a second `apply` cannot happen by accident."""
        self.mark("applied")
        if self.path.name.startswith(RUN_PREFIX):
            target = self.path.with_name(self.path.name.replace(RUN_PREFIX, APPLIED_PREFIX, 1))
            if not target.exists():
                shutil.move(str(self.path), str(target))
                self.path = target
        return self.path

    # ---------------------------------------------------------------------- reading

    def status(self, *, backend: NotesBackend | None = None, live: bool = True) -> list[NoteStatus]:
        by_slug = {slug: n for slug, n in self.notes.items()}
        seen: set[str] = set()
        rows: list[NoteStatus] = []

        live_modified: dict[str, str] = {}
        if live:
            backend = backend or AppScriptBackend()
            for note in backend.folder_notes(self.folder):
                live_modified[note.id] = note.modified.isoformat(timespec="seconds")

        for path in sorted((self.path / "work").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            front, body = read_front(text)
            slug = front.get("tan-slug")
            words = len(body.split())
            images = len(convert.markdown_images(body))

            if not slug:
                rows.append(NoteStatus("new", path.stem, path.name, None, words, images,
                                       "no tan-slug — will be created"))
                continue
            seen.add(str(slug))
            entry = by_slug.get(str(slug))
            if entry is None:
                rows.append(NoteStatus("unknown", path.stem, path.name, str(slug), words,
                                       images, "slug not in meta.json"))
                continue
            before = self.path / "before" / entry["filename"]
            old = before.read_text(encoding="utf-8") if before.exists() else ""
            state = "unchanged" if body_hash(old) == body_hash(body) else "edited"
            detail = ""
            if live:
                now = live_modified.get(entry["id"])
                if now is None:
                    state, detail = "stale", "note no longer in Notes"
                elif now != entry["modified"]:
                    state, detail = "stale", f"changed in Notes ({now})"
            rows.append(NoteStatus(state, entry["title"], path.name, str(slug), words, images, detail))

        for slug, entry in by_slug.items():
            if slug not in seen:
                rows.append(NoteStatus("dropped", entry["title"], entry["filename"], slug,
                                       entry["words"], len(entry.get("images") or []),
                                       "work file removed — will be archived"))
        order = {"stale": 0, "edited": 1, "new": 2, "dropped": 3, "unknown": 4, "unchanged": 5}
        return sorted(rows, key=lambda r: (order.get(r.state, 9), r.title.lower()))

    # ------------------------------------------------------------------ documents

    def _write_index(self) -> None:
        rows = ["| Note | Words | Images |", "| --- | --- | --- |"]
        for entry in sorted(self.notes.values(), key=lambda e: e["title"].lower()):
            rows.append(f"| {entry['title']} | {entry['words']} | {len(entry.get('images') or [])} |")
        total_words = sum(e["words"] for e in self.notes.values())
        total_images = sum(len(e.get("images") or []) for e in self.notes.values())
        head = (
            f"# {self.folder}\n\n"
            f"{len(self.notes)} notes · {total_words} words · {total_images} images\n\n"
        )
        (self.path / "index.md").write_text(head + "\n".join(rows) + "\n", encoding="utf-8")

    def _write_runbook(self) -> None:
        (self.path / "RUNBOOK.md").write_text(RUNBOOK.format(folder=self.folder), encoding="utf-8")


RUNBOOK = """\
# Tidy round: {folder}

You are editing Markdown files that correspond one-to-one with notes in
Apple Notes, folder "{folder}". Nothing you do here touches Notes. When you are
finished, a human runs `tan status`, reviews the diff, and runs `tan apply`.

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
- **Formatting is lossy both ways.** Headings come back as bold text, checklists
  and highlights flatten, tables survive. Prefer plain prose and bullets.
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

`tan status` shows what you changed. `before/` holds the pristine export;
`tan diff --open` opens a two-pane diff in Zed.
"""


def resolve_backend(live: bool) -> NotesBackend | None:
    return AppScriptBackend() if live else None
