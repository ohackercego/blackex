"""Paridade do ARTEX (plano COMPARACAO-ARTEX.md): os gaps 2, 3, 5, 6, 7.

- round acceptance obrigatoria (gap 3): goal aberto + sem cobertura = o
  planner e OBRIGADO a despachar trabalho util; "fewer is safer" nao e
  motivo. O coverage frontier (gap 4) alimenta a decisao.
- coverage ledger (gap 4): o denominador da cobertura — assets descobertos
  x sondados, derivado do grafo + trocas.
- wrap-up protocol (gap 5): quando o budget esgota, um round de encerramento
  resume o que foi provado (PlannerBudgetWrapup do ARTEX).
- not_before (gap 6): intents agendados — espera de janela = agendamento,
  nunca sleep.
- budget por tokens/custo (gap 2): BudgetsFromEnv do ARTEX —
  BLACKEX_TASK_BUDGET_{TOKENS,TURNS,COST}, default UNLIMITED.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from .grafo import GrafoBlackex
from .orcamento import BudgetLedger

MARGEM_WRAPUP = 0.05  # BudgetMarginPercent=5 do ARTEX
WRAPUP_TURNS_MAX = 4


def budgets_from_env() -> BudgetLedger:
    """BudgetsFromEnv (agent/budget.go:236) no Blackex. Default UNLIMITED."""
    env = lambda k: int(os.getenv(k, "0") or 0)
    seg = float(os.getenv("BLACKEX_TASK_BUDGET_SEGUNDOS", "0") or 0)
    tokens = env("BLACKEX_TASK_BUDGET_TOKENS")
    steps = env("BLACKEX_TASK_BUDGET_TURNS")
    ledger = BudgetLedger(
        tokens_max=tokens if tokens > 0 else 5_000_000,  # UNLIMITED pratico
        steps_max=steps if steps > 0 else 100_000,
        segundos_max=seg if seg > 0 else None,
    )
    return ledger


@dataclass
class Frontier:
    """Coverage ledger: o denominador do que a tarefa cobre (ARTEX
    coverage_frontier). Assets descobertos x sondados; o que falta e a
    fronteira que o planner DEBE atacar."""
    descobertos: list[str] = field(default_factory=list)
    sondados: list[str] = field(default_factory=list)
    testados: list[str] = field(default_factory=list)

    def faltantes(self) -> list[str]:
        return [a for a in self.descobertos
                if a not in self.sondados and a not in self.testados]


def coverage_frontier(grafo: GrafoBlackex, db_trocas: str | None = None) -> Frontier:
    """Deriva o frontier do grafo + trocas: cada asset sem troca registrada
    e superficie NAO sondada. Assets sao (tipo, valor) no grafo; trocas ficam
    no db de evidencias (o mesmo arquivo por padrao)."""
    import sqlite3
    f = Frontier()
    try:
        con = grafo.con
        rows = con.execute(
            "SELECT valor FROM bx_assets WHERE tipo IN ('subdomain','service','endpoint')"
        ).fetchall()
        f.descobertos = [r[0] for r in rows if r[0]]
    except Exception:
        pass
    try:
        path = db_trocas or (grafo.con.execute("PRAGMA database_list").fetchall())
        caminho = None
        for _i, _nome, arq in path:
            if arq:
                caminho = arq
                break
        if caminho:
            con2 = sqlite3.connect(caminho)
            sond = con2.execute(
                "SELECT DISTINCT host FROM bx_trocas").fetchall()
            f.sondados = [r[0] for r in sond if r[0]]
            con2.close()
    except Exception:
        pass
    return f


def round_acceptance(grafo: GrafoBlackex, d) -> str | None:
    """Round acceptance (planner ARTEX, item 1 do bloco): goal aberto +
    nenhuma direcao nova + fronteira nao vazia = violacao da regra — o
    planner DEVE despachar. Devolve a exigencia (motivo do despacho
    forcado) ou None quando o 0-intent e legitimo."""
    ov = grafo.overview()
    if not ov["goals"] or not any(g["estado"] == "aberto" for g in ov["goals"]):
        return None  # sem goals abertos: parada legitima
    f = coverage_frontier(grafo)
    faltantes = f.faltantes()
    if not d.intents and not d.prove:
        if faltantes:
            return (f"round acceptance: goal aberto e coverage frontier tem "
                    f"{len(faltantes)} assets nao sondados ({faltantes[:3]}) — "
                    f"despachar intent, 0-intents nao e legitimo")
        if not d.espera:
            return ("round acceptance: goal aberto sem trabalho pronto e sem "
                    "motivo legitimo registrado — despachar")
    return None


def wrapup_mensagem(ledger: BudgetLedger) -> str:
    """PlannerBudgetWrapup (budget.go:674): o encerramento forcado resume
    o que foi provado. Aciona quando o restante cai abaixo da margem
    (abaixo_de=False = restante < 5%) ou o orcamento ja esgotou."""
    if (not ledger.abaixo_de(MARGEM_WRAPUP)) or not ledger.permitido():
        return ("[Budget reached] O orcamento da tarefa esta esgotando — "
                "round de WRAP-UP: resuma o que foi provado com evidencia, "
                "registre os negativos e encerre (nao inicie cadeia nova).")
    return ""
