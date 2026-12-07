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
            blank = 0
            while i < n and not lines[i].strip():
                blank += 1
                i += 1
            out.append("<div><br></div>" * blank)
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
            out.append(f"<h{len(heading.group(1))}>{_inline(heading.group(2))}</h{len(heading.group(1))}>")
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
            out.append(_block(block))
            continue

        if line.strip().startswith("|") and i + 1 < n and _TABLE_SEP_RE.match(lines[i + 1]):
            block = []
            while i < n and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            out.append(_block(block))
            continue

        out.append(f"<div>{_inline(line)}</div>")
        i += 1
    return "".join(out)


def _unwrap_objects(soup: BeautifulSoup) -> None:
    for obj in soup.find_all("object"):
        obj.unwrap()


def html_to_md(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    _unwrap_objects(soup)
    return markdownify(str(soup), heading_style="ATX", bullets="-").strip() + "\n"




def note_html(title: str, body_html: str) -> str:
    """The body to send, title first as an ``<h1>``.

    Notes derives the note's name from that first line and styles it as the
    Title. Passing ``name`` *as well* makes the title appear twice, so callers
    send the body only — see backend.create.
    """
    return f"<h1>{html.escape(title)}</h1>{body_html}"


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
    index = 0
    for img in soup.find_all("img"):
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
        saved.append(f"{rel_prefix}{name}")
    return str(soup), saved
