"""Testes do Hackbot: a memória que melhora com o uso e nunca piora."""
import sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.hackbot import Hackbot
from blackex_artex.memoria import MemoriaPreditiva


def _par():
    """(hackbot, memoria) no MESMO arquivo db — o compartilhamento real."""
    db = os.path.join(tempfile.mkdtemp(), "h.db")
    return Hackbot(db), MemoriaPreditiva(db)


def test_eficacia_acumula():
    hb, m = _par()
    m.registrar("cms:wordpress", "verify_sqli", "confirmado")
    m.registrar("cms:wordpress", "verify_sqli", "negativo")
    e = hb.eficacia("verify_sqli", "cms:wordpress")
    assert 0.49 <= e <= 0.51, e


def test_relatorio_licoes_detalhado():
    hb, m = _par()
    m.registrar("cms:wordpress", "verify_sqli", "confirmado", "union no ?p=1")
    m.registrar("cms:wordpress", "verify_sqli", "confirmado", "2a prova")
    m.registrar("cms:wordpress", "race_http", "negativo", "sem espalhamento")
    m.registrar("cms:wordpress", "oob_probe", "bloqueado", "firewall")
    r = hb.relatorio_licoes("cms:wordpress")
    assert r["funcionou"] and r["funcionou"][0]["tecnica"] == "verify_sqli", r
    assert r["falhou"] and r["falhou"][0]["tecnica"] == "race_http", r
    assert r["bloqueado"] and r["bloqueado"][0]["tecnica"] == "oob_probe", r
    assert r["total_tecnicas"] == 3


def test_ensinar_promove_se_melhorar():
    hb, m = _par()
    m.registrar("cms:wordpress", "verify_sqli", "confirmado")
    m.registrar("cms:wordpress", "verify_sqli", "confirmado")
    r = hb.ensinar("verify_sqli", "cms:wordpress", "usar union no ?p=1", 1.0)
    assert r["promovida"] is True and r["versao"] == 1, r
    r2 = hb.ensinar("verify_sqli", "cms:wordpress", "agora com os headers do WP", 0.9)
    assert r2["promovida"] is True and r2["versao"] == 2, r2


def test_ensinar_nunca_piora():
    hb, m = _par()
    for _ in range(8):
        m.registrar("cms:wordpress", "verify_sqli", "confirmado")
    for _ in range(2):
        m.registrar("cms:wordpress", "verify_sqli", "negativo")
    hb.ensinar("verify_sqli", "cms:wordpress", "a lição boa", 0.8)
    r = hb.ensinar("verify_sqli", "cms:wordpress", "a lição que piorou", 0.3)
    assert r["promovida"] is False and "piorou" in r["motivo"], r
    ativa = hb.con.execute(
        "SELECT licao FROM bx_hackbot_licoes WHERE tecnica='verify_sqli' "
        "AND contexto='cms:wordpress'").fetchone()[0]
    assert ativa == "a lição boa", ativa
    hist = hb.con.execute("SELECT COUNT(*) FROM bx_hackbot_licoes_hist").fetchone()[0]
    assert hist >= 1, "a versao antiga nao foi arquivada"


def test_auto_melhora_fim_de_engajamento():
    hb, m = _par()
    m.registrar("cms:wordpress", "verify_sqli", "confirmado", "union")
    m.registrar("cms:wordpress", "race_http", "negativo", "1")
    m.registrar("cms:wordpress", "race_http", "negativo", "2")
    m.registrar("cms:wordpress", "race_http", "negativo", "3")
    r = hb.auto_melhora("cms:wordpress")
    assert r["total"] >= 1, r
    prom = [l for l in r["licoes"] if l.get("promovida")]
    assert any(l["tecnica"] == "verify_sqli" for l in prom), r
    dem = [l for l in r["licoes"] if l.get("demoted")]
    assert dem, r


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
