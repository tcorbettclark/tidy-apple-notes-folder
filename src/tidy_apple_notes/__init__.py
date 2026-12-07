"""Tidy Apple Notes with an LLM, in a controlled way.

    from tidy_apple_notes import Round

    run = Round.export(folder="Ctrl Thinking")   # -> ./tan-working-<date>/
    rows = run.status()                          # unchanged | edited | new | dropped | stale
"""

from .backend import AppScriptBackend, NoteMeta, NotesBackend, NotesError
from .round import NoteStatus, Round, read_front, render_front

__version__ = "0.1.0"

__all__ = [
    "Round",
    "NoteStatus",
    "NoteMeta",
    "NotesBackend",
    "AppScriptBackend",
    "NotesError",
    "read_front",
    "render_front",
    "__version__",
]
