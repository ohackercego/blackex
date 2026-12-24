"""Testes da camada ofensiva (TDD): recon, probe, port scan, gate na sandbox."""
import sys, os, socket, sqlite3, tempfile, threading, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_decepticon import ofensivo as O
from blackex_decepticon.sandbox import SandboxLocal


def _db_com_escopo(host="exemplo.com"):
    d = tempfile.mkdtemp()
    db = os.path.join(d, "blackex_grafos.db")
    con = sqlite3.connect(db)
    con.executescript("""
CREATE TABLE IF NOT EXISTS bx_escopo (
  id INTEGER PRIMARY KEY AUTOINCREMENT, regra TEXT NOT NULL, alvo TEXT NOT NULL,
  UNIQUE(regra, alvo));
""")
    con.execute("INSERT INTO bx_escopo(regra, alvo) VALUES('allow',?)", (host,))
    con.commit(); con.close()
    O.__dict__["_GOV"] = None
    return db


def test_deny_bloca_antes_da_rede():
    """Modelo ARTEX: escopo e cobertura; deny e o que bloqueia."""
    db = _db_com_escopo("exemplo.com")
    import blackex_artex.gate as G, sqlite3
    con = sqlite3.connect(db)
    con.execute("INSERT OR IGNORE INTO bx_escopo(regra, alvo) VALUES('deny','evil.com')")
    con.commit(); con.close()
    G.__dict__["_db"] = lambda: db
    r = O.blackex_recon("evil.com")
    dados = json.loads(r)
    assert dados["success"] is False and "deny" in dados["error"], dados


def test_recon_localhost_permitido_com_escopo():
    # usa 127.0.0.1: o escopo do teste permite localhost (gate tratra .local
    # como local, mas o allow explicito tambem vale) — servimos um HTTP local
    db = _db_com_escopo("localhost")
    import blackex_artex.gate as G
    G.__dict__["_db"] = lambda: db
    srv, porta = _servidor_local()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        # o recon usa o nome do host; localhost resolve para 127.0.0.1
        r = O.blackex_recon("localhost", portas=str(porta))
        dados = json.loads(r)
        assert dados["success"] is True, dados
        recon = dados["recon"]
        assert recon["dns"]["A/AAAA"], "localhost deve resolver"
        assert porta in recon["portas"], recon["portas"]
        url_http = [u for u in recon["http"] if u.endswith(f":{porta}/") or u == f"http://localhost/"]
        assert url_http, recon["http"]
        http_info = recon["http"][url_http[0]]
        assert http_info["status"] == 200
        assert "nginx" in http_info["tecnologias"], http_info
        assert http_info["troca_id"] > 0, "troca capturada como evidencia"
    finally:
        srv.shutdown()


def _servidor_local():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"<html><head><title>T3</title></head><body>nginx-ish</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Server", "nginx/1.27")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    return srv, srv.server_address[1]


def test_http_probe_captura_evidencia():
    db = _db_com_escopo("localhost")
    import blackex_artex.gate as G
    G.__dict__["_db"] = lambda: db
    srv, porta = _servidor_local()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        r = O.blackex_http_probe("GET", f"http://localhost:{porta}/", headers='{"X-T": "1"}')
        dados = json.loads(r)
        assert dados["success"] is True, dados
        assert dados.get("troca_id", 0) > 0, dados
        assert dados.get("status") == 200 and dados.get("headers", {}).get("Content-Type", "").startswith("text/html"), dados
    finally:
        srv.shutdown()


def test_http_probe_deny_bloca_sem_rede():
    db = _db_com_escopo("exemplo.com")
    import blackex_artex.gate as G, sqlite3
    con = sqlite3.connect(db)
    con.execute("INSERT OR IGNORE INTO bx_escopo(regra, alvo) VALUES('deny','evil.com')")
    con.commit(); con.close()
    G.__dict__["_db"] = lambda: db
    r = O.blackex_http_probe("GET", "https://evil.com/")
    dados = json.loads(r)
    assert dados["success"] is False and "deny" in dados["error"], dados


def test_port_scan_com_metodo_direto():
    db = _db_com_escopo("localhost")
    import blackex_artex.gate as G
    G.__dict__["_db"] = lambda: db
    abertas = O.port_scan("localhost", (80, 9999, 12345))
    assert isinstance(abertas, list)


def test_gate_cobre_a_sandbox():
    db = _db_com_escopo("exemplo.com")
    import blackex_artex.gate as G, sqlite3
    con = sqlite3.connect(db)
    con.execute("INSERT OR IGNORE INTO bx_escopo(regra, alvo) VALUES('deny','evil.com')")
    con.commit(); con.close()
    G.__dict__["_db"] = lambda: db
    msg = G.gate("blackex_sbx_exec", {"comando": "curl https://evil.com/x"})
    assert msg and "evil.com" in msg, msg
    # sem deny: passa (e o host entra como cobertura)
    msg2 = G.gate("blackex_sbx_exec", {"comando": "curl https://alvo.com/x"})
    assert msg2 is None, msg2
    msg3 = G.gate("blackex_sbx_exec", {"comando": "ls -la"})
    assert msg3 is None, msg3


def test_sandbox_roda_ferramenta_ofensiva_local():
    sb, ws = None, None
    d = tempfile.mkdtemp()
    sb = SandboxLocal(d)
    r = sb.executar("echo ofensivo && dig +short localhost A 2>/dev/null | head -2")
    assert r.codigo == 0 and "ofensivo" in r.stdout, r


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
