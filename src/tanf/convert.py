"""HTML ⇄ Markdown and image extraction.

Two facts this is built on, both verified against a live Notes store:

* Images come back from Notes **inlined in the body** as ``data:image/png;base64,…``.
* Tables arrive as ``<object><table>…`` — the ``<object>`` is a wrapper, not an
  attachment, and is unwrapped before conversion.
"""

from __future__ import annotations

import base64
import hashlib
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
    "break-on-newline",
]


def strip_leading_h1(html: str) -> str:
    """Drop the title ``<h1>`` — the title is the filename, not part of the body."""
    m = re.search(r"<h1[^>]*>.*?</h1>", html, re.S | re.I)
    if not m:
        return html
    if _LEADING_JUNK_RE.match(html[: m.start()]).end() != m.start():
        return html  # an h1 that isn't first is content; keep it
    return html[: m.start()] + html[m.end():]


def _unwrap_objects(soup: BeautifulSoup) -> None:
    for obj in soup.find_all("object"):
        obj.unwrap()


def html_to_md(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    _unwrap_objects(soup)
    return markdownify(str(soup), heading_style="ATX", bullets="-").strip() + "\n"


def md_to_html(markdown_text: str) -> str:
    return markdown2.markdown(markdown_text, extras=MARKDOWN2_EXTRAS)


def note_html(body_html: str) -> str:
    """The body to send. The title is *not* included.

    Notes generates the title line itself from the note's ``name``; adding an h1
    as well makes the title appear twice (verified against a live store).
    """
    return body_html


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
