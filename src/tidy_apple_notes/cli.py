"""`tan` — command line over tidy_apple_notes.Round."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .backend import NotesError
from .round import Round

STATE_ORDER = ["stale", "edited", "new", "dropped", "unknown", "unchanged"]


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
    run = Round.export(args.folder, parent=args.dir, extract_images=not args.no_images)
    notes = list(run.notes.values())
    words = sum(n["words"] for n in notes)
    images = sum(len(n.get("images") or []) for n in notes)
    with_images = sum(1 for n in notes if n.get("images"))

    print(f"round   {run.path}")
    print(f"folder  {run.folder}")
    print(f"notes   {len(notes)}")
    print(f"words   {words:,}")
    print(f"images  {images} in {with_images} notes")
    biggest = sorted(notes, key=lambda n: n["words"], reverse=True)[:3]
    if biggest:
        print("\nlargest")
        for n in biggest:
            print(f"  {n['title']:<40} {n['words']:>6} words")
    print(f"\nnext    cd {run.path} && cat AGENTS.md")
    print("        tan status")
    return 0


def cmd_status(args) -> int:
    run = Round.find(args.run)
    print(f"round   {run.path}")
    print(f"folder  {run.folder}   state: {run.state}\n")
    rows = run.status(live=not args.offline)
    _print_status(rows)
    if any(r.state == "stale" for r in rows):
        print("\nSome notes changed in Notes since export; apply will refuse until resolved.")
    return 0


def cmd_diff(args) -> int:
    run = Round.find(args.run)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tan", description=__doc__)
    parser.add_argument("--run", type=Path, default=None,
                        help="round directory (default: here, or the only one below)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("export", help="copy a Notes folder into a round directory")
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

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except NotesError as exc:
        print(f"tan: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
