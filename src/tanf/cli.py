"""`tanf` — command line over tanf.Folder."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .backend import NotesError
from .folder import Folder

STATE_ORDER = ["stale", "edited", "renamed", "new", "dropped", "unknown", "unchanged"]


def _print_status(rows) -> None:
    if not rows:
        print("no notes in this round")
        return
    width = max(len(r.title) for r in rows)
    for r in rows:
        detail = f"  {r.detail}" if r.detail else ""
        print(f"  {r.state:<9} {r.title:<{width}}  {r.words:>5} words  {r.images} img{detail}")
    counts: dict[str, int] = {}
    for r in rows:
        counts[r.state] = counts.get(r.state, 0) + 1
    summary = ", ".join(f"{counts[s]} {s}" for s in STATE_ORDER if s in counts)
    print(f"\n{summary} — {len(rows)} notes")


def cmd_export(args) -> int:
    run = Folder.export(args.folder, parent=args.dir, extract_images=not args.no_images)
    notes = list(run.notes.values())
    words = sum(n["words"] for n in notes)
    images = sum(len(n.get("images") or []) for n in notes)
    with_images = sum(1 for n in notes if n.get("images"))

    print(f"round   {run.path}")
    print(f"folder  {run.name}")
    print(f"notes   {len(notes)}")
    print(f"words   {words:,}")
    print(f"images  {images} in {with_images} notes")
    losses: dict[str, tuple[int, int]] = {}
    for n in notes:
        for kind, count in (n.get("losses") or {}).items():
            notes_with, total = losses.get(kind, (0, 0))
            losses[kind] = (notes_with + 1, total + count)
    if losses:
        parts = ", ".join(f"{kind} x{total} in {n} note(s)" for kind, (n, total) in losses.items())
        print(f"\nnot carried by Markdown: {parts}")

    biggest = sorted(notes, key=lambda n: n["words"], reverse=True)[:3]
    if biggest:
        print("\nlargest")
        for n in biggest:
            print(f"  {n['title']:<40} {n['words']:>6} words")
    print(f"\nnext    cd {run.path} && cat AGENTS.md")
    print("        tanf status")
    return 0


def cmd_status(args) -> int:
    run = Folder.find(args.run)
    print(f"round   {run.path}")
    print(f"folder  {run.name}   state: {run.state}\n")
    rows = run.status(live=not args.offline)
    _print_status(rows)
    if any(r.state == "stale" for r in rows):
        print("\nSome notes changed in Notes since export; apply will refuse until resolved.")
    return 0


def cmd_diff(args) -> int:
    run = Folder.find(args.run)
    rows = [r for r in run.status(live=False) if r.changed]
    if not rows:
        print("nothing changed")
        return 0
    _print_status(rows)
    if args.open:
        import subprocess

        before, work = run.path / "before", run.path / "work"
        try:
            subprocess.run(["zed", "--diff", str(before), str(work)], check=False)
        except FileNotFoundError:
            print("\nzed not found; compare with: diff -u before work")
    return 0


def cmd_apply(args) -> int:
    run = Folder.find(args.run)
    result = run.apply(dry_run=args.dry_run)
    print(f"round   {run.path}")
    print(f"folder  {run.name}   state: {run.state}")
    if result.aborted:
        print(f"\naborted: {result.aborted}")
        return 1
    if result.nothing_to_do:
        print("nothing to do — this working copy has no notes")
        return 0

    groups = [
        ("edited", "work file changed"),
        ("renamed", "work file renamed"),
        ("new", "no tan-slug: created"),
        ("reformat", "unchanged: re-created to normalise formatting"),
        ("dropped", "work file removed: archived only"),
    ]
    for reason, label in groups:
        creates = [c for c in result.creates if c.reason == reason]
        archives = [a for a in result.archives if a.reason == reason]
        if not creates and not archives:
            continue
        print(f"\n{reason} — {label}")
        for c in creates:
            print(f"  create   {c.title}  ({c.words} words)")
        for a in archives:
            print(f"  archive  {a.title}  ->  {a.new_title}")

    reformatted = sum(1 for c in result.creates if c.reason == "reformat")
    edited = len(result.creates) - reformatted
    if result.errors:
        print("\nerrors:")
        for e in result.errors:
            print(f"  {e}")
        return 1
    tally = (f"{len(result.creates)} to create "
             f"({edited} from edits, {reformatted} reformat only), "
             f"{len(result.archives)} to archive")
    if result.dry_run:
        print(f"\ndry run: {tally}")
    else:
        print(f"\napplied: {tally}")
        print(f"round is now {run.path.name}")
    return 0


def cmd_undo(args) -> int:
    run = Folder.find(args.run)
    result = run.undo()
    print(f"round   {run.path}")
    for title in result.restored:
        print(f"  restored  {title}")
    for title in result.renamed:
        print(f"  undone    {title}")
    if result.errors:
        print("\nerrors:")
        for e in result.errors:
            print(f"  {e}")
        return 1
    print(f"\nundone. {len(result.renamed)} created note(s) were renamed, not deleted:"
          f" remove them in Notes when you are happy.")
    return 0


def cmd_verify(args) -> int:
    run = Folder.find(args.run)
    report = run.verify()
    print(f"working copy   {run.path.name}\n")
    for c in report.checks:
        print(f"  {c.status:<11} {c.title}" + (f"  — {c.detail}" if c.detail else ""))
    for c in report.problems:
        if c.diff:
            print(f"\n--- {c.title} ---\n{c.diff}")
    good = sum(1 for c in report.checks if c.status in {"identical", "formatting"})
    print(f"\n{good}/{len(report.checks)} as sent"
          + ("" if report.ok else f" — {len(report.problems)} need attention"))
    return 0 if report.ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tanf", description=__doc__)
    parser.add_argument(
        "--version", action="version",
        version=f"%(prog)s {__version__}  (tidy-apple-notes-folder)",
    )
    parser.add_argument("--run", type=Path, default=None,
                        help="working directory (default: here, or the only one below)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("export", help="copy a Notes folder into a working directory")
    p.add_argument("--folder", required=True)
    p.add_argument("--dir", type=Path, default=None, help="where to create the round (default: cwd)")
    p.add_argument("--no-images", action="store_true", help="leave pictures out of the export")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("status", help="what changed since export")
    p.add_argument("--offline", action="store_true", help="skip the check against Notes")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("diff", help="changed notes; --open for a Zed diff")
    p.add_argument("--open", action="store_true")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("apply", help="create the tidied notes and archive the originals")
    p.add_argument("--dry-run", action="store_true", help="show the plan, write nothing")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("undo", help="restore the archived notes and rename the creations")
    p.set_defaults(func=cmd_undo)

    p = sub.add_parser("verify", help="read the created notes back and compare with what was sent")
    p.set_defaults(func=cmd_verify)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except NotesError as exc:
        print(f"tan: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
