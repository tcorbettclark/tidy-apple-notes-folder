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
    # matched by slug, so it is still the same note
    assert "Alpha" in rows and rows["Alpha"].state == "unchanged"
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
