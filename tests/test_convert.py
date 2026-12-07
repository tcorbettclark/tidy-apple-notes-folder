"""Tests for HTML ⇄ Markdown and image handling."""

from pathlib import Path

from tanf import convert

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


def test_blank_lines_become_empty_paragraphs():
    """The whole point: a blank line must survive as Notes' own spacer."""
    assert convert.md_to_html("a\n\nb") == "<div>a</div><div><br></div><div>b</div>"


def test_several_blank_lines_are_counted_not_collapsed():
    out = convert.md_to_html("a\n\n\n\nb")
    assert out.count("<div><br></div>") == 3


def test_one_div_per_line_and_no_paragraphs():
    out = convert.md_to_html("one\ntwo\nthree")
    assert out == "<div>one</div><div>two</div><div>three</div>"
    assert "<p>" not in out


def test_no_br_outside_spacers():
    out = convert.md_to_html("one\ntwo\n\nthree")
    assert out.replace("<div><br></div>", "").count("<br") == 0


def test_headings_lists_and_tables_stay_blocks():
    out = convert.md_to_html("## Head\n- a\n- b")
    assert out.startswith("<h2>Head</h2>")
    assert "<ul>" in out and "<li>a</li>" in out
    table = convert.md_to_html("| a | b |\n| --- | --- |\n| 1 | 2 |")
    assert "<table>" in table and "<td>1</td>" in table


def test_no_font_sizes_are_sent():
    out = convert.md_to_html("# Title\n\n## Head\n\nbody")
    assert "<font" not in out and "font-size" not in out


def test_html_to_md_unwraps_object_and_makes_a_pipe_table():
    html = ("<object><table><tr><td>Region</td><td>Value</td></tr>"
            "<tr><td>North</td><td>42</td></tr></table></object>")
    md = convert.html_to_md(html)
    assert "| North | 42 |" in md
    assert "<object>" not in md


def test_md_to_html_makes_a_table():
    assert "<table" in convert.md_to_html("| a | b |\n| --- | --- |\n| 1 | 2 |")


def test_note_html_puts_the_title_first_as_an_h1():
    assert convert.note_html("Title", "<div>b</div>") == "<h1>Title</h1><div>b</div>"


def test_note_html_escapes_the_title():
    assert convert.note_html("A & B <x>", "") == "<h1>A &amp; B &lt;x&gt;</h1>"


def test_strip_title_removes_a_leading_h1():
    assert "Title" not in convert.strip_title("<h1>Title</h1><div>body</div>", "Title")


def test_strip_title_removes_a_leading_div_for_scripted_notes():
    assert "Title" not in convert.strip_title("<div>Title</div><div>body</div>", "Title")


def test_strip_title_leaves_a_different_first_line_alone():
    assert "Something else" in convert.strip_title("<div>Something else</div><div>body</div>", "Title")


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


def test_strip_title_removes_the_title_style_notes_generates():
    """What Notes stores when a note is created from an h1 first line."""
    html = ('<div><b><font face=".AppleSystemUIFontBold"><span style="font-size: 24px">Title'
            '</span></font></b></div><div>body</div>')
    assert convert.strip_title(html, "Title").count("Title") == 0
