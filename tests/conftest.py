"""Pytest configuration: live tests are opt-in and must target the TEST folder.

The live tests talk to the real Notes app. They are deselected unless ``--live``
is passed, and they refuse to run against any folder other than ``TEST`` — the
folder reserved for development.
"""

from __future__ import annotations

import pytest

LIVE_FOLDER = "TEST"


def pytest_addoption(parser) -> None:
    parser.addoption(
        "--live",
        action="store_true",
        default=False,
        help="run tests that talk to the real Notes app (folder TEST only)",
    )


def pytest_collection_modifyitems(config, items) -> None:
    if config.getoption("--live"):
        return
    skip = pytest.mark.skip(reason="needs --live (talks to Notes, folder TEST only)")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def live_folder() -> str:
    """The only Notes folder these tests are allowed to touch."""
    from appscript import app

    names = {folder.name() for folder in app("Notes").folders()}
    if LIVE_FOLDER not in names:
        pytest.skip(f"no folder named {LIVE_FOLDER!r} in Notes")
    return LIVE_FOLDER
