"""Testes da camada Decepticon: roe, autorizacao, passiva (TDD)."""
import sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_decepticon import governanca as G


def test_roe_exige_reference_e_in_scope():
    d = tempfile.mkdtemp()
    try:
        G.materializar_roe("t1", ["exemplo.com"], pasta=__import__("pathlib").Path(d))
        raise AssertionError("deveria exigir authorization_reference")
    except G.ErroRoe as e:
        assert "authorization_reference" in str(e)
    f = G.materializar_roe("t1", ["exemplo.com"], pasta=__import__("pathlib").Path(d),
                           authorization_reference="contrato #123")
    roe = G.ler_roe(f.parent.parent)
    assert roe["authorization_reference"] == "contrato #123"
    assert roe["in_scope"][0]["target"] == "exemplo.com"


def test_roe_rejeita_alvo_invalido():
    d = tempfile.mkdtemp()
    try:
        G.materializar_roe("t", ["nao e um host!"], pasta=__import__("pathlib").Path(d),
                           authorization_reference="x")
        raise AssertionError("deveria rejeitar")
    except G.ErroRoe:
        pass


def test_matriz_de_autorizacao():
    assert G.autorizado("recon", "ct") is True
    assert G.autorizado("recon", "exploit") is False
    assert G.autorizado("exploit", "exploit") is True
    assert G.autorizado("reporter", "exploit") is False
    try:
        G.exigir("reporter", "exploit")
        raise AssertionError("deveria negar")
    except PermissionError:
        pass


def test_ct_filtra_ruido_e_best_effort():
    def fetch_fake(url):
        dados = [
            {"name_value": "a.exemplo.com\n*.exemplo.com"},
            {"name_value": "mal.com"},           # fora do raiz: ruido de cert compartilhado
            {"name_value": "exemplo.com"},
            {"name_value": "b.exemplo.com"},
            {"name_value": "sub.maluca.com"},     # nao termina em .exemplo.com
        ]
        class R:
            def __init__(self, v): self._v = v
        return [json.dumps(dados)]
    r = G.expandir_ct(["exemplo.com"], fetch=lambda u: json.dumps([
        {"name_value": "a.exemplo.com\n*.exemplo.com\nmal.com\nexemplo.com\nb.exemplo.com\nsub.maluca.com"}
    ]).encode())
    assert set(r["exemplo.com"]) == {"a.exemplo.com", "b.exemplo.com", "exemplo.com"}, r
    # wildcard nao entra como host
    assert "*.exemplo.com" not in r["exemplo.com"]


def test_ct_erro_degrada_para_vazio():
    r = G.expandir_ct(["exemplo.com"], fetch=lambda u: (_ for _ in ()).throw(OSError("sem rede")))
    assert r["exemplo.com"] == []


if __name__ == "__main__":
    import json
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
