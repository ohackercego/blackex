"""A stopped systemd unit whose ExecStart starts the backend through ``env`` (``/usr/bin/env BLACKEX_HOME=/srv/other
blackex dashboard``): ``env``'s pairs come after systemd's ``Environment=``, so that unit may serve another home.
``systemctl show`` joins the arguments with spaces and systemd expands ``$`` in them when it runs the command, so
the planner's ownership check (shared with ``blackex update``'s old-backend notice) does not try to read the
values on that line. A home variable set or unset there, or an option that changes the environment as a whole,
makes the owner unknown: the dry run refuses rather than claim the unit. A line that sets only other variables
leaves the home to the unit's environment, as on main. Follow-up to #157403 and #157484.
"""

from __future__ import annotations

import shlex
import subprocess
import types

import pytest

from blackex_cli import gateway_migrate_backends_apply as engine
from blackex_cli.gateway_migrate_backends import BackendItem
from tests.blackex_cli.gateway_migrate_backends_apply.test_launcher_templates import (
    _LAUNCHER_ONLY,
    TemplateHost,
    _dotenv,
    _template_blockers,
)
from tests.blackex_cli.test_gateway_migrate_backends_apply import FakeHost, _plan

_BLACKEX = "/venv/bin/python -m blackex_cli.main dashboard --no-open --host 127.0.0.1 --port 9119"
_TEMPLATE = "BLACKEX_DASHBOARD_BASIC_AUTH_USERNAME=admin\nBLACKEX_DASHBOARD_BASIC_AUTH_PASSWORD=${SOMEVAR}\n"


def _exec_start(argv: list[str]) -> str:
    """``systemctl show -p ExecStart``'s value for a unit whose ExecStart has the arguments *argv*. systemd prints
    them joined by spaces and unquoted (measured on systemd 255): ``"A=1 b"`` shows as ``A=1 b``."""
    return f"{{ path=/usr/bin/env ; argv[]={' '.join(argv)} ; ignore_errors=no ; start_time=[n/a] ; pid=0 ; code=(null) }}"


class StoppedUserUnitHost(FakeHost):
    """A stopped user unit the report found by name: its environment is *environment*; its ExecStart is *argv*,
    a command line as written in the unit file (split like systemd does, for these quotes)."""

    def __init__(self, home, argv, *, environment=None):
        super().__init__(home)
        self.old["active"] = False
        self.exact = shlex.split(argv)
        self.environment = dict(environment or {})

    def backends(self):
        return [BackendItem(supervisor="systemd", running=False, unit="blackex-dashboard.service", scope="user",
                            state="enabled", blackex_home=self.environment.get("BLACKEX_HOME"))]

    def unit_environment(self, unit, scope):
        return dict(self.environment), None

    def unit_launcher_env(self, unit, scope):
        return dict(self.environment)

    def unit_props(self, unit, scope):
        return {**super().unit_props(unit, scope), "ExecStart": _exec_start(self.exact)}

    def default_home(self, env=None):
        return "HOME" not in (env or {})  # a unit that keeps the account's HOME runs this (default) home


def _owner_blocker(out):
    (blocker,) = [b for b in out["plan"]["blockers"] if b.startswith("Cannot tell which Blackex home")]
    return blocker


@pytest.mark.parametrize(("argv", "why"), [
    (f"/usr/bin/env BLACKEX_HOME=/srv/other {_BLACKEX}", "sets BLACKEX_HOME"),  # the original report
    (f"/usr/bin/env BLACKEX_HOME={{home}} {_BLACKEX}", "sets BLACKEX_HOME"),  # this home: still not read (conservative)
    (f"/usr/bin/env 'BLACKEX_HOME={{home}} Archive' {_BLACKEX}", "sets BLACKEX_HOME"),  # a space inside the argument
    (f"/usr/bin/env BLACKEX_HOME=/srv/other${{SUFFIX}}/.blackex {_BLACKEX}", "sets BLACKEX_HOME"),  # expanded by systemd
    (f"/usr/bin/env -- A=1 BLACKEX_HOME=/srv/other {_BLACKEX}", "sets BLACKEX_HOME"),
    (f"/usr/bin/env A=1 /usr/bin/env BLACKEX_HOME=/srv/other {_BLACKEX}", "sets BLACKEX_HOME"),
    (f"/usr/bin/env HOME=/home/other {_BLACKEX}", "sets HOME"),
    (f"/usr/bin/env -u BLACKEX_HOME {_BLACKEX}", "unsets BLACKEX_HOME"),
    (f"/usr/bin/env -uBLACKEX_HOME {_BLACKEX}", "unsets BLACKEX_HOME"),
    (f"/usr/bin/env --unset=HOME {_BLACKEX}", "unsets HOME"),
    (f"/usr/bin/env -i PATH=/usr/bin {_BLACKEX}", "with -i"),
    (f"/usr/bin/env - PATH=/usr/bin {_BLACKEX}", "with -,"),
    (f"/usr/bin/env --ignore-environment {_BLACKEX}", "with --ignore-environment"),
    (f"/usr/bin/env -S 'A=1 {_BLACKEX}'", "with -S"),
    (f"/usr/bin/env '--split-string=A=1' {_BLACKEX}", "with --split-string=A=1"),
    (f"/usr/bin/env -vi {_BLACKEX}", "with -vi"),
    (f"/usr/bin/env --argv0=x {_BLACKEX}", "with --argv0=x"),
    (f"/usr/bin/env $PAIRS {_BLACKEX}", "$ substitution"),  # systemd may split $PAIRS into assignments
    # a $ in an option or its operand: `Environment=DROP=BLACKEX_HOME` makes `-u ${DROP}` unset the home
    (f"/bin/env -u ${{DROP}} {_BLACKEX}", "$ substitution"),
    (f"/bin/env -u $DROP {_BLACKEX}", "$ substitution"),
    (f"/bin/env -u${{DROP}} {_BLACKEX}", "$ substitution"),
    (f"/bin/env --unset=${{DROP}} {_BLACKEX}", "$ substitution"),
    (f"/bin/env -C ${{DIR}} {_BLACKEX}", "$ substitution"),
    (f"/usr/bin/env ${{N}}=x {_BLACKEX}", "$ substitution"),
])
def test_an_env_line_that_may_set_the_home_makes_the_owner_unknown(home, capsys, argv, why):
    host = StoppedUserUnitHost(home, argv.replace("{home}", str(home)), environment={"BLACKEX_HOME": str(home)})

    code, out = _plan(host, capsys)

    assert code == engine.EXIT_BLOCKED and out["steps"] == []
    blocker = _owner_blocker(out)
    assert why in blocker and "blackex-dashboard.service" in blocker
    assert "Environment= rather than on the env line" in blocker
    assert "systemctl --user disable --now blackex-dashboard.service" in blocker


@pytest.mark.parametrize("argv", [
    f"/usr/bin/env TRACE_ID=${{INVOCATION_ID}} {_BLACKEX}",  # sets another variable from systemd's own
    f"/usr/bin/env PYTHONUNBUFFERED=1 A=b {_BLACKEX}",
    f"/usr/bin/env -u PYTHONPATH -C /srv LANG=C.UTF-8 {_BLACKEX}",
    f"/bin/env -u PYTHONWARNINGS A=${{B}}x {_BLACKEX}",  # a literal -u name; $ only inside another value
    f"/usr/bin/env {_BLACKEX}",  # no assignment at all
    f"/usr/bin/env -v -- {_BLACKEX}",
    f"env -0 /usr/bin/env {_BLACKEX}",
    _BLACKEX,  # no launcher
])
def test_an_env_line_that_sets_only_other_variables_is_judged_by_the_units_environment(home, capsys, argv):
    ours = StoppedUserUnitHost(home, argv, environment={"BLACKEX_HOME": str(home)})
    other = StoppedUserUnitHost(home, argv, environment={"BLACKEX_HOME": "/srv/other"})
    default = StoppedUserUnitHost(home, argv)  # no BLACKEX_HOME: the account's default home, this one here

    assert _plan(ours, capsys)[0] == engine.EXIT_OK and _plan_steps(ours, capsys)
    code, out = _plan(other, capsys)
    assert code == engine.EXIT_OK and out["plan"]["nothing_to_do"] and out["steps"] == []
    assert _plan_steps(default, capsys)


def _plan_steps(host, capsys):
    code, out = _plan(host, capsys)
    assert code == engine.EXIT_OK and not out["plan"]["blockers"]
    return out["steps"]


# --- a .env sign-in template that reads a variable the env line sets: its value there is not read


def _env_line_host(home, argv, *, gateway_env):
    host = StoppedUserUnitHost(home, argv, environment={"BLACKEX_HOME": str(home), "COMMON": "sample",
                                                         "SOMEVAR": "sample"})
    host.gateway_environment = lambda: (dict(gateway_env), None)
    return host


def test_a_template_reading_a_variable_the_env_line_sets_is_refused(home, capsys):
    """`ExecStart=/usr/bin/env SOMEVAR=${COMMON} ...`: systemd runs it with SOMEVAR=sample, the gateway's value
    too, but the planner does not read values on that line, so it refuses (a known conservative refusal)."""
    _dotenv(home, _TEMPLATE)
    host = _env_line_host(home, f"/usr/bin/env SOMEVAR=${{COMMON}} {_BLACKEX}", gateway_env={"SOMEVAR": "sample"})

    code, out = _plan(host, capsys)

    assert code == engine.EXIT_BLOCKED and out["steps"] == []
    (blocker,) = _template_blockers(out)
    assert "SOMEVAR is set on the env line of the old backend's ExecStart" in blocker


@pytest.mark.parametrize(("dotenv", "argv"), [
    (_TEMPLATE, f"/usr/bin/env TRACE_ID=${{INVOCATION_ID}} {_BLACKEX}"),  # the line sets another variable
    (_TEMPLATE, _BLACKEX),  # no launcher: compared as before
    ("BLACKEX_DASHBOARD_BASIC_AUTH_USERNAME=admin\nBLACKEX_DASHBOARD_BASIC_AUTH_PASSWORD=plain-pw\n",
     f"/usr/bin/env SOMEVAR=${{COMMON}} {_BLACKEX}"),  # a literal .env reads nothing
])
def test_a_template_not_reading_the_env_lines_variables_is_compared_as_before(home, capsys, dotenv, argv):
    _dotenv(home, dotenv)
    host = _env_line_host(home, argv, gateway_env={"SOMEVAR": "sample"})

    code, out = _plan(host, capsys)

    assert code == engine.EXIT_OK and out["steps"] and not out["plan"]["blockers"]


@pytest.mark.parametrize("argv", [
    # systemd's joined line hides argument boundaries: a -u or -C operand may be other than it looks
    f"/bin/env -C '/srv/build -u AUX' {_BLACKEX}",  # a directory named "build -u AUX": AUX stays set
    f"/bin/env -u 'AUX ' {_BLACKEX}",  # unsets "AUX ", not AUX
    f"/bin/env -u AUX {_BLACKEX}",  # really unsets AUX: still refused (conservative)
    f"/bin/env --unset=AUX {_BLACKEX}",
    f"/bin/env -uAUX {_BLACKEX}",
    f"/bin/env -C /srv {_BLACKEX}",
    f"/bin/env --chdir=/srv {_BLACKEX}",
])
def test_a_template_with_an_env_line_that_unsets_or_changes_directory_is_refused(home, capsys, argv):
    """`Environment=AUX=unit`, `.env` `OIDC_CLIENT_ID=${AUX:-fallback}`: whether the old backend saw `unit` or
    `fallback` depends on argument boundaries `systemctl show` does not keep, so the value is unknown."""
    _dotenv(home, "BLACKEX_DASHBOARD_OIDC_CLIENT_ID=${AUX:-fallback}\n")
    host = StoppedUserUnitHost(home, argv, environment={"BLACKEX_HOME": str(home), "AUX": "unit"})
    host.gateway_environment = lambda: ({"AUX": "unit"}, None)  # the same value, were the line readable

    code, out = _plan(host, capsys)

    assert code == engine.EXIT_BLOCKED and out["steps"] == []
    (blocker,) = _template_blockers(out)
    assert "changes the environment in a way this check cannot read" in blocker
    assert "Put the literal value in" in blocker


@pytest.mark.parametrize(("argv", "dotenv"), [
    (f"/bin/env -u AUX {_BLACKEX}", "BLACKEX_DASHBOARD_OIDC_CLIENT_ID=literal-id\n"),  # a literal .env reads nothing
    (f"/bin/env TRACE_ID=${{INVOCATION_ID}} {_BLACKEX}", "BLACKEX_DASHBOARD_OIDC_CLIENT_ID=${AUX:-fallback}\n"),
    (_BLACKEX, "BLACKEX_DASHBOARD_OIDC_CLIENT_ID=${AUX:-fallback}\n"),  # no launcher
])
def test_a_template_without_an_unreadable_env_line_is_compared_as_before(home, capsys, argv, dotenv):
    _dotenv(home, dotenv)
    host = StoppedUserUnitHost(home, argv, environment={"BLACKEX_HOME": str(home), "AUX": "unit"})
    host.gateway_environment = lambda: ({"AUX": "unit"}, None)

    code, out = _plan(host, capsys)

    assert code == engine.EXIT_OK and out["steps"] and not out["plan"]["blockers"]


@pytest.mark.parametrize(("line", "code"), [("SOMEVAR=other", engine.EXIT_BLOCKED), ("", engine.EXIT_UNSUPPORTED),
                                            ("-u SOMEVAR", engine.EXIT_BLOCKED)])
def test_a_by_hand_move_refuses_a_template_reading_the_env_lines_variable(home, capsys, line, code):
    """A system unit (moved by hand): the gateway has the unit's SOMEVAR, so only the env line can change it
    (`-u SOMEVAR`: the old backend resolved ${SOMEVAR} blank, the gateway would not)."""
    _dotenv(home, _TEMPLATE)
    host = TemplateHost(home, supervisor="systemd", scope="system", gateway_env={"SOMEVAR": _LAUNCHER_ONLY})
    props = host.unit_props
    host.unit_props = lambda unit, scope: {**props(unit, scope),
                                           "ExecStart": _exec_start(shlex.split(f"/usr/bin/env {line} {_BLACKEX}"))}

    got, out = _plan(host, capsys)

    assert got == code and bool(_template_blockers(out)) is (code == engine.EXIT_BLOCKED)


# --- the update notice shares the check


def _notice_setup(tmp_path, monkeypatch, units: dict[str, tuple[str, str]]):
    """*units*: name -> (Environment= line, ExecStart). Returns (root, items by name)."""
    import pwd  # POSIX only, like these tests

    import blackex_cli.gateway_migrate_backends_host as backends_host
    from tests.blackex_cli.test_update_old_backend_notice import _standard_root

    root = _standard_root(tmp_path, monkeypatch)
    # The account's home is tmp_path, so a unit that names no home of its own would run this one.
    monkeypatch.setattr(pwd, "getpwnam", lambda _name: types.SimpleNamespace(pw_dir=str(tmp_path)))

    def fake_systemctl(scope, args, **kwargs):
        if args[:1] == ["show-environment"]:
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        if args[:1] == ["show"] and args[1] in units:
            environment, argv = units[args[1]]
            shown = (f"Environment={environment.replace('{root}', str(root))}\nEnvironmentFiles=\n"
                     f"ExecStart={_exec_start(shlex.split(argv.replace('{root}', str(root))))}\n")
            return subprocess.CompletedProcess(args, 0, stdout=shown, stderr="")
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="not found")

    monkeypatch.setattr(backends_host, "_systemctl", fake_systemctl)
    return root, {name: BackendItem("systemd", False, unit=name, scope="user", state="enabled") for name in units}


@pytest.mark.platforms("posix")  # the fake systemd reads POSIX unit paths
def test_the_update_notice_names_neither_a_foreign_nor_an_unknown_env_line_unit(tmp_path, monkeypatch):
    import blackex_cli.gateway_migrate_backends as backends
    from blackex_cli.update_backend_notice import old_backend_notice

    root, items = _notice_setup(tmp_path, monkeypatch, {
        "blackex-dashboard-other.service": ("", f"/usr/bin/env BLACKEX_HOME=/srv/other {_BLACKEX}"),
        "blackex-dashboard-trace.service": ("BLACKEX_HOME={root}", f"/usr/bin/env TRACE_ID=${{INVOCATION_ID}} {_BLACKEX}"),
        "blackex-dashboard-plain.service": ("BLACKEX_HOME={root}", f"/usr/bin/env {_BLACKEX}"),
        "blackex-dashboard-home.service": ("", f"/usr/bin/env BLACKEX_HOME={{root}} {_BLACKEX}"),
    })

    def notice_for(name):
        monkeypatch.setattr(backends, "collect_backends", lambda: [items[name]])
        return old_backend_notice(root)

    assert notice_for("blackex-dashboard-other.service") is None
    assert notice_for("blackex-dashboard-home.service") is None  # unknown: never claimed
    assert "blackex-dashboard-trace.service" in notice_for("blackex-dashboard-trace.service")
    assert "blackex-dashboard-plain.service" in notice_for("blackex-dashboard-plain.service")


@pytest.mark.parametrize(("argv", "refused"), [
    # systemd shows "NOTE=two words" as NOTE=two words: the pairs seem to end at `words`, but SOMEVAR is still set
    (f'/bin/env "NOTE=two words" SOMEVAR=launcher-only {_BLACKEX}', True),
    (f'/bin/env "NOTE=two words" OTHER=1 SOMEVAR=launcher-only {_BLACKEX}', True),
    (f'/bin/env "NOTE=two words" {_BLACKEX}', False),  # control: nothing assigned after the quoted value
    (f"/bin/env NOTE=one {_BLACKEX}", False),  # control: a plain pair of another variable
])
def test_a_quoted_value_on_the_env_line_does_not_hide_a_later_assignment(home, capsys, argv, refused):
    _dotenv(home, _TEMPLATE)
    host = StoppedUserUnitHost(home, argv, environment={"BLACKEX_HOME": str(home), "SOMEVAR": "same"})
    host.gateway_environment = lambda: ({"SOMEVAR": "same"}, None)

    code, out = _plan(host, capsys)

    if refused:
        assert code == engine.EXIT_BLOCKED and out["steps"] == []
        (blocker,) = _template_blockers(out)
        assert "SOMEVAR" in blocker
    else:
        assert code == engine.EXIT_OK and out["steps"] and not out["plan"]["blockers"]


def test_a_quoted_value_on_the_env_line_does_not_hide_a_later_home(home, capsys):
    host = StoppedUserUnitHost(home, f'/bin/env "NOTE=two words" BLACKEX_HOME=/srv/other {_BLACKEX}',
                               environment={"BLACKEX_HOME": str(home)})

    code, out = _plan(host, capsys)

    assert code == engine.EXIT_BLOCKED and out["steps"] == []
    assert "which sets BLACKEX_HOME on that line" in _owner_blocker(out)
