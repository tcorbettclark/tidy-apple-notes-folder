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


@pytest.mark.live_write
def test_apply_and_undo_round_trip(live_folder, tmp_path: Path):
    """The whole loop, against TEST. Leaves one `[tan-undone …]` note behind:
    the tool never deletes, so cleanup is the operator's."""
    from tidy_apple_notes.backend import AppScriptBackend

    backend = AppScriptBackend()
    run = Round.export(live_folder, parent=tmp_path)
    target = min(run.notes.values(), key=lambda n: n["words"])["filename"]
    work = run.path / "work" / target
    work.write_text(work.read_text(encoding="utf-8") + "\n- tidied by the round\n", encoding="utf-8")
    title = work.stem

    before = {n.title for n in backend.folder_notes(live_folder)}
    result = run.apply(backend=backend)
    assert result.ok, result.aborted or result.errors
    after = {n.title for n in backend.folder_notes(live_folder)}

    archived = {n for n in after - before if n.startswith("[tan-archived ")}
    assert len(result.creates) == len(result.archives) == 1
    assert archived and title in next(iter(archived))

    undo = run.undo(backend=backend)
    assert undo.restored == [title]
    assert undo.renamed and undo.renamed[0].startswith("[tan-undone ")
    assert title in {x.title for x in backend.folder_notes(live_folder)}
