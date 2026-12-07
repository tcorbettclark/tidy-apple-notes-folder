"""A round: export a Notes folder to files, let something edit them, apply later.

The directory *is* the state. Nothing is held in memory between commands, so a
run survives restarts, editor crashes and agent sessions.
"""

from __future__ import annotations

import difflib
import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

from . import convert
from .backend import AppScriptBackend, NotesBackend, NotesError
from .names import archive_title, is_generated, new_slug, safe_filename

RUN_PREFIX = "tanf-working-"
APPLIED_PREFIX = "tanf-applied-"
META_FILE = "meta.json"
AGENTS_FILE = "AGENTS.md"
APPLIED_LOG = "applied.jsonl"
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
        return self.state in {"edited", "renamed", "new", "dropped"}


@dataclass
class PlannedCreate:
    slug: str | None
    title: str
    filename: str
    sources: list[str] = field(default_factory=list)
    words: int = 0
    reason: str = "edited"      # edited | renamed | new | reformat


@dataclass
class PlannedArchive:
    slug: str
    note_id: str
    title: str
    new_title: str
    reason: str = "edited"      # edited | renamed | dropped | reformat


@dataclass
class ApplyResult:
    dry_run: bool = True
    creates: list[PlannedCreate] = field(default_factory=list)
    archives: list[PlannedArchive] = field(default_factory=list)
    aborted: str | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def nothing_to_do(self) -> bool:
        return not self.creates and not self.archives

    @property
    def ok(self) -> bool:
        return self.aborted is None and not self.errors


@dataclass
class UndoResult:
    restored: list[str] = field(default_factory=list)
    renamed: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class Folder:
    path: Path
    meta: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ properties

    @property
    def id(self) -> str:
        return self.meta.get("run", self.path.name)

    @property
    def name(self) -> str:
        """The Notes folder this working directory is a copy of."""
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
    ) -> "Folder":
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
            if is_generated(note.title):
                continue
            run._add_note(note, html, extract_images)
        run.save()
        run._write_agents()
        return run

    def _add_note(self, note, html: str, extract_images: bool) -> None:
        title = note.title or "untitled"
        stem = safe_filename(title)
        filename = f"{stem}.md"
        html = convert.strip_title(html, title)
        losses = convert.carry_over(html)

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
            **({"losses": losses} if losses else {}),
        }

    # ------------------------------------------------------------------- persistence

    def save(self) -> None:
        (self.path / META_FILE).write_text(
            json.dumps(self.meta, indent=1, ensure_ascii=False), encoding="utf-8"
        )

    @classmethod
    def open(cls, path: Path | str) -> "Folder":
        path = Path(path).resolve()
        meta_file = path / META_FILE
        if not meta_file.exists():
            raise NotesError(f"not a round: {path} has no {META_FILE}")
        return cls(path=path, meta=json.loads(meta_file.read_text(encoding="utf-8")))

    @classmethod
    def find(cls, where: Path | str | None = None) -> "Folder":
        """A round in ``where`` itself, or the single one beneath it."""
        where = Path(where or Path.cwd()).resolve()
        if (where / META_FILE).exists():
            return cls.open(where)
        dirs = sorted(p for p in where.iterdir() if p.is_dir() and (p / META_FILE).exists())
        dirs = [d for d in dirs if d.name.startswith(("tanf-working-", APPLIED_PREFIX))]
        if not dirs:
            raise NotesError(f"no round here or in {where} (run `tanf export` first)")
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
            for note in backend.folder_notes(self.name):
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
            if body_hash(old) != body_hash(body):
                state = "edited"
            elif path.name != entry["filename"]:
                state = "renamed"       # the filename is the title, so this is a change
            else:
                state = "unchanged"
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
        order = {"stale": 0, "edited": 1, "renamed": 2, "new": 3, "dropped": 4,
                 "unknown": 5, "unchanged": 6}
        return sorted(rows, key=lambda r: (order.get(r.state, 9), r.title.lower()))

    # ---------------------------------------------------------------------- writing

    def apply(self, *, dry_run: bool = False, backend: NotesBackend | None = None) -> "ApplyResult":
        """Create every note in the round afresh, and archive the originals.

        Every note is re-created, not only the edited ones: the round trip is
        itself the point, normalising formatting even when nobody touched a file.
        A note that changed in Notes since export aborts the whole round before a
        single write.
        """
        if self.state == "applied":
            raise NotesError(f"{self.path.name} has already been applied")
        backend = backend or AppScriptBackend()
        result = self._plan(self.status(backend=backend, live=True))
        if dry_run or result.aborted or result.nothing_to_do:
            return result

        result.dry_run = False
        stamp = self.meta.get("run", "")
        self._write_plan(result)
        for item in result.creates:
            try:
                title, html = self._payload(item.filename)
                new_id = backend.create(self.name, html)
                self._log(action="create", slug=item.slug, title=title, id=new_id,
                          sources=item.sources)
            except Exception as exc:  # noqa: BLE001
                result.errors.append(f"create {item.filename}: {exc}")
        for item in result.archives:
            try:
                backend.rename(item.note_id, item.new_title)
                self._log(action="archive", slug=item.slug, id=item.note_id,
                          before=item.title, after=item.new_title)
            except Exception as exc:  # noqa: BLE001
                result.errors.append(f"archive {item.title}: {exc}")
        if not result.errors:
            self.mark_applied()
        return result

    def undo(self, *, backend: NotesBackend | None = None) -> "UndoResult":
        """Put the notes back. Creations are renamed, never deleted."""
        if self.state != "applied":
            raise NotesError(f"{self.path.name} is {self.state}, not applied; nothing to undo")
        backend = backend or AppScriptBackend()
        stamp = self.meta.get("run", "")
        result = UndoResult()
        for entry in reversed(self._read_log()):
            try:
                if entry["action"] == "create":
                    new_title = archive_title(entry["title"], stamp, kind="undone")
                    backend.rename(entry["id"], new_title)
                    result.renamed.append(new_title)
                elif entry["action"] == "archive":
                    backend.rename(entry["id"], entry["before"])
                    result.restored.append(entry["before"])
            except Exception as exc:  # noqa: BLE001
                result.errors.append(f"{entry.get('title') or entry.get('before')}: {exc}")
        self.mark("undone")
        return result

    def verify(self, *, backend: NotesBackend | None = None) -> "VerifyReport":
        """Read the created notes back and compare them with what was sent.

        Closes the loop the rest of the tool cannot see: what Notes actually
        stored, as opposed to what we asked it to store.
        """
        entries = [e for e in self._read_log() if e.get("action") == "create"]
        if not entries:
            raise NotesError(f"{self.path.name} has no applied creations to verify")
        backend = backend or AppScriptBackend()
        report = VerifyReport()
        for entry in entries:
            expected_path = self._work_file_for(entry.get("slug"))
            if expected_path is None:
                report.checks.append(NoteCheck(entry["title"], "missing",
                                               "work file no longer present"))
                continue
            _, body = read_front(expected_path.read_text(encoding="utf-8"))
            expected = _normalise(convert.strip_images(body))
            try:
                live = backend.body_of(self.name, entry["id"])
            except Exception as exc:  # noqa: BLE001
                report.checks.append(NoteCheck(entry["title"], "missing", str(exc)[:120]))
                continue
            actual = _normalise(convert.html_to_md(convert.strip_title(live, entry["title"])))
            if actual == expected:
                report.checks.append(NoteCheck(entry["title"], "identical"))
                continue
            same_words = _words(actual) == _words(expected)
            diff = "\n".join(
                list(
                    difflib.unified_diff(
                        expected.splitlines(), actual.splitlines(),
                        fromfile="sent", tofile="stored", lineterm="", n=1,
                    )
                )[:40]
            )
            report.checks.append(
                NoteCheck(
                    entry["title"],
                    "formatting" if same_words else "differs",
                    "same words, different markup" if same_words else "content differs",
                    diff,
                )
            )
        return report

    def _work_file_for(self, slug: str | None) -> Path | None:
        if not slug:
            # a new note: find the work file with no slug whose stem matches
            for path in (self.path / "work").glob("*.md"):
                front, _ = read_front(path.read_text(encoding="utf-8"))
                if not front.get("tan-slug"):
                    return path
            return None
        for path in (self.path / "work").glob("*.md"):
            front, _ = read_front(path.read_text(encoding="utf-8"))
            if str(front.get("tan-slug") or "") == str(slug):
                return path
        return None

    def _plan(self, rows: list[NoteStatus]) -> "ApplyResult":
        result = ApplyResult(dry_run=True)
        blocked = [r for r in rows if r.state in {"stale", "unknown"}]
        if blocked:
            names = ", ".join(r.title for r in blocked)
            result.aborted = f"{len(blocked)} note(s) cannot be applied: {names}"
            return result
        stamp = self.meta.get("run", "")
        for row in rows:
            entry = self.notes.get(row.slug) if row.slug else None
            reason = {"edited": "edited", "renamed": "renamed", "new": "new"}.get(
                row.state, "reformat"
            )
            if row.state == "dropped":
                if entry:
                    result.archives.append(
                        PlannedArchive(slug=row.slug, note_id=entry["id"], title=entry["title"],
                                       new_title=archive_title(entry["title"], stamp),
                                       reason="dropped")
                    )
                continue
            sources = [entry["id"]] if entry else []
            result.creates.append(
                PlannedCreate(slug=row.slug, title=row.title, filename=row.filename,
                              sources=sources, words=row.words, reason=reason)
            )
            if entry:
                result.archives.append(
                    PlannedArchive(slug=row.slug, note_id=entry["id"], title=entry["title"],
                                   new_title=archive_title(entry["title"], stamp), reason=reason)
                )
        return result

    def _payload(self, filename: str) -> tuple[str, str]:
        """The title and the HTML body to send to Notes for one work file."""
        path = self.path / "work" / filename
        front, body = read_front(path.read_text(encoding="utf-8"))
        # front matter is followed by one blank line; it is not part of the body
        body = body.strip("\n")
        entry = self.notes.get(str(front.get("tan-slug") or ""))
        # The filename is the title, unless it has not been renamed — in which case
        # the stored title wins, so a title the filesystem could not represent
        # (one containing "/", say) survives the round trip.
        title = entry["title"] if entry and entry["filename"] == filename else path.stem
        return title, convert.note_html(title, convert.md_to_html(convert.strip_images(body)))

    def _write_plan(self, result: "ApplyResult") -> None:
        payload = {
            "written": datetime.now().astimezone().isoformat(timespec="seconds"),
            "creates": [c.__dict__ for c in result.creates],
            "archives": [a.__dict__ for a in result.archives],
        }
        (self.path / "plan.json").write_text(
            json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8"
        )

    def _log(self, **entry) -> None:
        entry = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), **entry}
        with (self.path / APPLIED_LOG).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _read_log(self) -> list[dict]:
        path = self.path / APPLIED_LOG
        if not path.exists():
            return []
        out = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
        return out

    # ------------------------------------------------------------------ documents

    def _write_agents(self) -> None:
        """A fixed document: byte-identical in every round, so it can be reviewed once.

        Deliberately free of interpolation — a folder named ``A{B}`` must not be
        able to break the export, and nothing note-specific belongs in here. The
        folder name lives in meta.json.
        """
        (self.path / AGENTS_FILE).write_text(AGENTS_DOC, encoding="utf-8")


AGENTS_DOC = """\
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
"""


def resolve_backend(live: bool) -> NotesBackend | None:
    return AppScriptBackend() if live else None


# ------------------------------------------------------------------------ verify


def _normalise(text: str) -> str:
    """Both sides of a read-back comparison, made comparable.

    Notes has no heading style, so a heading sent as ``## Foo`` returns as bold
    text; mapping headings to bold on the expected side stops that showing up as
    a content difference.
    """
    out: list[str] = []
    blank = False
    for line in text.splitlines():
        line = line.rstrip()
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            line = f"**{m.group(1).strip()}**"
        if not line.strip():
            if blank:
                continue
            blank = True
        else:
            blank = False
        out.append(line)
    return "\n".join(out).strip()


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text)


@dataclass
class NoteCheck:
    title: str
    status: str  # identical | formatting | differs | missing
    detail: str = ""
    diff: str = ""


@dataclass
class VerifyReport:
    checks: list[NoteCheck] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(c.status in {"identical", "formatting"} for c in self.checks)

    @property
    def problems(self) -> list[NoteCheck]:
        return [c for c in self.checks if c.status in {"differs", "missing"}]
