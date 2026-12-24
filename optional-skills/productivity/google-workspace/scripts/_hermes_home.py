"""Resolve BLACKEX_HOME for standalone skill scripts.

Skill scripts may run outside the Blackex process (e.g. system Python,
nix env, CI) where ``blackex_constants`` is not importable.  This module
provides the same ``get_blackex_home()`` and ``display_blackex_home()``
contracts as ``blackex_constants`` without requiring it on ``sys.path``.

When ``blackex_constants`` IS available it is used directly so that any
future enhancements (profile resolution, Docker detection, etc.) are
picked up automatically.  The fallback path replicates the core logic
from ``blackex_constants.py`` using only the stdlib.

All scripts under ``google-workspace/scripts/`` should import from here
instead of duplicating the ``BLACKEX_HOME = Path(os.getenv(...))`` pattern.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from blackex_constants import display_blackex_home
    from blackex_constants import get_blackex_home
except (ModuleNotFoundError, ImportError):

    def get_blackex_home() -> Path:
        """Return the Blackex home directory (default: ~/.blackex).

        Mirrors ``blackex_constants.get_blackex_home()``."""
        val = os.environ.get("BLACKEX_HOME", "").strip()
        return Path(val) if val else Path.home() / ".blackex"

    def display_blackex_home() -> str:
        """Return a user-friendly ``~/``-shortened display string.

        Mirrors ``blackex_constants.display_blackex_home()``."""
        home = get_blackex_home()
        try:
            return "~/" + home.relative_to(Path.home()).as_posix()
        except ValueError:
            return str(home)
