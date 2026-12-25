"""Testes: llmpool (failover/saúde), notify (PII/SSRF), traffic (proxy de gravação), llmrec."""
import sys, os, tempfile, sqlite3, json, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.llmpool import Pool, Member, RateLimiter, RateLimit
from blackex_artex.notify import mascarar_pii, entregar
from blackex_artex.orcamento import BudgetLedger


def test_pool_proximo_por_prioridade():
    p = Pool([Member(1, "nvidia", "nemotron", 10), Member(2, "unrestricted", "deepseek", 20)])
    assert p.proximo().nome == "nvidia"


def test_pool_soft_nao_derruba():
    p = Pool([Member(1, "nvidia", "nemotron", 10), Member(2, "unr", "deepseek", 20)])
    p.record_call(p.membros[0], "soft")
    # o soft fica no cooldown (120s), o proximo assume
    assert p.proximo().nome == "unr"
    # a saude do soft NAO vira fail/hard (o perfil preferido volta)
    assert p.membros[0].saude == "soft" and p.membros[0].cooldown_ate > 0
    p.membros[0].cooldown_ate = 0
    assert p.proximo().nome == "nvidia"


def test_pool_fail_benca():
    p = Pool([Member(1, "nvidia", "nemotron", 10), Member(2, "unr", "deepseek", 20)])
    p.record_call(p.membros[0], "fail")
    assert p.proximo().nome == "unr"
    p.record_call(p.membros[0], "fail")
    assert p.membros[0].cooldown_ate > 0


def test_pool_hard_fora():
    p = Pool([Member(1, "nvidia", "nemotron", 10)])
    p.record_call(p.membros[0], "hard")
    assert p.proximo() is None


def test_mascarar_pii():
    t = "o email juan@exemplo.com liga +5511999999999 token abcdef0123456789abcdef0123456789"
    m = mascarar_pii(t)
    assert "juan@exemplo.com" not in m and "[email]" in m
    assert "+5511999999999" not in m and "[tel]" in m
    assert "abcdef0123456789" not in m and "[token]" in m


def test_notify_webhook_host_privado_bloqueado():
    r = entregar("resumo", webhook_url="http://192.168.1.1/hook")
    assert r["entregues"] == [] and any("privado" in f for f in r["falhas"]), r


def test_llmregistrar_usage():
    L = BudgetLedger(tokens_max=1000, steps_max=10)
    L.registrar_usage("nvidia", tokens_entrada=500, tokens_saida=100, custo_micros=3)
    L.registrar_usage("unr", tokens_entrada=200, tokens_saida=50)
    assert len(L._llm_usage) == 2
    assert L._llm_usage[0]["perfil"] == "nvidia"


def test_traffic_proxy_grava_e_denies():
    from blackex_artex.trafico import ProxyDeTrafego
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    d = tempfile.mkdtemp()
    db = os.path.join(d, "g.db")
    con = sqlite3.connect(db)
    con.executescript("""CREATE TABLE IF NOT EXISTS bx_escopo (
  id INTEGER PRIMARY KEY AUTOINCREMENT, regra TEXT NOT NULL, alvo TEXT NOT NULL,
  origem TEXT NOT NULL DEFAULT 'operador', UNIQUE(regra, alvo));
CREATE TABLE IF NOT EXISTS bx_trocas (
  id INTEGER PRIMARY KEY AUTOINCREMENT, metodo TEXT, url TEXT, host TEXT,
  req_headers TEXT, req_body BLOB, status INTEGER, resp_headers TEXT,
  resp_body BLOB, latencia_ms REAL, req_sha256 TEXT, resp_sha256 TEXT, criado_em REAL);""")
    con.execute("INSERT INTO bx_escopo(regra, alvo) VALUES('deny','alvo-proibido.com')")
    con.commit(); con.close()
    proxy = ProxyDeTrafego(db)
    porta = proxy.start()
    # um alvo local real
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Length", "2")
            self.end_headers(); self.wfile.write(b"ok")
        def log_message(self, *a): pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    porta2 = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    import urllib.request as UR
    # 1) alvo permitido: passa e grava
    r = UR.urlopen(f"http://localhost:{porta}/http://127.0.0.1:{porta2}/x") if False else None
    # usa o proxy de verdade via urllib com proxy handler
    opener = UR.build_opener(UR.ProxyHandler({"http": f"http://127.0.0.1:{porta}"}))
    r = opener.open(f"http://127.0.0.1:{porta2}/y", timeout=10)
    assert r.status == 200 and b"ok" in r.read()
    # 2) alvo deny: bloqueia e grava o 403
    try:
        opener.open("http://alvo-proibido.com/x", timeout=10)
        assert False, "deny nao bloqueou"
    except Exception as e:
        pass
    con = sqlite3.connect(db)
    import time as _t; _t.sleep(1)
    rows = con.execute("SELECT url, status FROM bx_trocas").fetchall()
    con.close()
    assert any(s == 200 for _, s in rows), rows
    assert any(s == 403 and "proibido" in u for u, s in rows), rows
    import time as _t; _t.sleep(1)
    proxy.parar(); srv.shutdown()


def test_ratelimit_teto_e_personalizavel():
    from blackex_artex.llmpool import RateLimiter, RateLimit, rate_limit_do_env
    # o teto: 2/s no teste (o padrao: 20/s)
    rl = RateLimiter()
    val = RateLimit(por_segundo=2, por_minuto=10)
    ok1, _ = rl.permitir(val)
    ok2, _ = rl.permitir(val)
    ok3, espera = rl.permitir(val)
    assert ok1 and ok2 and not ok3 and espera > 0, (ok1, ok2, ok3)
    # o personalizavel: o env por provedor
    os.environ["BLACKEX_RATELIMIT_NVIDIA"] = "50/100"
    v = rate_limit_do_env("nvidia")
    assert v.por_segundo == 50 and v.por_minuto == 100, v
    del os.environ["BLACKEX_RATELIMIT_NVIDIA"]
    v2 = rate_limit_do_env("nvidia")
    assert v2.por_segundo == 20 and v2.por_minuto == 40, v2  # o padrao do NIM


def test_pool_respeita_o_ratelimit():
    import time as _t
    p = Pool([Member(1, "nvidia", "nemotron", 10)])
    p._limiters[1] = (RateLimiter(), RateLimit(por_segundo=1, por_minuto=100))
    ok1, _ = p.pode_chamar(p.membros[0])
    ok2, espera = p.pode_chamar(p.membros[0])
    assert ok1 and not ok2, (ok1, ok2)  # o teto de 1/s bloqueia a segunda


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
