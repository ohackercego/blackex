"""Testes do arsenal profundo: 114 classes, o registry, a execução."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.ataques import CLASSES, classes_disponiveis, executar_classe


def test_100_mais_classes():
    total = sum(len(v) for v in classes_disponiveis().values())
    assert total >= 100, f"so {total} classes (o teto: 100)"


def test_18_categorias():
    cats = classes_disponiveis()
    assert len(cats) >= 15, f"so {len(cats)} categorias"
    for c in ("sqli", "rce", "xss", "ssrf", "auth", "cloud", "logic", "cms"):
        assert c in cats, f"categoria {c} faltando"


def test_cadeias_registradas():
    """As cadeias (o que umach primitive desbloqueia) estão no registry."""
    cadeias = [k for k in CLASSES if k.startswith("chain_")]
    assert len(cadeias) >= 5, f"so {len(cadeias)} cadeias"
    assert "chain_smuggling_desync" in cadeias
    assert "chain_ssrf_redis" in cadeias


def test_executa_classe_local():
    """A classe roda contra um servidor local (sem rede externa)."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            corpo = b"ok"
            if "OR" in self.path or "or 1=1" in self.path.lower():
                corpo = b"mysql error: SELECT * FROM users WHERE id=1 OR 1=1"
            self.send_response(200)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
        def log_message(self, *a): pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    porta = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r = executar_classe(f"http://127.0.0.1:{porta}", "boolean_sql", timeout=5)
    assert r["classe"] == "boolean_sql" and r["achados"], r  # o OR 1=1 reflejiu
    srv.shutdown()


def test_classe_desconhecida():
    r = executar_classe("http://127.0.0.1:1", "nao_existe", timeout=2)
    assert r.get("erro") == "classe desconhecida"


def test_200_mais_classes():
    total = sum(len(v) for v in classes_disponiveis().values())
    assert total >= 200, f"so {total} classes (o teto: 200)"
    cats = classes_disponiveis()
    assert len(cats) >= 19, f"so {len(cats)} categorias"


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


def test_200_mais_classes():
    total = sum(len(v) for v in classes_disponiveis().values())
    assert total >= 200, f"so {total} classes (o teto: 200)"
    cats = classes_disponiveis()
    assert len(cats) >= 19, f"so {len(cats)} categorias"
