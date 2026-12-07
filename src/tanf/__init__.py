"""Tidy Apple Notes with an LLM, in a controlled way.

    from tanf import Folder

    run = Folder.export(folder="Ctrl Thinking")   # -> ./tanf-working-<date>/
    rows = run.status()                          # unchanged | edited | new | dropped | stale
"""

from .backend import AppScriptBackend, NoteMeta, NotesBackend, NotesError
from .folder import (
    NoteCheck,
    VerifyReport,
    ApplyResult,
    NoteStatus,
    PlannedArchive,
    PlannedCreate,
    Folder,
    UndoResult,
    read_front,
    render_front,
)

__version__ = "0.1.0"

__all__ = [
    "Folder",
    "NoteStatus",
    "ApplyResult",
    "UndoResult",
    "NoteCheck",
    "VerifyReport",
    "PlannedCreate",
    "PlannedArchive",
    "NoteMeta",
    "NotesBackend",
    "AppScriptBackend",
    "NotesError",
    "read_front",
    "render_front",
    "__version__",
]
