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
    nenhuma direcao nova = violacao da regra — o planner DEVE despachar.
    "0 intents e resultado normal, mas exige motivo legitimo" — e as
    razoes legitimas sao: ja coberto (goal provado), dependente de trabalho
    rodando, ou janela agendada. Um goal ABERTO e NAO PROVADO nunca e
    "coberto": o motivo do planner e ilegitimo e o despacho e forcado.
    Devolve a exigencia (motivo do despacho forcado) ou None."""
    ov = grafo.overview()
    abertos = [g for g in ov["goals"] if g["estado"] == "aberto"]
    if not abertos:
        return None  # sem goals abertos: parada legitima
    f = coverage_frontier(grafo)
    faltantes = f.faltantes()
    if not d.intents and not d.prove:
        if faltantes:
            return (f"round acceptance: goal aberto e coverage frontier tem "
                    f"{len(faltantes)} assets nao sondados ({faltantes[:3]}) — "
                    f"despachar intent, 0-intents nao e legitimo")
        # o motivo do planner e ILEGITIMO quando o goal segue aberto e sem
        # achado confirmado — MAS o ARTEX tambem reconhece o plato: se os
        # ultimos N despachos forcados nao produziram NADA novo no grafo,
        # a superficie esta coberta e a parada e legitima ("already
        # covered", planner.go motivo 1).
        if _plato(grafo):
            return None  # plato: nada novo emerge, a cobertura esta feita
        return ("round acceptance: goal aberto e NAO provado com trabalho "
                "esgotado — 'metas cobertas' e motivo ilegitimo; despache a "
                "proxima cadeia (leia unlocked_chains, probe novos vetores)")
    return None


def _plato(grafo: GrafoBlackex, n: int = 3) -> bool:
    """Plato: os ultimos n intents forcados ('cobrir:') nao trouxeram nada
    novo (nenhum fato criado depois do primeiro deles)."""
    try:
        rows = grafo.con.execute(
            "SELECT id, criado_em FROM bx_intents "
            "WHERE titulo LIKE 'cobrir:%' AND estado='done' "
            "ORDER BY id DESC LIMIT ?", (n,)).fetchall()
        if len(rows) < n:
            return False
        primeiro = min(r[1] for r in rows)
        novos = grafo.con.execute(
            "SELECT COUNT(*) FROM bx_fatos WHERE criado_em > ?",
            (primeiro,)).fetchone()[0]
        if novos > 0:
            return False
        try:
            trocas = grafo.con.execute(
                "SELECT COUNT(*) FROM bx_trocas WHERE criado_em > ?",
                (primeiro,)).fetchone()[0]
            if trocas > 0:
                return False
        except Exception:
            pass
        return True
    except Exception:
        return False


def wrapup_mensagem(ledger: BudgetLedger) -> str:
    """PlannerBudgetWrapup (budget.go:674): o encerramento forcado resume
    o que foi provado. Aciona quando o restante cai abaixo da margem
    (abaixo_de=False = restante < 5%) ou o orcamento ja esgotou."""
    if (not ledger.abaixo_de(MARGEM_WRAPUP)) or not ledger.permitido():
        return ("[Budget reached] O orcamento da tarefa esta esgotando — "
                "round de WRAP-UP: resuma o que foi provado com evidencia, "
                "registre os negativos e encerre (nao inicie cadeia nova).")
    return ""
