"""Live tests: read-only against the real Notes app, folder TEST only.

Run with ``pytest --live``. Nothing here writes to Notes — apply is not
implemented yet — and every test is pinned to the folder named TEST.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tidy_apple_notes.round import Round

pytestmark = pytest.mark.live


def test_export_reads_the_test_folder(live_folder, tmp_path: Path):
    run = Round.export(live_folder, parent=tmp_path)
    assert run.folder == live_folder == "TEST"
    assert run.notes, "TEST folder is empty"
    for name in ("before", "work", "images"):
        assert (run.path / name).is_dir()
    assert (run.path / "meta.json").exists()


def test_round_contains_no_generated_summary(live_folder, tmp_path: Path):
    run = Round.export(live_folder, parent=tmp_path)
    assert not (run.path / "index.md").exists(), "index.md was dropped as redundant"


def test_agents_document_is_byte_identical_across_rounds(live_folder, tmp_path: Path):
    first = Round.export(live_folder, parent=tmp_path)
    second = Round.export(live_folder, parent=tmp_path)
    assert first.path != second.path
    assert (first.path / "AGENTS.md").read_bytes() == (second.path / "AGENTS.md").read_bytes()


def test_status_of_a_fresh_export_is_all_unchanged(live_folder, tmp_path: Path):
    run = Round.export(live_folder, parent=tmp_path)
    states = {row.state for row in run.status()}
    assert states == {"unchanged"}, states


def test_every_work_file_has_exactly_one_slug(live_folder, tmp_path: Path):
    from tidy_apple_notes.round import read_front

    run = Round.export(live_folder, parent=tmp_path)
    for path in (run.path / "work").glob("*.md"):
        front, _ = read_front(path.read_text(encoding="utf-8"))
        assert list(front) == ["tan-slug"], path.name
        assert front["tan-slug"] in run.notes


def test_notes_are_untouched_by_export(live_folder, tmp_path: Path):
    from tidy_apple_notes.backend import AppScriptBackend

    backend = AppScriptBackend()
    before = {(n.id, n.title, n.modified) for n in backend.folder_notes(live_folder)}
    Round.export(live_folder, parent=tmp_path)
    after = {(n.id, n.title, n.modified) for n in backend.folder_notes(live_folder)}
    assert before == after
