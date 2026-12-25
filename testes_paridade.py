"""Testes da paridade do ARTEX (COMPARACAO-ARTEX.md): round acceptance,
coverage frontier, wrap-up, budgets from env, not_before."""
import sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blackex_artex.grafo import GrafoBlackex
from blackex_artex.paridade import (budgets_from_env, coverage_frontier,
                                    round_acceptance, wrapup_mensagem,
                                    Frontier, MARGEM_WRAPUP)
from blackex_artex.orcamento import BudgetLedger


def _grafo(tmp):
    return GrafoBlackex(os.path.join(tmp, "g.db"))


def test_budgets_from_env_default_unlimited():
    ledger = budgets_from_env()
    # default praticamente ilimitado (UNLIMITED do ARTEX)
    assert ledger.tokens_max >= 5_000_000 and ledger.steps_max >= 100_000


def test_budgets_from_env_respeita_env():
    os.environ["BLACKEX_TASK_BUDGET_TOKENS"] = "1000"
    os.environ["BLACKEX_TASK_BUDGET_TURNS"] = "10"
    l = budgets_from_env()
    assert l.tokens_max == 1000 and l.steps_max == 10
    del os.environ["BLACKEX_TASK_BUDGET_TOKENS"], os.environ["BLACKEX_TASK_BUDGET_TURNS"]


def test_coverage_frontier_deriva_do_grafo():
    d = tempfile.mkdtemp()
    g = _grafo(d)
    g.con.execute("INSERT INTO bx_assets(tipo, valor, criado_em) VALUES('subdomain','alvo.com',0)")
    g.con.execute("INSERT INTO bx_assets(tipo, valor, criado_em) VALUES('subdomain','outro.com',0)")
    g.con.commit()
    # trocas: a tabela fica no db de evidencias — aponto o frontier para o mesmo arquivo
    import blackex_artex.evidencias as E
    import inspect
    cls = next(getattr(E, n) for n in dir(E) if inspect.isclass(getattr(E, n)) and hasattr(getattr(E, n), "registrar_troca"))
    ev = cls(os.path.join(d, "g.db"), os.path.join(d, "trocas"))
    ev.registrar_troca("GET", "https://alvo.com/", {}, b"", 200, {}, b"ok", 1.0)
    f = coverage_frontier(g)
    assert "alvo.com" in f.sondados, f
    assert "outro.com" in f.faltantes(), f


def test_round_acceptance_forca_despacho_com_frontier():
    d = tempfile.mkdtemp()
    g = _grafo(d)
    (gid,) = g.definir_goals(["acesso total"])
    g.con.execute("INSERT INTO bx_assets(tipo, valor, criado_em) VALUES('subdomain','alvo.com',0)")
    g.con.commit()
    from blackex_artex.planner_worker import Decisao
    d0 = Decisao()  # planner parou sem despachar (o cenario de violacao)
    r = round_acceptance(g, d0)
    assert r and "round acceptance" in r, r


def test_round_acceptance_nao_bloqueia_sem_goals():
    d = tempfile.mkdtemp()
    g = _grafo(d)
    from blackex_artex.planner_worker import Planner
    d0 = Planner(g).rodada()
    assert round_acceptance(g, d0) is None


def test_wrapup_mensagem_no_fim_do_budget():
    d = tempfile.mkdtemp()
    L = BudgetLedger(tokens_max=1000, steps_max=100)
    assert wrapup_mensagem(L) == "", "budget cheio: sem wrapup"
    L.registrar_worker(tokens=980, steps=1)
    m = wrapup_mensagem(L)
    assert "WRAP-UP" in m, m


def test_margem_wrapup_e_a_do_artex():
    assert abs(MARGEM_WRAPUP - 0.05) < 1e-9  # BudgetMarginPercent=5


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
