"""Tests for HTML ⇄ Markdown and image handling."""

from pathlib import Path

from tanf import convert

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


def test_blank_lines_become_empty_paragraphs():
    """The whole point: a blank line must survive as Notes' own spacer."""
    assert convert.md_to_html("a\n\nb") == "<div>a</div><div><br></div><div>b</div>"


def test_a_run_of_blank_lines_normalises_to_one():
    out = convert.md_to_html("a\n\n\n\nb")
    assert out == "<div>a</div><div><br></div><div>b</div>"


def test_blank_lines_at_the_edges_are_dropped():
    assert convert.md_to_html("\n\na\n\n") == "<div>a</div>"


def test_an_empty_header_row_is_dropped():
    out = convert.md_to_html("|  |  |\n| --- | --- |\n| A | B |")
    assert "<thead>" not in out and "<td>A</td>" in out


def test_nested_lists_use_notes_nesting_shape():
    """Notes nests an inner list inside the parent list, between its <li>s."""
    out = convert.md_to_html("- parent\n  - child\n- next")
    assert out.index("parent") < out.index("<ul>\n<li>child") < out.index("next")
    assert "</li></ul>" not in out          # not the conventional <li><ul> form


def test_notes_nesting_shape_is_read_back_as_indented_bullets():
    md = convert.html_to_md("<ul><li>parent</li><ul><li>child</li></ul><li>next</li></ul>")
    assert "  - child" in md
    assert md.index("- parent") < md.index("  - child") < md.index("- next")


def test_no_blank_line_hugs_a_list():
    out = convert.md_to_html("para\n\n- a\n- b\n\nafter")
    assert "<div><br></div>" not in out


def test_a_legacy_amp_entity_does_not_accumulate():
    assert convert.html_to_md("<div>DS&ampAI</div>").strip() == "DS&AI"
    assert "&amp;amp" not in convert.md_to_html(convert.html_to_md("<div>DS&ampAI</div>"))


def test_a_blank_body_paragraph_follows_the_title():
    assert convert.note_html("T", "<div>b</div>") == "<h1>T</h1><div><br></div><div>b</div>"


def test_headings_stored_as_styled_divs_are_read_back():
    html = ('<div><b><font face=".AppleSystemUIFontBold"><span style="font-size: 24px">One'
            '</span></font></b></div><div><b><font face=".AppleSystemUIFontBold"><span '
            'style="font-size: 18px">Two</span></font></b></div><div>x</div>')
    md = convert.html_to_md(html)
    assert "# One" in md and "## Two" in md


def test_carry_over_counts_what_markdown_cannot_hold():
    assert convert.carry_over("<div><u>a</u><u>b</u><strike>c</strike></div>") == {
        "underline": 2, "strikethrough": 1}
    assert convert.carry_over("<div>plain</div>") == {}


def test_images_get_alt_text_so_the_loss_leaves_a_marker():
    import pathlib as _p
    import tempfile
    d = _p.Path(tempfile.mkdtemp())
    html = f'<img src="data:image/png;base64,{PNG}"><img src="data:image/png;base64,{PNG}">'
    rewritten, _ = convert.extract_inline_images(html, d, "../images/")
    md = convert.html_to_md(rewritten)
    assert "![image 1 of 2]" in md and "![image 2 of 2]" in md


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
    assert convert.note_html("Title", "<div>b</div>") == "<h1>Title</h1><div><br></div><div>b</div>"


def test_note_html_escapes_the_title():
    assert convert.note_html("A & B <x>", "") == "<h1>A &amp; B &lt;x&gt;</h1><div><br></div>"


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
