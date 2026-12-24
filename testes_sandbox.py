"""Testes da sandbox Blackex (TDD): bloqueios, timeout, daemon HTTP."""
import sys, os, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_decepticon.sandbox import SandboxLocal, SandboxDaemon, cliente_exec


def _sb():
    d = tempfile.mkdtemp()
    return SandboxLocal(d), d


def test_comando_perigoso_bloqueado():
    sb, _ = _sb()
    r = sb.executar("sudo rm -rf /")
    assert r.bloqueado and "sudo" in r.motivo, r
    r2 = sb.executar("echo x; mkfs.ext4 /dev/sda")
    assert r2.bloqueado, r2


def test_comando_roda_isolado_com_cwd_e_env():
    sb, ws = _sb()
    r = sb.executar("pwd && echo $PATH && echo $HOME")
    assert str(ws) in r.stdout, r
    assert "/usr/local/bin:/usr/bin:/bin" in r.stdout
    assert r.codigo == 0


def test_timeout_durao():
    sb, _ = _sb()
    t0 = time.monotonic()
    r = sb.executar("sleep 30", timeout=2)
    dt = time.monotonic() - t0
    assert r.codigo == -1 and "timeout" in r.stderr.lower(), r
    assert dt < 10, f"timeout nao respeitado: {dt:.1f}s"


def test_erro_de_comando_vem_com_codigo():
    sb, _ = _sb()
    r = sb.executar("exit 7")
    assert r.codigo == 7


def test_daemon_http_ciclo_completo():
    d = tempfile.mkdtemp()
    daemon = SandboxDaemon(d)
    porta = daemon.iniciar()
    try:
        r = cliente_exec(porta, "echo sandbox-ok && pwd")
        assert r["codigo"] == 0 and "sandbox-ok" in r["stdout"], r
        r2 = cliente_exec(porta, "sudo x")
        assert r2["bloqueado"], r2
    finally:
        daemon.parar()


def test_daemon_path_errado_404():
    from urllib.request import urlopen
    from urllib.error import HTTPError
    d = tempfile.mkdtemp()
    daemon = SandboxDaemon(d)
    porta = daemon.iniciar()
    try:
        try:
            urlopen(f"http://127.0.0.1:{porta}/outra", data=b"{}", timeout=5)
            raise AssertionError("deveria 404")
        except HTTPError as e:
            assert e.code == 404
    finally:
        daemon.parar()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    falhas = 0
    for fn in fns:
        try:
            fn(); print(f"PASS {fn.__name__}")
        except AssertionError as e:
            falhas += 1; print(f"FAIL {fn.__name__}: {e}")
        except Exception as e:
            falhas += 1; print(f"ERROR {fn.__name__}: {type(e).__name__}: {e}")
    print(f"{len(fns)-falhas}/{len(fns)} pass")
    sys.exit(1 if falhas else 0)
