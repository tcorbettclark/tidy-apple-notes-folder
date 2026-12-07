"""Folder behaviour, against an in-memory backend so no Notes are harmed."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pytest

from tanf.backend import NoteMeta
from tanf.folder import Folder, read_front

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

    def create(self, folder: str, html: str) -> str:
        title = re.search(r"<h1>(.*?)</h1>", html)
        title = title.group(1) if title else "untitled"
        self.created.append((title, html))
        note_id = f"new-{len(self.created)}"
        self.notes.append(FakeNote(note_id, title, html))
        return note_id

    def body_of(self, folder: str, note_id: str) -> str:
        return next(n.body for n in self.notes if n.id == note_id)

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
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert run.path.name.startswith("tanf-working-")
    for name in ("before", "work", "images", "meta.json", "AGENTS.md"):
        assert (run.path / name).exists()
    assert len(run.notes) == 2
    assert (run.path / "work" / "Alpha.md").exists()
    assert (run.path / "work" / "Beta.md").exists()


def test_work_files_carry_one_slug_and_before_has_no_frontmatter(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    front, body = read_front((run.path / "work" / "Alpha.md").read_text())
    assert list(front) == ["tan-slug"]
    assert front["tan-slug"] in run.notes
    assert body.strip() == "first note"
    assert (run.path / "before" / "Alpha.md").read_text().strip() == "first note"


def test_images_are_extracted_and_linked(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    work = (run.path / "work" / "Beta.md").read_text()
    assert "../images/Beta/" in work
    assert (run.path / "images" / "Beta").is_dir()
    assert len(list((run.path / "images" / "Beta").iterdir())) == 1


def test_archived_notes_are_excluded(tmp_path: Path):
    backend = FakeBackend([
        FakeNote("id-1", "Live", "<h1>Live</h1><div>keep me</div>"),
        FakeNote("id-2", "[tanf-archived 2026-01-01T0000] Old", "<h1>Old</h1><div>skip me</div>"),
        FakeNote("id-3", "[tan-pytest-archived 2026-01-01T0000] T", "<h1>T</h1><div>skip</div>"),
    ])
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert [n["title"] for n in run.notes.values()] == ["Live"]


def test_status_starts_unchanged(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert {r.state for r in run.status(backend=backend)} == {"unchanged"}


def test_editing_a_work_file_is_reported(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    path = run.path / "work" / "Alpha.md"
    path.write_text(path.read_text().replace("first note", "first note, tidied"))
    rows = {r.title: r for r in run.status(backend=backend)}
    assert rows["Alpha"].state == "edited"
    assert rows["Beta"].state == "unchanged"


def test_deleting_a_work_file_is_a_drop(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Beta.md").unlink()
    rows = {r.title: r for r in run.status(backend=backend)}
    assert rows["Beta"].state == "dropped"
    assert rows["Alpha"].state == "unchanged"


def test_a_file_without_a_slug_is_new(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Gamma.md").write_text("brand new\n")
    rows = {r.title: r for r in run.status(backend=backend)}
    assert rows["Gamma"].state == "new"


def test_renaming_a_work_file_is_not_a_drop(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Alpha.md").rename(run.path / "work" / "Alpha renamed.md")
    rows = {r.title: r for r in run.status(backend=backend)}
    # matched by slug, so it is still the same note — and a rename is a change
    assert "Alpha" in rows and rows["Alpha"].state == "renamed"
    assert not any(r.state == "dropped" for r in rows.values())


def test_a_note_changed_in_notes_reads_as_stale(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    backend.live("id-1").modified = datetime(2026, 12, 7, 9, 0)
    rows = {r.title: r for r in run.status(backend=backend)}
    assert rows["Alpha"].state == "stale"
    assert "changed in Notes" in rows["Alpha"].detail


def test_offline_status_ignores_notes(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    backend.live("id-1").modified = datetime(2026, 12, 7, 9, 0)
    assert {r.state for r in run.status(live=False)} == {"unchanged"}


def test_mark_applied_renames_the_directory(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    moved = run.mark_applied()
    assert moved.name.startswith("tanf-applied-")
    assert moved.exists() and "tanf-working" not in moved.name
    assert Folder.open(moved).state == "applied"


def test_find_locates_the_only_round(tmp_path: Path):
    Folder.export("Ctrl Thinking", parent=tmp_path, backend=FakeBackend(
        [FakeNote("id-1", "A", "<h1>A</h1><div>x</div>")]))
    assert Folder.find(tmp_path).name == "Ctrl Thinking"


def test_no_index_file_is_written(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert not (run.path / "index.md").exists()


def test_agents_document_is_fixed_not_interpolated(backend, tmp_path: Path):
    first = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    second = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert (first.path / "AGENTS.md").read_bytes() == (second.path / "AGENTS.md").read_bytes()
    assert first.name not in (first.path / "AGENTS.md").read_text()


def test_a_folder_name_with_braces_does_not_break_export(tmp_path: Path):
    backend = FakeBackend([FakeNote("id-1", "A", "<h1>A</h1><div>x</div>")], folder="A{B}")
    run = Folder.export("A{B}", parent=tmp_path, backend=backend)
    assert run.name == "A{B}"
    assert (run.path / "AGENTS.md").exists()


# ------------------------------------------------------------------ apply and undo


def _edit(run, title: str, new_text: str) -> None:
    path = run.path / "work" / f"{title}.md"
    path.write_text(path.read_text().replace(new_text[0], new_text[1]), encoding="utf-8")


def test_apply_creates_and_archives(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "first note, tidied"))
    result = run.apply(backend=backend)

    assert result.dry_run is False and result.ok
    assert [c.title for c in result.creates] == ["Alpha", "Beta"]
    assert sorted(a.title for a in result.archives) == ["Alpha", "Beta"]
    assert backend.created[0][0] == "Alpha"
    assert backend.created[0][1].startswith("<h1>Alpha</h1>")
    assert "first note, tidied" in backend.created[0][1]
    assert backend.renamed == [("id-1", "[tanf-archived 2025-01-01T0000] Alpha")] or \
        backend.renamed[0][1].startswith("[tanf-archived ")


def test_apply_recreates_every_note_and_says_why(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    result = run.apply(backend=backend)
    assert {t for t, _ in backend.created} == {"Alpha", "Beta"}
    reasons = {c.title: c.reason for c in result.creates}
    assert reasons == {"Alpha": "edited", "Beta": "reformat"}
    assert len(result.archives) == 2


def test_apply_dry_run_writes_nothing(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    result = run.apply(dry_run=True, backend=backend)
    assert result.dry_run is True
    assert len(result.creates) == 2 and len(result.archives) == 2
    assert backend.created == [] and backend.renamed == []
    assert run.state == "working"


def test_apply_aborts_wholesale_on_a_stale_note(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    backend.live("id-2").modified = datetime(2026, 12, 7, 9, 0)
    result = run.apply(backend=backend)
    assert result.aborted and "Beta" in result.aborted
    assert backend.created == [] and backend.renamed == []
    assert run.state == "working"


def test_apply_marks_and_renames_the_round(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    run.apply(backend=backend)
    assert run.state == "applied"
    assert run.path.name.startswith("tanf-applied-")
    assert Folder.open(run.path).state == "applied"


def test_apply_refuses_a_second_time(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    run.apply(backend=backend)
    import pytest as _pytest
    from tanf.backend import NotesError
    with _pytest.raises(NotesError):
        run.apply(backend=backend)


def test_apply_strips_images_from_the_created_note(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Beta", ("second", "second, tidied"))
    run.apply(backend=backend)
    html = dict((t, h) for t, h in backend.created)["Beta"]
    assert "data:image" not in html and "images/" not in html


def test_apply_creates_a_note_for_a_file_with_no_slug(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Gamma.md").write_text("brand new note\n")
    result = run.apply(backend=backend)
    assert [c.title for c in result.creates if c.slug is None] == ["Gamma"]
    assert "brand new note" in dict((t, h) for t, h in backend.created)["Gamma"]


def test_apply_archives_a_dropped_note_without_creating(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    (run.path / "work" / "Beta.md").unlink()
    result = run.apply(backend=backend)
    dropped = [a for a in result.archives if a.reason == "dropped"]
    assert [a.title for a in dropped] == ["Beta"]
    assert "Beta" not in {t for t, _ in backend.created}
    assert {t for t, _ in backend.created} == {"Alpha"}          # Alpha reformatted


def test_an_untouched_round_still_uploads(backend, tmp_path: Path):
    """No edits: the round trip is itself the point."""
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    result = run.apply(backend=backend)
    assert result.ok and not result.dry_run
    assert {c.reason for c in result.creates} == {"reformat"}
    assert len(result.creates) == len(result.archives) == 2
    assert run.state == "applied"


def test_stored_title_wins_when_the_filename_is_unchanged(backend, tmp_path: Path):
    backend = FakeBackend([FakeNote("id-9", "A/B test", "<h1>A/B test</h1><div>x</div>")])
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert (run.path / "work" / "A-B test.md").exists()      # / cannot live in a filename
    _edit(run, "A-B test", ("x", "y"))
    run.apply(backend=backend)
    assert backend.created[0][0] == "A/B test"               # title survives intact


def test_renaming_a_work_file_renames_the_note(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    path = run.path / "work" / "Alpha.md"
    path.rename(run.path / "work" / "Alpha Prime.md")
    run.apply(backend=backend)
    assert backend.created[0][0] == "Alpha Prime"


def test_undo_restores_originals_and_renames_creations(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "changed"))
    run.apply(backend=backend)
    result = run.undo(backend=backend)

    assert sorted(result.restored) == ["Alpha", "Beta"]
    assert result.renamed and all(t.startswith("[tanf-undone ") for t in result.renamed)
    pairs = dict(backend.renamed)
    assert pairs["id-1"] == "Alpha"                          # archive undone
    assert pairs["id-2"] == "Beta"
    assert any(k.startswith("new-") for k in pairs)
    assert run.state == "undone"


def test_undo_requires_an_applied_round(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    import pytest as _pytest
    from tanf.backend import NotesError
    with _pytest.raises(NotesError):
        run.undo(backend=backend)


# ------------------------------------------------------------------------ verify


def test_verify_says_identical_after_a_clean_apply(backend, tmp_path: Path):
    run = Folder.export(
        "Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "first note, tidied"))
    run.apply(backend=backend)
    report = run.verify(backend=backend)
    assert report.ok, [(c.title, c.status, c.diff) for c in report.checks]
    assert {c.status for c in report.checks} == {"identical"}


def test_verify_detects_notes_changing_the_content(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "first note, tidied"))
    run.apply(backend=backend)
    created = backend.live("new-1")
    created.body = created.body.replace("tidied", "mangled")
    report = run.verify(backend=backend)
    assert not report.ok
    assert report.checks[0].status == "differs"
    assert "sent" in report.checks[0].diff and "stored" in report.checks[0].diff


def test_verify_calls_out_markup_only_differences(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "## heading\n\nfirst note, tidied"))
    run.apply(backend=backend)
    # Notes has no headings: it stores bold text instead
    created = backend.live("new-1")
    created.body = created.body.replace("## heading", "<b>heading</b>")
    report = run.verify(backend=backend)
    assert report.checks[0].status in {"formatting", "identical"}


def test_verify_reports_a_note_that_is_no_longer_there(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    _edit(run, "Alpha", ("first note", "first note, tidied"))
    run.apply(backend=backend)
    backend.notes = [n for n in backend.notes if n.id != "new-1"]
    report = run.verify(backend=backend)
    assert report.checks[0].status == "missing"


def test_verify_needs_something_applied(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    import pytest as _pytest
    from tanf.backend import NotesError
    with _pytest.raises(NotesError):
        run.verify(backend=backend)


# --------------------------------------------------------------------- reformat


def test_reformat_uploads_an_untouched_round(backend, tmp_path: Path):
    """No edits at all: the round trip itself is the point."""
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    result = run.apply(backend=backend)
    assert result.ok and not result.dry_run
    assert len(result.creates) == 2 and len(result.archives) == 2
    assert {t for t, _ in backend.created} == {"Alpha", "Beta"}


def test_reformat_dry_run_still_writes_nothing(backend, tmp_path: Path):
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    result = run.apply(dry_run=True, backend=backend)
    assert len(result.creates) == 2
    assert backend.created == [] and backend.renamed == []


def test_reformat_sends_blank_lines_as_empty_paragraphs(backend, tmp_path: Path):
    backend = FakeBackend([FakeNote("id-1", "Spaced", "<h1>Spaced</h1><div>one</div><div><br></div><div>two</div>")])
    run = Folder.export("Ctrl Thinking", parent=tmp_path, backend=backend)
    assert "one\n\ntwo" in (run.path / "work" / "Spaced.md").read_text()
    run.apply(backend=backend)
    html = backend.created[0][1]
    assert html == "<h1>Spaced</h1><div><br></div><div>one</div><div><br></div><div>two</div>"
    assert "<p>" not in html and "<font" not in html
