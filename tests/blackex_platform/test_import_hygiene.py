from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def test_platform_modules_only_import_stdlib_and_blackex_platform() -> None:
    root = Path(__file__).resolve().parents[2]
    code = """
import sys
before = set(sys.modules)
import blackex_platform.host.facts
import blackex_platform.host.gpu_adapters
import blackex_platform.host.cuda_driver
import blackex_platform.host.runtime
import blackex_platform.host.products
import blackex_platform.host.summary
import blackex_platform.declaration
import blackex_platform.resolver
import blackex_platform.resolver.app
import blackex_platform.resolver.availability
import blackex_platform.resolver.known_dirs
new_top_levels = {name.partition('.')[0] for name in set(sys.modules) - before}
unexpected = sorted(
    name
    for name in new_top_levels
    if name not in sys.stdlib_module_names and not name.startswith('blackex_platform')
)
assert not unexpected, unexpected
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = "."

    subprocess.run(
        [sys.executable, "-c", code],
        cwd=root,
        env=env,
        check=True,
    )
