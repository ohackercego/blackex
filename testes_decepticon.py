import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_decepticon.orquestrador import Orquestrador, OPPLAN, ESPECIALISTAS


def test_orquestrador_sem_roe_bloca_tudo():
    o = Orquestrador(roe=set())
    r = o.task("recon", "alvo.com", "mapear", lambda a, o_: {"estado": "OBSERVATIONS"})
    assert r["estado"] == "BLOCKED" and "RoE" in r["motivo"]


def test_orquestrador_fora_do_escopo_bloca():
    o = Orquestrador(roe={"exemplo.com"})
    r = o.task("recon", "evil.com", "mapear", lambda a, o_: {"estado": "OBSERVATIONS"})
    assert r["estado"] == "BLOCKED"
    # subdominio do RoE passa
    r2 = o.task("recon", "api.exemplo.com", "mapear", lambda a, o_: {"estado": "OBSERVATIONS"})
    assert r2["estado"] == "OBSERVATIONS"


def test_especialista_desconhecido_bloca():
    o = Orquestrador(roe={"exemplo.com"})
    r = o.task("hacker_maluco", "exemplo.com", "x", lambda a, o_: {})
    assert r["estado"] == "BLOCKED" and "desconhecido" in r["motivo"]


def test_excecao_do_especialista_vira_blocked():
    o = Orquestrador(roe={"exemplo.com"})
    def explodir(a, o_): raise RuntimeError("boom")
    r = o.task("exploit", "exemplo.com", "explorar", explodir)
    assert r["estado"] == "BLOCKED" and "RuntimeError" in r["motivo"]


def test_registro_audita_despachos():
    trilha = []
    o = Orquestrador(roe={"exemplo.com"}, registro=lambda a, ac: trilha.append((a, ac)))
    o.task("recon", "exemplo.com", "mapear", lambda a, o_: {"estado": "OBSERVATIONS"})
    assert trilha and trilha[0][0] == "exemplo.com"


def test_opplan_dependencias():
    p = OPPLAN()
    a = p.add("recon externo")
    b = p.add("exploit apos recon", depende_de=[a])
    assert [o.id for o in p.prontos()] == [a]
    p.completar(a, "ok")
    assert [o.id for o in p.prontos()] == [b]
    assert p.versao >= 3, "cada mudanca versiona o plano"


def test_catalogo_tem_especialistas_padrao():
    assert "recon" in ESPECIALISTAS and "exploit" in ESPECIALISTAS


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
