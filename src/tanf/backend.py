"""Talking to Notes.app, behind a protocol so the rest can be tested without it.

The write surface is deliberately two calls: ``create`` and ``rename``. There is
no delete, no move, no folder creation — the tool cannot reorganise your Notes,
only add notes to the folder you asked about and rename notes within it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

BUFFER_ERROR = "-1741"  # Apple Event reply buffer overflow on large notes
SYSTEM_FOLDERS = {"Recently Deleted", "Recently deleted"}


class NotesError(RuntimeError):
    """Anything that stops us talking to Notes."""


@dataclass
class NoteMeta:
    id: str
    title: str
    created: datetime
    modified: datetime


class NotesBackend(Protocol):
    def folder_notes(self, folder: str) -> list[NoteMeta]:
        """Every note directly in ``folder``, in a stable order."""

    def bodies(self, folder: str, count: int) -> list[str]:
        """Every body in ``folder``, aligned with ``folder_notes``."""

    def create(self, folder: str, html: str) -> str:
        """Create a note from a body whose first line is the title; return its id.

        The title is not passed separately: Notes derives the note's name from the
        leading ``<h1>``, and supplying both stores the title twice.
        """

    def rename(self, note_id: str, title: str) -> None:
        """Rename a note in place."""

    def body_of(self, folder: str, note_id: str) -> str:
        """The HTML body of one note — used by `verify` to read back what landed."""


class AppScriptBackend:
    """The real thing. Requires macOS, Notes.app and Automation permission."""

    def __init__(self) -> None:
        try:
            from appscript import app
        except ImportError as exc:  # pragma: no cover - macOS only
            raise NotesError("appscript is not available (this tool needs macOS)") from exc
        try:
            self._app = app("Notes")
            self._app.name()
        except Exception as exc:  # noqa: BLE001
            raise NotesError(f"could not talk to Notes.app: {exc}") from exc

    # ------------------------------------------------------------------ helpers

    def _folder(self, name: str):
        refs = [f for f in self._app.folders() if f.name() == name]
        if not refs:
            available = sorted(f.name() for f in self._app.folders())
            raise NotesError(f"no folder named {name!r}; have: {', '.join(available)}")
        if len(refs) > 1:
            raise NotesError(
                f"{len(refs)} folders named {name!r}; sub-folders are not supported"
            )
        return refs[0]

    def _note_refs(self, folder: str) -> dict[str, object]:
        ref = self._folder(folder)
        return {nid: ref.notes[i + 1] for i, nid in enumerate(ref.notes.id())}

    # ------------------------------------------------------------------- reading

    def folder_notes(self, folder: str) -> list[NoteMeta]:
        ref = self._folder(folder)
        names = ref.notes.name()
        ids = ref.notes.id()
        created = ref.notes.creation_date()
        modified = ref.notes.modification_date()
        return [
            NoteMeta(id=ids[i], title=names[i], created=created[i], modified=modified[i])
            for i in range(len(ids))
        ]

    def bodies(self, folder: str, count: int) -> list[str]:
        """Fetch bodies in chunks that halve on Apple Event buffer overflow.

        One container-wide read overflows (``-1741``) on a large vault, and a
        single pathological note can still need a chunk size of one.
        """
        ref = self._folder(folder)
        out: list[str] = []
        chunk = 5
        i = 0
        while i < count:
            j = min(i + chunk, count)
            try:
                got = ref.notes[i + 1 : j].body()
            except Exception as exc:  # noqa: BLE001
                if BUFFER_ERROR in str(exc) and chunk > 1:
                    chunk = max(1, chunk // 2)
                    continue
                raise NotesError(f"could not read bodies: {exc}") from exc
            out.extend(got)
            i = j
        return out

    # ------------------------------------------------------------------- writing

    def create(self, folder: str, html: str) -> str:
        from appscript import k

        ref = self._folder(folder)
        note = ref.make(new=k.note, with_properties={k.body: html})
        return note.id()

    def body_of(self, folder: str, note_id: str) -> str:
        refs = self._note_refs(folder)
        if note_id not in refs:
            raise NotesError(f"note {note_id} not found in {folder!r}")
        return refs[note_id].body()

    def rename(self, note_id: str, title: str) -> None:
        for folder in self._app.folders():
            if folder.name() in SYSTEM_FOLDERS:
                continue
            refs = self._note_refs(folder.name())
            if note_id in refs:
                refs[note_id].name.set(title)
                return
        raise NotesError(f"note {note_id} not found (deleted in Notes.app?)")
