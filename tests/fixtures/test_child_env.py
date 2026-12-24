"""blackex_child_env: a rebuilt child env always keeps the suite's opt-outs."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.fixtures.child_env import blackex_child_env, prebuilt_tui_env

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_a_scrubbed_child_still_runs_with_lazy_installs_off(monkeypatch, tmp_path):
    monkeypatch.setenv("BLACKEX_DISABLE_LAZY_INSTALLS", "1")
    env = blackex_child_env(lambda k: not k.startswith("BLACKEX_"), BLACKEX_HOME=str(tmp_path))
    probe = ("import os, json; print(json.dumps([os.environ.get(k) for k in "
             "('BLACKEX_DISABLE_LAZY_INSTALLS', 'BLACKEX_HOME')]))")
    out = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True,
                         timeout=60, check=True).stdout
    assert json.loads(out) == ["1", str(tmp_path)]


def test_outside_the_suite_the_opt_out_still_holds(monkeypatch):
    monkeypatch.delenv("BLACKEX_DISABLE_LAZY_INSTALLS", raising=False)
    env = blackex_child_env(("PATH",), HOME="/nonexistent")
    assert env["BLACKEX_DISABLE_LAZY_INSTALLS"] == "1"
    assert env["HOME"] == "/nonexistent"


def test_prebuilt_tui_env_resolves_node_with_lazy_installs_off(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not on PATH")
    home = tmp_path / "home"
    blackex_home = home / ".blackex"
    tui_dir = tmp_path / "tui"
    entry = tui_dir / "dist" / "entry.js"
    entry.parent.mkdir(parents=True)
    entry.write_text("", encoding="utf-8")

    env = blackex_child_env(
        lambda k: not k.startswith("BLACKEX_"),
        HOME=str(home),
        BLACKEX_HOME=str(blackex_home),
        PYTHONPATH=str(REPO_ROOT),
        **prebuilt_tui_env(tui_dir),
    )
    probe = (
        "import json, sys; from pathlib import Path; "
        "from blackex_cli.main_tui_launch import _make_tui_argv; "
        "argv, cwd = _make_tui_argv(Path(sys.argv[1]), tui_dev=False); "
        "print(json.dumps({'argv': argv, 'cwd': str(cwd)}))"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe, str(tmp_path / "missing-ui-tui")],
        env=env, capture_output=True, text=True, timeout=60, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"argv": [node, "--expose-gc", str(entry)], "cwd": str(tui_dir)}
    assert not (blackex_home / "tools").exists()
