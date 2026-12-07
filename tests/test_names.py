"""Tests for filenames, slugs and archive titles."""

import pytest

from tanf.names import archive_title, is_generated, new_slug, safe_filename


@pytest.mark.parametrize(
    "title,expected",
    [
        ("01 Who am I?", "01 Who am I?"),        # ? is legal on macOS
        ("HL->ii pension transfer", "HL->ii pension transfer"),
        ("“Mastering the Market Cycle” by Howard Marks", "“Mastering the Market Cycle” by Howard Marks"),
        ("a/b", "a-b"),                           # / is the one illegal character
        ("  padded  ", "padded"),
        ("", "untitled"),
        (".hidden", "hidden"),
    ],
)
def test_safe_filename(title, expected):
    assert safe_filename(title) == expected


def test_safe_filename_truncates():
    assert len(safe_filename("x" * 400)) <= 180


@pytest.mark.parametrize(
    "title",
    [
        "[tanf-archived 2026-12-07T1530] Foo",
        "[tan-pytest-archived 2026-12-07T1530] Foo",
        "[tanf-undone 2026-12-07T1530] Foo",
    ],
)
def test_is_generated_recognises_tool_titles(title):
    assert is_generated(title)


@pytest.mark.parametrize("title", ["Foo", "[archived] Foo", "[tan-] Foo", ""])
def test_is_generated_ignores_everything_else(title):
    assert not is_generated(title)


def test_archive_title_round_trips_through_is_generated():
    title = archive_title("Foo", "2026-12-07T1530")
    assert title == "[tanf-archived 2026-12-07T1530] Foo"
    assert is_generated(title)


def test_pytest_archive_title_round_trips():
    assert is_generated(archive_title("Foo", "2026-12-07T1530", kind="pytest-archived"))


def test_new_slug_is_opaque_and_unique():
    slugs = {new_slug() for _ in range(100)}
    assert len(slugs) == 100
    assert all(len(s) == 8 for s in slugs)


def test_version_flag(capsys):
    import pytest

    from tanf.cli import main

    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("tanf ")
    assert "tidy-apple-notes-folder" in out
