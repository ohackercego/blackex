"""Engajamento (ARTEX createTask + Engine.Run) no Blackex.

Toda ordem ofensiva do operador cria a ESTRUTURA COMPLETA:
- cobertura automatica do alvo (gate coverage),
- GOAL no grafo de exploracao (com o fato de origem = o pedido do operador),
- seed intent de recon na superfice,
- engine ligado: o loop fechado roda ate o goal ser PROVADO (nao para
  no recon; workers progridem recon -> analise -> exploracao -> prova),
- orcamento da tarefa (tokens/steps/tempo).

O goal so fecha com achado CONFIRMADO reproduzido nesta execucao —
o mesmo criterio de parada do ARTEX ("judge all goals met").
"""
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


def _ok(**kw) -> str:
    return json.dumps({"success": True, **kw}, ensure_ascii=False)


def _err(msg: str) -> str:
    return json.dumps({"success": False, "error": msg}, ensure_ascii=False)


def blackex_start_engagement(args: dict) -> str:
    """Cria a estrutura meta COMPLETA e liga o engine (loop fechado)."""
    alvo = (args.get("alvo") or "").strip()
    objetivo = (args.get("objetivo") or "").strip()
    if not alvo:
        return _err("alvo obrigatorio (host ou URL)")
    if not objetivo:
        return _err("objetivo obrigatorio (o que o operador quer alcançar)")
    from blackex_artex.gate import auto_registrar_cobertura
    from blackex_artex.grafo import GrafoBlackex
    auto_registrar_cobertura(alvo)
    grafo = GrafoBlackex(_db())
    (gid,) = grafo.definir_goals([objetivo])
    # fact de origem: o pedido do operador (padrao createTaskWithContext)
    iid = grafo.add_intent(gid, f"explorar: {alvo} — {objetivo}")
    grafo.record_fact(iid, f"pedido do operador: {objetivo} @ {alvo}",
                      source="worker")
    # liga o engine (loop fechado; o goal so fecha com prova)
    from blackex_artex.engine import Engine, EngineConfig
    from blackex_artex.orcamento import BudgetLedger
    global _ENG
    # budget pelo env (padrao ARTEX, UNLIMITED) quando o chamador nao impoe
    if "tokens_max" not in args and "steps_max" not in args:
        from blackex_artex.paridade import budgets_from_env
        ledger = budgets_from_env()
    else:
        ledger = BudgetLedger(
            tokens_max=int(args.get("tokens_max", 2_000_000)),
            steps_max=int(args.get("steps_max", 800)),
            segundos_max=args.get("segundos_max", 3600.0))
    # MODO FUNDO (padrao ARTEX): os workers sao SUBAGENTES reais — o
    # engajamento vive fora dos turnos do chat; o chat acompanha por
    # blackex_engagement_status / blackex_report.
    from blackex_artex.especialistas import construir_despachante
    _ENG = Engine(grafo, EngineConfig(intervalo_s=float(args.get("intervalo_s", 2.0))),
                  ledger=ledger, modo_worker="fundo",
                  despachante=construir_despachante(None))
    est = _ENG.rodar(gid)
    return _ok(goal_id=gid, intent_id=iid,
               estado={"pausada": est.pausada, "motivo": est.motivo_pausa},
               orcamento=ledger.resumo(),
               nota=("estrutura criada: goal -> intents -> workers -> evidencia. "
                     "O engine roda ATE o goal ser provado; trabalhe os intents "
                     "em sequencia (recon -> analise -> exploracao -> prova) e "
                     "so pare quando provado ou o operador mandar."))


def blackex_engagement_status(args: dict) -> str:
    from blackex_artex.grafo import GrafoBlackex
    grafo = GrafoBlackex(_db())
    ov = grafo.overview()
    goals = ov["goals"]
    abertos = [g for g in goals if g["estado"] == "aberto"]
    provados = [g for g in goals if g["estado"] == "provado"]
    orcamento = _ENG.ledger.resumo() if _ENG is not None else {}
    return _ok(goals_total=len(goals), abertos=len(abertos),
               provados=len(provados), orcamento=orcamento,
               proximos_intents=[{"id": i["id"], "titulo": i["titulo"][:80],
                                  "estado": i["estado"]}
                                 for i in ov["intents"][:5]])


def blackex_engagement_stop(args: dict) -> str:
    global _ENG
    if _ENG is not None:
        _ENG.parar()
        _ENG = None
    return _ok(parado=True)


_ENG = None

SCHEMA = {
    "blackex_start_engagement": {
        "description": "OBRIGATORIO em toda ordem ofensiva: cria a estrutura meta COMPLETA (cobertura + goal + fact de origem + seed intent) e LIGA O ENGINE — o loop fechado roda ATE o goal ser provado. Nao pare no recon: progrida recon -> analise -> exploracao -> prova.",
        "parameters": {"type": "object", "properties": {
            "alvo": {"type": "string"}, "objetivo": {"type": "string"},
            "tokens_max": {"type": "integer"}, "steps_max": {"type": "integer"},
            "segundos_max": {"type": "number"}},
            "required": ["alvo", "objetivo"]}},
    "blackex_engagement_status": {
        "description": "Estado do engajamento: goals abertos/provados, orcamento, proximos intents.",
        "parameters": {"type": "object", "properties": {}, "required": []}},
    "blackex_engagement_stop": {
        "description": "Para o engine do engajamento atual.",
        "parameters": {"type": "object", "properties": {}, "required": []}},
}

for _nome, _esq in SCHEMA.items():
    registry.register(
        name=_nome, toolset="blackex",
        schema={"name": _nome, **_esq},
        handler={"blackex_start_engagement": blackex_start_engagement,
                 "blackex_engagement_status": blackex_engagement_status,
                 "blackex_engagement_stop": blackex_engagement_stop}[_nome])
