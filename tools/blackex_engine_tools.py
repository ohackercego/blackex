"""Controles do engine (loop fechado) como ferramentas."""
from __future__ import annotations

import json
from pathlib import Path

from tools.registry import registry


def _db() -> str:
    try:
        from blackex_constants import get_blackex_home
        base = Path(get_blackex_home())
    except Exception:
        base = Path.home() / ".blackex"
    base.mkdir(parents=True, exist_ok=True)
    return str(base / "blackex_grafos.db")


_ENG = None  # um engine por processo


def _ok(**kw) -> str:
    return json.dumps({"success": True, **kw}, ensure_ascii=False)


def _err(msg: str) -> str:
    return json.dumps({"success": False, "error": msg}, ensure_ascii=False)


def blackex_engine_start(args: dict) -> str:
    global _ENG
    if _ENG is not None:
        return _ok(nota="engine ja rodando", estado=blackex_engine_status({}))
    from blackex_artex.grafo import GrafoBlackex
    from blackex_artex.engine import Engine, EngineConfig
    from blackex_artex.orcamento import BudgetLedger
    goal_id = int(args.get("goal_id", 0))
    if goal_id <= 0:
        return _err("goal_id obrigatorio (crie com blackex_add_intent pai ou goals no grafo)")
    ledger = BudgetLedger(tokens_max=int(args.get("tokens_max", 500_000)),
                          steps_max=int(args.get("steps_max", 300)),
                          segundos_max=args.get("segundos_max"))
    _ENG = Engine(GrafoBlackex(_db()), EngineConfig(workers=int(args.get("workers", 2))),
                  ledger=ledger)
    # worker REAL (padrao Worker.execute do ARTEX): o intent e um subagente
    # com o prompt de papel e as ferramentas blackex — nao stub
    from blackex_artex.especialistas import construir_despachante
    _ENG.acoes = {"recon": construir_despachante(None),
                  "exploit": construir_despachante(None),
                  "verificar": construir_despachante(None),
                  "provar": construir_despachante(None)}
    est = _ENG.rodar(goal_id)
    return _ok(estado={"pausada": est.pausada, "motivo": est.motivo_pausa},
               orcamento=ledger.resumo())


def blackex_engine_status(args: dict) -> str:
    if _ENG is None:
        return _ok(rodando=False)
    est = _ENG._estado
    return _ok(rodando=True, estado={"pausada": est.pausada if est else None,
                                     "rodadas": est.rodadas if est else 0},
               orcamento=_ENG.ledger.resumo())


def blackex_engine_stop(args: dict) -> str:
    global _ENG
    if _ENG is None:
        return _ok(nota="engine nao estava rodando")
    _ENG.parar()
    _ENG = None
    return _ok(parado=True)


registry.register(name="blackex_engine_start", toolset="blackex",
                  schema={"name": "blackex_engine_start",
                          "description": "Liga o loop fechado (planner acorda em mudanca do grafo; workers executam intents) para um goal. Orcamento da tarefa governa.",
                          "parameters": {"type": "object", "properties": {
                              "goal_id": {"type": "integer"},
                              "workers": {"type": "integer"},
                              "tokens_max": {"type": "integer"},
                              "steps_max": {"type": "integer"},
                              "segundos_max": {"type": "number"}},
                              "required": ["goal_id"]}},
                  handler=blackex_engine_start)
registry.register(name="blackex_engine_status", toolset="blackex",
                  schema={"name": "blackex_engine_status",
                          "description": "Estado do engine (rodadas, orcamento).",
                          "parameters": {"type": "object", "properties": {}, "required": []}},
                  handler=blackex_engine_status)
registry.register(name="blackex_engine_stop", toolset="blackex",
                  schema={"name": "blackex_engine_stop",
                          "description": "Para o loop fechado.",
                          "parameters": {"type": "object", "properties": {}, "required": []}},
                  handler=blackex_engine_stop)
