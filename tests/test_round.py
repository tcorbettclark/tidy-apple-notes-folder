"""Round behaviour, against an in-memory backend so no Notes are harmed."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pytest

from tidy_apple_notes.backend import NoteMeta
from tidy_apple_notes.round import Round, read_front

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


@dataclass
class FakeNote:
    id: str
    title: str
    body: str
    created: datetime = field(default_factory=lambda: datetime(2024, 1, 1))
    modified: datetime = field(default_factory=lambda: datetime(2024, 1, 2))


class FakeBackend:
    def __init__(self, notes: list[FakeNote], folder: str = "Ctrl Thinking"):
        self.folder_name = folder
        self.notes = notes
        self.created: list[tuple[str, str]] = []
        self.renamed: list[tuple[str, str]] = []

    def folder_notes(self, folder: str) -> list[NoteMeta]:
        assert folder == self.folder_name, folder
        return [NoteMeta(n.id, n.title, n.created, n.modified) for n in self.notes]

    def bodies(self, folder: str, count: int) -> list[str]:
        return [n.body for n in self.notes][:count]

    def create(self, folder: str, title: str, html: str) -> str:
        self.created.append((title, html))
        return f"new-{len(self.created)}"

    def rename(self, note_id: str, title: str) -> None:
        self.renamed.append((note_id, title))

    def live(self, note_id: str) -> FakeNote:
        return next(n for n in self.notes if n.id == note_id)


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend([
        FakeNote("id-1", "Alpha", "<h1>Alpha</h1><div>first note</div>"),
        FakeNote("id-2", "Beta",
                 f"<h1>Beta</h1><div>second</div><div><img src='data:image/png;base64,{PNG}'></div>"),
    ])


def test_export_writes_the_round(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert run.path.name.startswith("tan-working-")
    for name in ("before", "work", "images", "meta.json", "AGENTS.md"):
        assert (run.path / name).exists()
    assert len(run.notes) == 2
    assert (run.path / "work" / "Alpha.md").exists()
    assert (run.path / "work" / "Beta.md").exists()


def test_work_files_carry_one_slug_and_before_has_no_frontmatter(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    front, body = read_front((run.path / "work" / "Alpha.md").read_text())
    assert list(front) == ["tan-slug"]
    assert front["tan-slug"] in run.notes
    assert body.strip() == "first note"
    assert (run.path / "before" / "Alpha.md").read_text().strip() == "first note"


def test_images_are_extracted_and_linked(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    work = (run.path / "work" / "Beta.md").read_text()
    assert "../images/Beta/" in work
    assert (run.path / "images" / "Beta").is_dir()
    assert len(list((run.path / "images" / "Beta").iterdir())) == 1


def test_archived_notes_are_excluded(tmp_path: Path):
    backend = FakeBackend([
        FakeNote("id-1", "Live", "<h1>Live</h1><div>keep me</div>"),
        FakeNote("id-2", "[tan-archived 2026-01-01T0000] Old", "<h1>Old</h1><div>skip me</div>"),
        FakeNote("id-3", "[tan-pytest-archived 2026-01-01T0000] T", "<h1>T</h1><div>skip</div>"),
    ])
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert [n["title"] for n in run.notes.values()] == ["Live"]


def test_status_starts_unchanged(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert {r.state for r in run.status(backend=backend)} == {"unchanged"}


def test_editing_a_work_file_is_reported(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    path = run.path / "work" / "Alpha.md"
    path.write_text(path.read_text().replace("first note", "first note, tidied"))
    rows = {r.title: r for r in run.status(backend=backend)}
    assert rows["Alpha"].state == "edited"
    assert rows["Beta"].state == "unchanged"


def test_deleting_a_work_file_is_a_drop(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Beta.md").unlink()
    rows = {r.title: r for r in run.status(backend=backend)}
    assert rows["Beta"].state == "dropped"
    assert rows["Alpha"].state == "unchanged"


def test_a_file_without_a_slug_is_new(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Gamma.md").write_text("brand new\n")
    rows = {r.title: r for r in run.status(backend=backend)}
    assert rows["Gamma"].state == "new"


def test_renaming_a_work_file_is_not_a_drop(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Alpha.md").rename(run.path / "work" / "Alpha renamed.md")
    rows = {r.title: r for r in run.status(backend=backend)}
    # matched by slug, so it is still the same note — and a rename is a change
    assert "Alpha" in rows and rows["Alpha"].state == "renamed"
    assert not any(r.state == "dropped" for r in rows.values())


def test_a_note_changed_in_notes_reads_as_stale(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    backend.live("id-1").modified = datetime(2026, 12, 7, 9, 0)
    rows = {r.title: r for r in run.status(backend=backend)}
    assert rows["Alpha"].state == "stale"
    assert "changed in Notes" in rows["Alpha"].detail


def test_offline_status_ignores_notes(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    backend.live("id-1").modified = datetime(2026, 12, 7, 9, 0)
    assert {r.state for r in run.status(live=False)} == {"unchanged"}


def test_mark_applied_renames_the_directory(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    moved = run.mark_applied()
    assert moved.name.startswith("tan-applied-")
    assert moved.exists() and "tan-working" not in moved.name
    assert Round.open(moved).state == "applied"


def test_find_locates_the_only_round(tmp_path: Path):
    Round.export("Ctrl Thinking", parent=tmp_path, backend=FakeBackend(
        [FakeNote("id-1", "A", "<h1>A</h1><div>x</div>")]))
    assert Round.find(tmp_path).folder == "Ctrl Thinking"


def test_no_index_file_is_written(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert not (run.path / "index.md").exists()


def test_agents_document_is_fixed_not_interpolated(backend, tmp_path: Path):
    first = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    second = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert (first.path / "AGENTS.md").read_bytes() == (second.path / "AGENTS.md").read_bytes()
    assert first.folder not in (first.path / "AGENTS.md").read_text()


def test_a_folder_name_with_braces_does_not_break_export(tmp_path: Path):
    backend = FakeBackend([FakeNote("id-1", "A", "<h1>A</h1><div>x</div>")], folder="A{B}")
    run = Round.export("A{B}", parent=tmp_path, backend=backend)
    assert run.folder == "A{B}"
    assert (run.path / "AGENTS.md").exists()


# ------------------------------------------------------------------ apply and undo


def _edit(run, title: str, new_text: str) -> None:
    path = run.path / "work" / f"{title}.md"
    path.write_text(path.read_text().replace(new_text[0], new_text[1]), encoding="utf-8")


def test_apply_creates_and_archives(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "first note, tidied"))
    result = run.apply(backend=backend)

    assert result.dry_run is False and result.ok
    assert [c.title for c in result.creates] == ["Alpha"]
    assert [a.title for a in result.archives] == ["Alpha"]
    assert backend.created[0][0] == "Alpha"
    assert backend.created[0][1].startswith("<h1>Alpha</h1>")
    assert "first note, tidied" in backend.created[0][1]
    assert backend.renamed == [("id-1", "[tan-archived 2025-01-01T0000] Alpha")] or \
        backend.renamed[0][1].startswith("[tan-archived ")


def test_apply_only_touches_changed_notes(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    run.apply(backend=backend)
    titles = [t for t, _ in backend.created]
    assert titles == ["Alpha"]              # Beta untouched, though it has an image
    assert all("id-2" not in pair for pair in backend.renamed)


def test_apply_dry_run_writes_nothing(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    result = run.apply(dry_run=True, backend=backend)
    assert result.dry_run is True
    assert len(result.creates) == 1 and len(result.archives) == 1
    assert backend.created == [] and backend.renamed == []
    assert run.state == "working"


def test_apply_aborts_wholesale_on_a_stale_note(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    backend.live("id-2").modified = datetime(2026, 12, 7, 9, 0)
    result = run.apply(backend=backend)
    assert result.aborted and "Beta" in result.aborted
    assert backend.created == [] and backend.renamed == []
    assert run.state == "working"


def test_apply_marks_and_renames_the_round(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    run.apply(backend=backend)
    assert run.state == "applied"
    assert run.path.name.startswith("tan-applied-")
    assert Round.open(run.path).state == "applied"


def test_apply_refuses_a_second_time(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    run.apply(backend=backend)
    import pytest as _pytest
    from tidy_apple_notes.backend import NotesError
    with _pytest.raises(NotesError):
        run.apply(backend=backend)


def test_apply_strips_images_from_the_created_note(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Beta", ("second", "second, tidied"))
    run.apply(backend=backend)
    html = dict((t, h) for t, h in backend.created)["Beta"]
    assert "data:image" not in html and "images/" not in html


def test_apply_creates_a_note_for_a_file_with_no_slug(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Gamma.md").write_text("brand new note\n")
    result = run.apply(backend=backend)
    assert [c.title for c in result.creates if c.slug is None] == ["Gamma"]
    assert dict((t, h) for t, h in backend.created)["Gamma"].startswith("<h1>Gamma</h1>")


def test_apply_archives_a_dropped_note_without_creating(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Beta.md").unlink()
    result = run.apply(backend=backend)
    assert [a.title for a in result.archives] == ["Beta"]
    assert backend.created == []


def test_nothing_to_do_when_nothing_changed(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    result = run.apply(backend=backend)
    assert result.nothing_to_do and result.ok
    assert backend.created == [] and backend.renamed == []
    assert run.state == "working"


def test_stored_title_wins_when_the_filename_is_unchanged(backend, tmp_path: Path):
    backend = FakeBackend([FakeNote("id-9", "A/B test", "<h1>A/B test</h1><div>x</div>")])
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert (run.path / "work" / "A-B test.md").exists()      # / cannot live in a filename
    _edit(run, "A-B test", ("x", "y"))
    run.apply(backend=backend)
    assert backend.created[0][0] == "A/B test"               # title survives intact


def test_renaming_a_work_file_renames_the_note(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    path = run.path / "work" / "Alpha.md"
    path.rename(run.path / "work" / "Alpha Prime.md")
    run.apply(backend=backend)
    assert backend.created[0][0] == "Alpha Prime"


def test_undo_restores_originals_and_renames_creations(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    run.apply(backend=backend)
    created_id = "new-1"
    result = run.undo(backend=backend)

    assert result.restored == ["Alpha"]
    assert result.renamed and result.renamed[0].startswith("[tan-undone ")
    pairs = dict(backend.renamed)
    assert pairs["id-1"] == "Alpha"                          # archive undone
    assert pairs[created_id].startswith("[tan-undone ")
    assert run.state == "undone"


def test_undo_requires_an_applied_round(backend, tmp_path: Path):
    run = Round.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    import pytest as _pytest
    from tidy_apple_notes.backend import NotesError
    with _pytest.raises(NotesError):
        run.undo(backend=backend)
