"""Filenames, slugs, and archive titles.

macOS filenames may contain any character except ``/`` and NUL (the Windows
character set has no bearing here), so a title only needs sanitising when it
contains a path separator. Titles are otherwise used verbatim: the filename *is*
the note title.
"""

from __future__ import annotations

import re
import secrets

# "[tanf-archived 2026-12-07T1530] Foo", "[tan-pytest-archived …] Foo",
# "[tanf-undone …] Foo" — every title the tool generates for its own bookkeeping.
GENERATED_RE = re.compile(r"^\[tanf?-(?:[\w]+-)?(?:archived|undone)\b")

MAX_STEM = 180


def safe_filename(title: str) -> str:
    """A title as a legal macOS filename stem: only ``/`` and NUL are illegal."""
    stem = (title or "").replace("/", "-").replace("\x00", "").strip()
    stem = stem.strip(".").strip()
    if len(stem) > MAX_STEM:
        stem = stem[:MAX_STEM].rstrip(" .")
    return stem or "untitled"


def is_generated(title: str) -> bool:
    """True for titles `tanf` created itself: archived notes and undone creations."""
    return bool(GENERATED_RE.match(title or ""))


def stamp_now(prefix: int = 0) -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%dT%H%M")


def archive_title(title: str, stamp: str, kind: str = "archived") -> str:
    """``kind="archived"`` → ``[tanf-archived 2026-12-07T1530] Foo``."""
    return f"[tanf-{kind} {stamp}] {title}"


def new_slug() -> str:
    """Opaque token linking a work file to a note id in meta.json."""
    return secrets.token_hex(4)
