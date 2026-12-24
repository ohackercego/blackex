"""Tests for get_blackex_home() profile-mode fallback warning.

Regression test for https://github.com/NousResearch/blackex/issues/18594.

When BLACKEX_HOME is unset but an active_profile file indicates a non-default
profile is active, get_blackex_home() should:
  1. STILL return ~/.blackex (raising would brick 30+ module-level callers)
  2. Emit a loud one-shot warning to stderr so operators can diagnose
     cross-profile data contamination after the fact.

The warning goes to stderr directly (not through logging) because this
function is called at module-import time from 30+ sites, often before the
logging subsystem has been configured.
"""

from pathlib import Path

import pytest


@pytest.fixture
def fresh_constants(monkeypatch, tmp_path):
    """Import blackex_constants fresh and reset the one-shot warn flag."""
    import importlib
    import blackex_constants
    importlib.reload(blackex_constants)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("BLACKEX_HOME", raising=False)
    return blackex_constants


class TestGetBlackexHomeProfileWarning:
    @pytest.mark.platforms("linux")
    def test_classic_mode_no_active_profile_no_warning(
        self, fresh_constants, tmp_path, capsys
    ):
        """Classic mode: no active_profile file → silent, returns ~/.blackex."""
        result = fresh_constants.get_blackex_home()
        assert result == tmp_path / ".blackex"
        assert "BLACKEX_HOME fallback" not in capsys.readouterr().err


    @pytest.mark.platforms("linux")
    def test_named_profile_unset_home_warns_once(
        self, fresh_constants, tmp_path, capsys
    ):
        """active_profile=coder + BLACKEX_HOME unset → warn loudly, still return fallback."""
        blackex_dir = tmp_path / ".blackex"
        blackex_dir.mkdir()
        (blackex_dir / "active_profile").write_text("coder\n")

        result = fresh_constants.get_blackex_home()

        # 1. Still returns the fallback — no import-time crash
        assert result == tmp_path / ".blackex"
        # 2. Stderr got the warning exactly once
        err = capsys.readouterr().err
        assert err.count("BLACKEX_HOME fallback") == 1
        assert "'coder'" in err

        # 3. One-shot: second and third calls don't re-warn
        fresh_constants.get_blackex_home()
        fresh_constants.get_blackex_home()
        err2 = capsys.readouterr().err
        assert "BLACKEX_HOME fallback" not in err2

    def test_blackex_home_set_suppresses_warning(
        self, fresh_constants, tmp_path, capsys, monkeypatch
    ):
        """Even if active_profile is 'coder', setting BLACKEX_HOME suppresses warning."""
        profile_dir = tmp_path / ".blackex" / "profiles" / "coder"
        profile_dir.mkdir(parents=True)
        (tmp_path / ".blackex" / "active_profile").write_text("coder\n")
        monkeypatch.setenv("BLACKEX_HOME", str(profile_dir))

        result = fresh_constants.get_blackex_home()

        assert result == profile_dir
        assert "BLACKEX_HOME fallback" not in capsys.readouterr().err

    @pytest.mark.platforms("linux")
    def test_unreadable_active_profile_no_crash(
        self, fresh_constants, tmp_path, capsys
    ):
        """active_profile that can't be decoded → fall through silently."""
        blackex_dir = tmp_path / ".blackex"
        blackex_dir.mkdir()
        # Write bytes that aren't valid utf-8
        (blackex_dir / "active_profile").write_bytes(b"\xff\xfe\x00\x00")

        result = fresh_constants.get_blackex_home()

        assert result == tmp_path / ".blackex"
        # Shouldn't crash; shouldn't warn either (can't tell what profile was intended)
        assert "BLACKEX_HOME fallback" not in capsys.readouterr().err


class TestBootReadersBeforeProfileOverride:
    """Readers that run before the CLI applies the sticky ``active_profile`` must not warn.

    ``blackex_bootstrap`` points ``TMPDIR`` at the scratch dir of the *process* home during
    import, and ``main._apply_profile_override`` re-homes the process a few lines later. A
    caller that already resolved its home must not send the policy back through
    ``get_blackex_home()``: for a sticky-profile user with ``BLACKEX_HOME`` unset in a plain
    shell that lookup falls back to the default profile and warns, on every ``blackex``
    command, while nothing lands in the wrong place. Same fix the parser's ``_cfg_path()``
    carries for the ``--no-config`` help string.
    """

    def test_scratch_export_uses_the_process_home_silently(
        self, fresh_constants, tmp_path, capsys
    ):
        """Boot scratch setup: silent, and pointed at the home the bootstrap resolved."""
        blackex_dir = tmp_path / ".blackex"
        (blackex_dir / "profiles" / "coder").mkdir(parents=True)
        (blackex_dir / "active_profile").write_text("coder\n")
        capsys.readouterr()  # drop anything the setup above printed

        env = {"PATH": "/usr/bin:/bin"}
        assert fresh_constants.apply_scratch_tmp_env(env) is True

        assert env["TMPDIR"] == str(blackex_dir / "cache" / "scratch")
        assert "BLACKEX_HOME fallback" not in capsys.readouterr().err

    def test_explicit_home_scratch_dir_never_reads_the_effective_home(
        self, fresh_constants, tmp_path, capsys
    ):
        """A caller that passes a home (`blackex doctor` for another profile) stays silent."""
        blackex_dir = tmp_path / ".blackex"
        profile_dir = blackex_dir / "profiles" / "coder"
        profile_dir.mkdir(parents=True)
        (blackex_dir / "active_profile").write_text("coder\n")
        capsys.readouterr()  # drop anything the setup above printed

        scratch = fresh_constants.get_scratch_dir(profile_dir)

        assert scratch == profile_dir / "cache" / "scratch"
        assert scratch.is_dir()
        assert "BLACKEX_HOME fallback" not in capsys.readouterr().err

