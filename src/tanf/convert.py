"""HTML ⇄ Markdown and image extraction.

Two facts this is built on, both verified against a live Notes store:

* Images come back from Notes **inlined in the body** as ``data:image/png;base64,…``.
* Tables arrive as ``<object><table>…`` — the ``<object>`` is a wrapper, not an
  attachment, and is unwrapped before conversion.
"""

from __future__ import annotations

import base64
import hashlib
import html
import mimetypes
import re
from pathlib import Path
from urllib.parse import unquote

import markdown2
from bs4 import BeautifulSoup
from markdownify import markdownify

MIME_EXT = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/gif": "gif",
    "image/heic": "heic",
    "image/heif": "heif",
    "image/tiff": "tiff",
    "image/webp": "webp",
    "image/bmp": "bmp",
    "image/svg+xml": "svg",
}

DATA_URI_RE = re.compile(r"\Adata:(?P<mime>[\w.+-]+/[\w.+-]+);base64,(?P<data>.+)\Z", re.S)
# Paths may contain spaces and other characters that are legal on macOS; getting
# this wrong silently disables image handling, so it is deliberately permissive.
MD_IMG_RE = re.compile(r'!\[[^\]]*\]\(\s*(?P<src><[^>\n]*>|[^)\n]+?)\s*(?:"[^"\n]*"\s*)?\)')
_LEADING_JUNK_RE = re.compile(r"\A(?:\s|<div>\s*(?:<br\s*/?)?\s*</div>)*", re.I)

MARKDOWN2_EXTRAS = [
    "tables",
    "fenced-code-blocks",
    "strikethrough",
    "task_list",
    "cuddled-lists",
]

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET_RE = re.compile(r"^\s*([-*+]|\d+[.)])\s")
_FENCE_RE = re.compile(r"^\s*```")
_HR_RE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_HEADING_SIZES = {24: 1, 18: 2}


def carry_over(html: str) -> dict[str, int]:
    """Formatting this body has that Markdown cannot carry.

    Reported at export so the loss is a decision rather than a discovery.
    """
    soup = BeautifulSoup(html, "html.parser")
    counts = {
        "underline": len(soup.find_all("u")),
        "strikethrough": len(soup.find_all(["strike", "s", "del"])),
    }
    return {k: v for k, v in counts.items() if v}


def _unnest_from_notes(soup: BeautifulSoup) -> None:
    """Inverse of _nest_for_notes: adopt a child list into the <li> before it."""
    for outer in soup.find_all(["ul", "ol"]):
        for inner in outer.find_all(["ul", "ol"], recursive=False):
            previous = inner.find_previous_sibling("li")
            if previous is not None:
                inner.extract()
                previous.append(inner)


def _restore_headings(soup: BeautifulSoup) -> None:
    """Notes stores a heading as a bold div with a font size; read it back as one.

    Only 24px/18px in Apple's bold face are recognised — a guess restricted to the
    exact shape Notes writes, never a general "large text is a heading" rule.
    """
    for div in soup.find_all("div"):
        if div.find(["div", "ul", "ol", "table", "li"]):
            continue
        font = div.find("font")
        if not font or "UIFontBold" not in (font.get("face") or ""):
            continue
        span = font.find("span", style=re.compile("font-size"))
        level = 3
        if span is not None:
            m = re.search(r"font-size:\s*(\d+)px", span.get("style", ""))
            level = _HEADING_SIZES.get(int(m.group(1))) if m else None
        if not level:
            continue
        text = div.get_text().strip()
        if not text:
            continue
        heading = soup.new_tag(f"h{level}")
        heading.string = text
        div.replace_with(heading)


def _nest_for_notes(html: str) -> str:
    """Rewrite `<li>…<ul>` into the nesting shape Notes itself uses.

    Notes parses and stores a sub-list as a child of the *parent list*, sitting
    between the `<li>` elements, not inside one:

        <ul><li>parent</li><ul><li>child</li></ul><li>next</li></ul>

    Emitting the conventional `<li><ul>` form makes Notes mangle the sub-items
    into a flat list, so we translate to its shape on the way in.
    """
    soup = BeautifulSoup(html, "html.parser")
    for li in soup.find_all("li"):
        sub = li.find(["ul", "ol"], recursive=False)
        if sub is not None:
            sub.extract()
            li.insert_after(sub)
    return str(soup).replace("<br/>", "<br>")


def _drop_empty_header_row(table_html: str) -> str:
    """GFM needs a header row; Notes tables often have none, so we invent one.

    An entirely empty header is not information — drop it on the way back in.
    """
    soup = BeautifulSoup(table_html, "html.parser")
    head = soup.find("thead")
    if head and not "".join(th.get_text() for th in head.find_all("th")).strip():
        head.decompose()
    return str(soup)


def _inline(text: str) -> str:
    """Render one line's inline Markdown, without any block wrapper."""
    html = markdown2.markdown(text.strip(), extras=MARKDOWN2_EXTRAS).strip()
    if html.startswith("<p>") and html.endswith("</p>"):
        html = html[3:-4]
    return html


def _block(lines: list[str]) -> str:
    return markdown2.markdown("\n".join(lines), extras=MARKDOWN2_EXTRAS).strip()


def md_to_html(markdown_text: str) -> str:
    """Markdown → the HTML shape Notes itself stores.

    Notes has no paragraph margin: a blank line is a literal empty paragraph
    (``<div><br></div>``) and one line of text is one ``<div>``. Markdown cannot
    express "three blank lines", so blank runs are counted here, before anything
    collapses them — otherwise a tidy silently deletes the document's breathing
    room. No font sizes are sent; Notes decides its own styling.
    """
    lines = markdown_text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            while i < n and not lines[i].strip():
                i += 1
            out.append("<div><br></div>")      # a run of blanks normalises to one
            continue

        if _FENCE_RE.match(line):
            block = []
            while i < n:
                block.append(lines[i])
                if len(block) > 1 and _FENCE_RE.match(lines[i]):
                    i += 1
                    break
                i += 1
            out.append(_block(block))
            continue

        heading = _HEADING_RE.match(line)
        if heading:
            text = _inline(heading.group(2))
            if text.strip():           # an empty heading is a Notes artefact
                out.append(f"<h{len(heading.group(1))}>{text}</h{len(heading.group(1))}>")
            i += 1
            continue

        if _HR_RE.match(line):
            out.append("<hr>")
            i += 1
            continue

        if _BULLET_RE.match(line):
            block = []
            while i < n and (not lines[i].strip() or _BULLET_RE.match(lines[i])
                             or lines[i].startswith(("  ", "\t"))):
                if not lines[i].strip():
                    break
                block.append(lines[i])
                i += 1
            out.append(_nest_for_notes(_block(block)))
            continue

        if line.strip().startswith("|") and i + 1 < n and _TABLE_SEP_RE.match(lines[i + 1]):
            block = []
            while i < n and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            out.append(_drop_empty_header_row(_block(block)))
            continue

        out.append(f"<div>{_inline(line)}</div>")
        i += 1
    html = "".join(out)
    spacer = "<div><br></div>"
    # Notes puts no blank line between a paragraph and the list it introduces;
    # a blank *between two lists* is real separation and stays.
    s_ = re.escape(spacer)
    html = re.sub(rf"(?<!</(?:ul|ol)>){s_}(?=<(?:ul|ol)[ >])", "", html)
    html = re.sub(rf"(?<=</(?:ul|ol)>){s_}(?!<(?:ul|ol)[ >])", "", html)
    # blank lines at the top and bottom of a note are noise, not structure
    while html.startswith(spacer):
        html = html[len(spacer):]
    while html.endswith(spacer):
        html = html[: -len(spacer)]
    return html


def _unwrap_objects(soup: BeautifulSoup) -> None:
    for obj in soup.find_all("object"):
        obj.unwrap()


def html_to_md(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    _unwrap_objects(soup)
    _unnest_from_notes(soup)
    _restore_headings(soup)
    text = markdownify(str(soup), heading_style="ATX", bullets="-")
    # Notes stores a literal & as "&amp", sometimes without the semicolon;
    # markdownify passes that through and markdown2 re-escapes it, so every
    # round trip would add another "amp". Normalise before writing the file.
    text = text.replace("&amp;", "&").replace("&amp", "&")
    text = re.sub(r"\n{3,}", "\n\n", text)      # blank runs normalise to one
    return text.strip() + "\n"




def note_html(title: str, body_html: str) -> str:
    """The body to send, title first as an ``<h1>``.

    Notes derives the note's name from that first line and styles it as the
    Title. Passing ``name`` *as well* makes the title appear twice, so callers
    send the body only — see backend.create.
    """
    return f"<h1>{html.escape(title)}</h1><div><br></div>{body_html}"


def _flatten_text(text: str) -> str:
    return " ".join((text or "").split()).strip().casefold()


def strip_title(html: str, title: str) -> str:
    """Remove the leading element that just repeats the note's title.

    Notes stores the title as the first line of the body — an ``<h1>`` for notes
    written in the app, a plain ``<div>`` for notes created through scripting.
    Either way it is the title, and it must not leak into the Markdown body.
    """
    soup = BeautifulSoup(html, "html.parser")
    want = _flatten_text(title)
    for element in soup.find_all(["h1", "div"], limit=6):
        if element.find(["div", "h1", "table", "ul", "ol", "img", "object"]):
            break  # not a bare title line
        if _flatten_text(element.get_text()) == want:
            element.decompose()
        break
    return str(soup)


def clean_ref(src: str) -> str:
    s = src.strip()
    if s.startswith("<") and s.endswith(">"):
        s = s[1:-1].strip()
    return unquote(s)


def markdown_images(markdown_text: str) -> list[str]:
    """Local image references (remote and data URIs excluded), de-duplicated."""
    seen: list[str] = []
    for m in MD_IMG_RE.finditer(markdown_text):
        src = clean_ref(m.group("src"))
        if src.startswith(("data:", "http://", "https://")):
            continue
        if src not in seen:
            seen.append(src)
    return seen


def strip_images(markdown_text: str) -> str:
    """Replace image references with their alt text — used when writing back."""
    def repl(m: re.Match) -> str:
        alt = m.group(0)[2 : m.group(0).index("]")]
        return alt.strip() or ""

    return MD_IMG_RE.sub(repl, markdown_text)


def extract_inline_images(html: str, image_dir: Path, rel_prefix: str) -> tuple[str, list[str]]:
    """Pull base64 pictures out of a body into files, rewriting ``src`` to a relative link.

    Files are content-addressed within the note's own image directory, so an
    unchanged picture never produces a new filename.
    """
    soup = BeautifulSoup(html, "html.parser")
    saved: list[str] = []
    pictures = soup.find_all("img")
    total = len(pictures)
    index = 0
    for img in pictures:
        src = img.get("src") or ""
        if not src.startswith("data:"):
            continue
        m = DATA_URI_RE.match(src)
        if not m:
            img.decompose()  # an empty placeholder; nothing to keep
            continue
        data = base64.b64decode(m.group("data"))
        mime = m.group("mime")
        ext = MIME_EXT.get(mime) or (mimetypes.guess_extension(mime) or ".bin").lstrip(".")
        digest = hashlib.sha256(data).hexdigest()[:8]
        index += 1
        name = f"{index}-{digest}.{ext}"
        target = image_dir / name
        if not target.exists():
            image_dir.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        img["src"] = f"{rel_prefix}{name}"
        img["alt"] = f"image {index} of {total}"
        saved.append(f"{rel_prefix}{name}")
    return str(soup), saved
