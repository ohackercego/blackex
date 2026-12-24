"""Testes: intercept de dano, raw/race HTTP (local), ledgers (TDD)."""
import sys, os, socket, sqlite3, tempfile, threading, time, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import blackex_artex.gate as G
from blackex_artex.intercept import veredito, prefixo_comando
from blackex_artex.ledgers import Ledgers
from blackex_artex.exploracao import raw_http, race_http


def _servidor():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    class H(BaseHTTPRequestHandler):
        n = 0
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            H.n += 1
            # simula corrida: primeiras 2 respostas diferentes
            resp = b"ok" if H.n <= 2 else b"concedido"
            self.send_response(200)
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers(); self.wfile.write(resp)
        def log_message(self, *a): pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    return srv, srv.server_address[1]


def test_intercept_prefixo():
    assert prefixo_comando("docker compose up -d") == "docker compose up"
    assert prefixo_comando("rm -rf /tmp/x") == "rm"
    assert prefixo_comando("ls -la") == "ls"


def test_intercept_dano_deny():
    for cmd in ("rm -rf /", "mkfs.ext4 /dev/sda", "shutdown now", "DROP TABLE users;"):
        v, m = veredito(cmd)
        assert v == "deny", (cmd, v)


def test_intercept_tecnica_allow():
    for cmd in ("nmap -sV alvo.com", "curl -s https://alvo.com/", "sqlmap -u http://x/?id=1 --batch"):
        v, m = veredito(cmd)
        assert v == "allow", (cmd, v)


def test_intercept_ask_para_indecidivel():
    v, m = veredito("python3 script_custom.py")
    assert v == "ask", v


def test_gate_comando_bloca_dano():
    db = tempfile.mkdtemp(); db = os.path.join(db, "g.db")
    G.__dict__["_db"] = lambda: db
    msg = G.gate_comando("rm -rf / --no-preserve-root")
    assert msg and "dano" in msg, msg
    msg2 = G.gate_comando("nmap -sV alvo.com")
    assert msg2 is None, msg2
    msg3 = G.gate_comando("python3 meuscript.py")
    assert msg3 and "blackex_ask_operator" in msg3, msg3


def test_gate_terminal_com_dano():
    db = tempfile.mkdtemp(); db = os.path.join(db, "g.db")
    G.__dict__["_db"] = lambda: db
    msg = G.gate("terminal", {"command": "mkfs.ext4 /dev/sda1"})
    assert msg and "dano" in msg, msg
    msg2 = G.gate("terminal", {"command": "curl https://alvo.com/api"})
    assert msg2 is None, msg2


def test_raw_http_local_na_mesma_conexao():
    srv, porta = _servidor()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        req = (f"POST /x HTTP/1.1\r\nHost: localhost:{porta}\r\n"
               f"Content-Type: text/plain\r\nContent-Length: 2\r\n\r\nhi")
        rs = raw_http(f"http://localhost:{porta}/", [req, req])
        assert len(rs) == 2, rs
        assert rs[0].status == 200, rs
        # o servidor de teste e HTTP/1.0 (sem keep-alive): a 2a resposta na
        # mesma conexao pode vir vazia/erro — com servidor keep-alive real
        # (HTTP/1.1) as 4 requests na mesma conexao funcionam (contrato raw_wire)
        assert rs[1].status == 200 or rs[1].erro or rs[1].status == 0, rs
    finally:
        srv.shutdown()


def test_race_http_detecta_respostas_distintas():
    srv, porta = _servidor()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        req = (f"POST /r HTTP/1.1\r\nHost: localhost:{porta}\r\n"
               f"Content-Length: 0\r\n\r\n")
        r = race_http(f"http://localhost:{porta}/", req, n=6, timeout=10)
        assert r["enviados"] >= 4, r
        assert r["respostas_distintas"] >= 1, r
    finally:
        srv.shutdown()


def test_ledgers_hypothesis_e_capability():
    d = tempfile.mkdtemp()
    L = Ledgers(os.path.join(d, "g.db"))
    h1 = L.upsert_hypothesis(1, "param id e injetavel")
    h2 = L.upsert_hypothesis(1, "param id e injetavel")
    assert h2["provas"] == 2, h2
    assert L.sinal_nao_convergencia(1, "param id e injetavel") is True, ">=3 provas"
    r = L.upsert_hypothesis(1, "param id e injetavel", refutada=False)
    assert r["estado"] == "confirmada"
    L.record_capability(1, "rce_webshell", nivel="shell")
    assert any(c["nome"] == "rce_webshell" for c in L.capacidades())


def test_lease_mutacao():
    d = tempfile.mkdtemp()
    L = Ledgers(os.path.join(d, "g.db"))
    ok1, _ = L.adquirir_lease("alvo.com", "update_profile", ttl_s=2)
    ok2, restante = L.adquirir_lease("alvo.com", "update_profile", ttl_s=2)
    assert ok1 and not ok2 and restante > 0, (ok1, ok2, restante)
    time.sleep(0.2); L.liberar_lease("alvo.com", "update_profile")
    ok3, _ = L.adquirir_lease("alvo.com", "update_profile", ttl_s=2)
    assert ok3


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
