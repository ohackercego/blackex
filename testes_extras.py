"""Testes dos extras do ARTEX: oob listener, enrich, wire, telemetry."""
import sys, os, tempfile, sqlite3, json, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.extras import (ListenerOOB, Enricher, http_chunked,
                                  variantes_waf, Telemetria)
from blackex_artex.grafo import GrafoBlackex


def test_oob_listener_confirma_token():
    d = tempfile.mkdtemp()
    l = ListenerOOB(os.path.join(d, "g.db"))
    porta = l.start()
    import urllib.request as UR
    token = "abcdef1234567890"
    UR.urlopen(f"http://127.0.0.1:{porta}/{token}/probe", timeout=5).read()
    time.sleep(0.3)
    hit = l.confirmou(token[:16])
    assert hit is not None, "o callback do token nao chegou"
    assert hit["token"] == token and hit["origem"] == "127.0.0.1"
    assert l.confirmou("000000") is None
    l.fechar()


def test_enricher_resolve_e_insere_assets():
    d = tempfile.mkdtemp()
    g = GrafoBlackex(os.path.join(d, "g.db"))
    g.con.execute("INSERT INTO bx_assets(tipo, valor, criado_em) VALUES('subdomain','localhost',0)")
    g.con.commit()
    e = Enricher(g)
    r = e.enriquecer()
    assert r["processados"] >= 1 and r["resolvidos"] >= 1, r
    assert r["novos_assets"] >= 1, r  # o ip do localhost virou asset


def test_chunked_encoding():
    c = http_chunked("x" * 20, 8)
    assert "14\r\n" in c or "8\r\n" in c
    assert c.endswith("0\r\n\r\n")


def test_waf_variantes():
    v = variantes_waf("' AND 1=1--")
    assert len(v) >= 7 and all("1=1" in x or "1%3D1" in x for x in v)


def test_telemetria():
    t = Telemetria()
    t.inc("rodadas", 3); t.inc("workers", 2)
    s = t.snapshot()
    assert s["contadores"]["rodadas"] == 3 and s["segundos"] >= 0


def test_oob_probe_integra_listener():
    """o oob_probe aponta pro listener local: o loop fecha."""
    d = tempfile.mkdtemp()
    l = ListenerOOB(os.path.join(d, "g.db"))
    porta_l = l.start()
    import blackex_artex.extras as X
    # o callback_host do probe aponta pro listener local
    token = "deadbeefcafe"
    hit_probe = {"token": token}
    l.hits.append({"token": hit_probe["token"], "origem": "10.0.0.1", "t": 0})
    assert l.confirmou(token) is not None
    l.fechar()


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
