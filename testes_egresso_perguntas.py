"""Testes de egress, side question e report (TDD)."""
import sys, os, sqlite3, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.egresso import Governador, Perfil
from blackex_artex.side_question import SideQuestion, Report


# ----------------------------------------------------------------- egress
def test_token_bucket_limita_rajada():
    g = Governador(Perfil(req_por_seg=10.0, burst=2, concorrencia=100))
    host = "exemplo.com"
    assert g.permitir(host) is True   # token 1
    assert g.permitir(host) is True   # token 2 (burst)
    assert g.permitir(host) is False  # esgotado


def test_backoff_429_abre_janela():
    g = Governador(Perfil(backoff_base_s=1.0, backoff_max_s=60.0))
    host = "exemplo.com"
    espera = g.falhou(host, 429)
    assert espera > 0
    assert g.permitir(host) is False, "janela aberta apos 429"


def test_concorrencia_por_host():
    g = Governador(Perfil(concorrencia=1, burst=100))
    host = "a.com"
    assert g.permitir(host) is True
    assert g.permitir(host) is False, "1 ativo ja esgota a concorrencia"
    g.liberar(host)
    assert g.permitir(host) is True


def test_chamar_mediado_com_retencao_na_falha():
    class R:
        def __init__(self, s): self.status = s
    g = Governador(Perfil(backoff_base_s=0.1))
    host = "b.com"
    # 2 x 429 abre janela
    g.chamar(f"https://{host}/", lambda u: R(429))
    g.chamar(f"https://{host}/", lambda u: R(429))
    assert g.permitir(host) is False
    # apos o backoff curto, volta
    time.sleep(0.35)
    assert g.permitir(host) is True


# --------------------------------------------------------- side question
def test_pergunta_e_resposta():
    d = tempfile.mkdtemp()
    sq = SideQuestion(os.path.join(d, "g.db"))
    import threading
    def responder():
        time.sleep(0.3)
        sq.responder(1, "prossiga com credenciais teste")
    threading.Thread(target=responder, daemon=True).start()
    r = sq.perguntar("posso usar o usuario de teste?", timeout_s=5)
    assert r == "prossiga com credenciais teste", r
    assert sq.pendentes() == []


def test_timeout_devolve_none():
    d = tempfile.mkdtemp()
    sq = SideQuestion(os.path.join(d, "g.db"))
    r = sq.perguntar("pergunta sem ninguem para responder", timeout_s=0.6)
    assert r is None
    assert len(sq.pendentes()) == 1


# ---------------------------------------------------------------- report
def test_report_markdown_csv_json():
    d = tempfile.mkdtemp()
    con = sqlite3.connect(os.path.join(d, "g.db"))
    con.row_factory = sqlite3.Row
    con.executescript("""
CREATE TABLE bx_achados (id INTEGER PRIMARY KEY AUTOINCREMENT,
 intent_id INTEGER NOT NULL, titulo TEXT NOT NULL,
 severidade TEXT NOT NULL DEFAULT 'info', classe TEXT NOT NULL DEFAULT '',
 confianca TEXT NOT NULL DEFAULT 'hipotese', poc TEXT NOT NULL DEFAULT '',
 evidencia_json TEXT NOT NULL DEFAULT '{}', criado_em REAL NOT NULL);""")
    con.execute("INSERT INTO bx_achados(intent_id,titulo,severidade,classe,confianca,poc,criado_em)"
                " VALUES(1,'SQLi no login','critical','sqli','confirmado','?id=1 OR 1=1',0)")
    con.commit()
    rep = Report(con)
    md = rep.markdown()
    assert "[CRITICAL] SQLi no login" in md and "?id=1 OR 1=1" in md
    js = rep.json_report()
    assert "achados" in js and "SQLi" in js
    csv = rep.csv_report()
    assert "SQLi no login" in csv and "critical" in csv


def test_report_vazio_eh_valido():
    d = tempfile.mkdtemp()
    con = sqlite3.connect(os.path.join(d, "g.db"))
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE bx_achados (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " intent_id INTEGER, titulo TEXT, severidade TEXT, classe TEXT,"
                " confianca TEXT, poc TEXT, evidencia_json TEXT, criado_em REAL)")
    con.commit()
    rep = Report(con)
    md = rep.markdown()
    assert ("Nenhum achado registrado" in md
            or "Nenhum achado confirmado" in md), md[:200]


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
