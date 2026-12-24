"""Resolve BLACKEX_HOME for standalone skill scripts.

Skill scripts may run outside the Blackex process (system Python, nix env,
CI) where ``blackex_constants`` is not importable.  This module provides the
same ``get_blackex_home()`` contract without requiring it on ``sys.path``.

When ``blackex_constants`` IS available it is used directly so profile
resolution and any future enhancements are picked up automatically.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from blackex_constants import get_blackex_home
except (ModuleNotFoundError, ImportError):

    def get_blackex_home() -> Path:
        """Return the Blackex home directory (default: ``~/.blackex``)."""
        val = os.environ.get("BLACKEX_HOME", "").strip()
        return Path(val) if val else Path.home() / ".blackex"
