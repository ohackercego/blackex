"""Testes das portas: evidencias + probes (TDD)."""
import sys, os, sqlite3, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.evidencias import LojaEvidencias
from blackex_artex import probes as P


# ---------------------------------------------------------------- evidencias
def _loja():
    d = tempfile.mkdtemp()
    return LojaEvidencias(os.path.join(d, "g.db"), d)


def test_troca_registra_com_hash_e_blob():
    l = _loja()
    tid = l.registrar_troca("GET", "https://exemplo.com/x", {"UA": "bx"},
                            "req-body", 200, {"CT": "text/html"},
                            "<html>ok</html>", 12.5)
    r = l.con.execute("SELECT * FROM bx_trocas WHERE id=?", (tid,)).fetchone()
    assert r["req_sha256"] and len(r["req_sha256"]) == 64
    assert r["host"] == "exemplo.com"
    blob = l.pasta / "blobs" / r["resp_sha256"][:2] / f"{r['resp_sha256']}.bin"
    assert blob.exists() and blob.read_bytes() == b"<html>ok</html>"


def test_achado_com_evidencia_e_exportavel():
    l = _loja()
    t1 = l.registrar_troca("GET", "https://exemplo.com/1", {}, "", 200, {}, "a")
    t2 = l.registrar_troca("GET", "https://exemplo.com/2", {}, "", 500, {}, "b")
    l.con.execute("INSERT INTO bx_achados(intent_id,titulo,criado_em) VALUES(1,'x',0)")
    l.con.commit()
    l.anexar(1, t1, "baseline"); l.anexar(1, t2, "com payload")
    ex = l.exportar_verificacao(1)
    assert ex["achado"]["titulo"] == "x"
    assert len(ex["trocas"]) == 2
    assert all(t["req_sha256_presente"] and t["resp_sha256_presente"] for t in ex["trocas"])


def test_retencao_preserva_as_atadas():
    l = _loja()
    t1 = l.registrar_troca("GET", "https://exemplo.com/1", {}, "", 200, {}, "a")
    l.con.execute("INSERT INTO bx_achados(intent_id,titulo,criado_em) VALUES(1,'x',0)")
    l.con.commit()
    l.anexar(1, t1)
    t2 = l.registrar_troca("GET", "https://exemplo.com/2", {}, "", 200, {}, "b")
    # marca t2 antiga artificialmente
    l.con.execute("UPDATE bx_trocas SET criado_em=? WHERE id=?",
                  (time.time() - 90 * 86400, t2))
    l.con.commit()
    removidas = l.limpar_antigas(30)
    assert removidas == 1
    assert l.con.execute("SELECT COUNT(*) FROM bx_trocas WHERE id=?", (t1,)).fetchone()[0] == 1


# ------------------------------------------------------------------- probes
def _sender_falso(mapa):
    """sender deterministico para testes (sem rede)."""
    calls = {"n": 0}
    def sender(valor, lugar):
        calls["n"] += 1
        return P.Resposta(status=mapa.get(valor, (200, "ok"))[0],
                          corpo=mapa.get(valor, (200, "ok"))[1])
    return sender, calls


def test_sqli_confirmado_com_erro_e_reproducao():
    v = "123"
    quebra = (500, "SQL syntax error near '''")
    mapa = {v: (200, "lista de itens"), v + "'": quebra, v + "||'": (200, "lista de itens")}
    sender, calls = _sender_falso(mapa)
    r = P.verify_sqli(sender, v, max_requests=8)
    assert r.verdicto == "confirmed", r
    assert r.requests_enviados >= 4  # baseline+quebra+reparo+quebra2


def test_sqli_preservante_restaura_original():
    v = "abc"
    mapa = {v: (200, "perfil do usuario"), v + "'": (500, "oops"),
            v + "'||'": (200, "perfil do usuario"), v + "''": (200, "perfil do usuario")}
    sender, _ = _sender_falso(mapa)
    r = P.verify_sqli(sender, v, max_requests=8)
    assert r.verdicto == "confirmed", r


def test_sqli_bloqueio_e_filtered():
    v = "x"
    mapa = {v: (403, "waf") , v + "'": (403, "waf")}
    sender, _ = _sender_falso(mapa)
    r = P.verify_sqli(sender, v, max_requests=8)
    assert r.verdicto == "filtered", r


def test_sqli_sem_diferenca_e_not_detected():
    v = "q"
    mapa = {}
    sender, _ = _sender_falso(mapa)
    r = P.verify_sqli(sender, v, max_requests=8)
    assert r.verdicto == "not_detected", r


def test_timing_confirmado_com_delay_real():
    v = "9"
    teimoso = {"n": 0}
    def sender(valor, lugar):
        teimoso["n"] += 1
        if "SLEEP" in valor:
            time.sleep(0.12)  # 120ms de "delay"
            return P.Resposta(200, "ok")
        return P.Resposta(200, "ok")
    r = P.verify_timing(sender, v, delay_s=0.1, max_requests=10)
    assert r.verdicto == "confirmed", r
    assert "mysql_sleep" in r.tecnica


def test_batch_probe_deteccao_de_diferencas():
    base = (200, "pagina fixa")
    mapa = {"a": base, "b": (200, "pagina fixa"), "c": (404, "nao achou"),
            "d": (200, "conteudo diferente!")}
    sender, _ = _sender_falso(mapa)
    r = P.batch_probe(sender, "a", ["b", "c", "d"], max_requests=6)
    assert r.verdicto == "confirmed", r
    assert r.requests_enviados == 5  # 2 baseline + 3 valores


def test_batch_probe_pagina_que_muda_sozinha():
    n = {"i": 0}
    def sender(valor, lugar):
        n["i"] += 1
        return P.Resposta(200, f"resposta {n['i']}")
    r = P.batch_probe(sender, "a", ["b"], max_requests=6)
    assert r.verdicto == "not_detected" and "sozinha" in r.motivo, r


def test_sem_eco_o_valor_que_veolta_nao_conta():
    assert P._sem_eco("busca por abc aqui", "abc") == "busca por  aqui"
    assert P._sem_eco("a&lt;b&gt;", "<b>") == "a"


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
