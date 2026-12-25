"""Testes dos pacotes finais: knowledge, jepa, sourceintel, landlock, mcp/ponte."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.finais import consultar, classificar, _forma, Mundo, extrair_fonte
from blackex_artex.ponte import mcp_listar, atribuir_url
from blackex_artex.terra import Politica, disponivel


def test_knowledge_pack_carregado():
    from blackex_artex.finais import pack_carregado
    assert pack_carregado(), "o pack (ATT&CK/WSTG/CWE) nao esta no lugar"


def test_knowledge_consulta():
    r = consultar("cwe", "injection")
    assert len(r) > 0, "cwe injection nao achou nada"
    assert any("CWE" in json.dumps(x)[:200] for x in r), r[:1]


def test_knowledge_classifica():
    c = classificar("SQL injection no /login", "injection via POST")
    assert c["pack"] and (c["cwe"] or c["attack"]), c


def test_jepa_forma_e_prevision():
    m = Mundo()
    r1 = m.observar("/api/users", '{"users": [1,2,3]}', 200)
    assert r1["previsao"] is False and r1["desvio"] == 0
    r2 = m.observar("/api/users", '{"users": [4,5]}', 200)
    assert r2["previsao"] is True and r2["desvio"] < 0.25, r2
    # mudanca de comportamento: o mesmo GET agora devolve HTML de login
    r3 = m.observar("/api/users", "<html>Log In</html>" * 40, 200)
    assert r3["sinal"] is True, f"desvio {r3['desvio']} deveria sinalizar"


def test_sourceintel_extrai():
    codigo = """
    const api = fetch("/api/v2/users");
    fetch("/admin/panel");
    const cfg = { apiKey: "sk_live_abcdef1234567890abcdef", secret: "shhh_1234567890abcdefgh" };
    """
    r = extrair_fonte(codigo)
    assert "/api/v2/users" in r["rotas"] and "/admin/panel" in r["rotas"], r
    assert len(r["segredos"]) == 2, r["segredos"]


def test_landlock_disponivel_ou_nao():
    # o teste so prova a deteccao (o aplicar e irreversivel: nao roda no teste)
    r = disponivel()
    assert isinstance(r, bool)
    p = Politica().permitir("/tmp", ler=True, escrever=True)
    assert len(p.regras) == 1


def test_ponte_mcp_e_attribution():
    r = atribuir_url("https://api.alvo.com/x?token=abcd1234567890efgh&x=1")
    assert len(r["achados"]) == 1 and "segredo na query: token=abcd" in r["achados"][0]
    tools = mcp_listar("http://127.0.0.1:1/mcp")  # porta fechada: lista vazia
    assert tools == []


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
