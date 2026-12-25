"""Testes da memoria preditiva: aprende sem tokens, consulta sub-ms."""
import sys, os, tempfile, time, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.memoria import (MemoriaPreditiva, contexto_do_alvo)
from blackex_artex.planner_worker import Planner, Worker


def _db():
    return os.path.join(tempfile.mkdtemp(), "m.db")


def test_registra_e_consulta():
    m = MemoriaPreditiva(_db())
    m.registrar("cms:wordpress", "verify_sqli", "confirmado", "union injection no /?p=1")
    m.registrar("cms:wordpress", "verify_sqli", "negativo", "bloqueado pelo WAF")
    m.registrar("cms:wordpress", "verify_sqli", "negativo", "tentativa 2")
    r = m.sugerir("cms:wordpress")
    assert r[0]["resultado"] == "confirmado", r  # o confirmado vem primeiro
    assert r[1]["resultado"] == "negativo" and r[1]["vezes"] == 2, r


def test_evitar_apos_3_negativos():
    m = MemoriaPreditiva(_db())
    for i in range(3):
        m.registrar("api:rest", "race_http", "negativo", f"tentativa {i}")
    ev = m.evitar("api:rest")
    assert ev and ev[0]["tecnica"] == "race_http" and ev[0]["vezes"] >= 3, ev
    # o outro contexto NAO herda
    assert m.evitar("web:site") == []


def test_formas_do_jepa():
    m = MemoriaPreditiva(_db())
    m.registrar_forma("/api/users", {"status": 0.4, "tamanho": 0.2}, 200)
    f = m.forma_similar("/api/users")
    assert f and f["sketch"]["status"] == 0.4, f
    assert m.forma_similar("/outra") is None


def test_contexto_do_alvo():
    assert contexto_do_alvo("https://x.com/wp-admin") == "cms:wordpress"
    assert contexto_do_alvo("https://x.com/api/v2") == "api:rest"
    assert contexto_do_alvo("https://qualquer.com") == "web:app"


def test_velocidade_sub_ms():
    m = MemoriaPreditiva(_db())
    for i in range(100):
        m.registrar(f"ctx{i%5}", f"tec{i%8}", ["confirmado","negativo"][i%2])
    t0 = time.perf_counter()
    for _ in range(100):
        m.sugerir("ctx1")
    dt = (time.perf_counter() - t0) / 100 * 1000
    assert dt < 5.0, f"consulta lenta: {dt:.2f}ms por chamada (o teto: 5ms)"


def test_integracao_worker_grava_sem_token():
    d = tempfile.mkdtemp()
    db = os.path.join(d, "g.db")
    from blackex_artex.grafo import GrafoBlackex
    g = GrafoBlackex(db)
    (gid,) = g.definir_goals(["testar"])
    w = Worker(g, alvo="https://x.com/wp-admin", tecnica="verify_sqli")
    w.executar(1, lambda: {"fatos": ["ok"], "achados": [{"titulo": "a", "severidade": "high", "classe": "sqli", "poc": "p"}]})
    m = MemoriaPreditiva(db)
    r = m.sugerir("cms:wordpress")
    assert r and r[0]["tecnica"] == "verify_sqli", r


def test_integracao_planner_consulta():
    d = tempfile.mkdtemp()
    db = os.path.join(d, "g.db")
    from blackex_artex.grafo import GrafoBlackex
    g = GrafoBlackex(db)
    (gid,) = g.definir_goals(["testar"])
    m = MemoriaPreditiva(db)
    m.registrar("cms:wordpress", "verify_sqli", "confirmado", "ja funcionou antes")
    p = Planner(g)
    d0 = p.rodada("https://x.com/wp-admin")
    assert d0.sugestoes and d0.sugestoes[0]["tecnica"] == "verify_sqli", d0.sugestoes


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
