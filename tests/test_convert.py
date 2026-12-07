"""Tests for HTML ⇄ Markdown and image handling."""

from pathlib import Path

from tidy_apple_notes import convert

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


def test_strip_leading_h1_removes_the_title():
    html = "<h1>Title</h1><div>body</div>"
    assert "<h1>" not in convert.strip_leading_h1(html)
    assert "body" in convert.strip_leading_h1(html)


def test_strip_leading_h1_keeps_a_later_heading():
    html = "<div>intro</div><h1>Real heading</h1>"
    assert "<h1>Real heading</h1>" in convert.strip_leading_h1(html)


def test_html_to_md_unwraps_object_and_makes_a_pipe_table():
    html = ("<object><table><tr><td>Region</td><td>Value</td></tr>"
            "<tr><td>North</td><td>42</td></tr></table></object>")
    md = convert.html_to_md(html)
    assert "| North | 42 |" in md
    assert "<object>" not in md


def test_md_to_html_makes_a_table():
    assert "<table" in convert.md_to_html("| a | b |\n| --- | --- |\n| 1 | 2 |")


def test_note_html_puts_the_title_first():
    assert convert.note_html("T", "<p>b</p>").startswith("<h1>T</h1>")


def test_extract_inline_images_writes_files_and_rewrites_src(tmp_path: Path):
    image_dir = tmp_path / "images"
    html = f'<div><img src="data:image/png;base64,{PNG}"></div>'
    rewritten, saved = convert.extract_inline_images(html, image_dir, "../images/")
    assert len(saved) == 1
    assert (image_dir / saved[0].split("/")[-1]).is_file()
    assert "data:image" not in rewritten
    assert saved[0].startswith("../images/")


def test_extract_inline_images_is_stable_for_identical_bytes(tmp_path: Path):
    image_dir = tmp_path / "images"
    img = f'<img src="data:image/png;base64,{PNG}">'
    _, first = convert.extract_inline_images(img, image_dir, "../images/")
    _, second = convert.extract_inline_images(img, image_dir, "../images/")
    assert first == second
    assert len(list(image_dir.iterdir())) == 1


def test_markdown_images_handles_spaces_and_skips_remote():
    body = (
        "![](../images/My Photo/1-abc.png)\n"
        "![](https://example.com/x.png)\n"
        "![](data:image/png;base64,AAA)\n"
    )
    assert convert.markdown_images(body) == ["../images/My Photo/1-abc.png"]


def test_strip_images_replaces_links_with_alt_text():
    body = "before\n\n![a caption](../images/x/1.png)\n\nafter\n"
    out = convert.strip_images(body)
    assert "../images" not in out
    assert "a caption" in out
    assert "before" in out and "after" in out
