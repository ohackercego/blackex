"""Blackex toolset: os dois grafos + orquestrador como ferramentas do agente.

Ferramentas:
- blackex_overview: leitura dos dois grafos (assets + exploracao)
- blackex_add_intent: planner emite intent para um goal
- blackex_record_fact: worker grava fato (source worker|target_response)
- blackex_report_finding: achado com PoC (so este prova goal)
- blackex_prove_goal: tenta provar um goal com um achado (fail-closed)
- blackex_task: despacha especialista (RoE fail-closed)
- blackex_opplan_add / blackex_opplan_list: plano versionado
- blackex_scope: registra allow/deny no escopo do grafo
"""
from __future__ import annotations

import json
from pathlib import Path

from tools.registry import registry

def _runtime() -> "BlackexRuntime":  # lazy: evita import ciclico no discovery
    from blackex_artex.integracao import BlackexRuntime
    global _RUNTIME
    if _RUNTIME is None:
        _RUNTIME = BlackexRuntime(db=_caminho_db())
    return _RUNTIME

_RUNTIME = None

def _caminho_db() -> str:
    try:
        from blackex_constants import get_blackex_home
        base = Path(HERMES_HOME)
    except Exception:
        base = Path.home() / ".blackex"
    base.mkdir(parents=True, exist_ok=True)
    return str(base / "blackex_grafos.db")

def _ok(**kw) -> str:
    return json.dumps({"success": True, **kw}, ensure_ascii=False)

def _err(msg: str) -> str:
    return json.dumps({"success": False, "error": msg}, ensure_ascii=False)

def _check() -> bool:
    try:
        _runtime(); return True
    except Exception:
        return False

# ------------------------------------------------------------------ overview
def blackex_overview() -> str:
    try:
        return _ok(overview=_runtime().tool_grafo_overview())
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

# -------------------------------------------------------------- add_intent
def blackex_add_intent(goal_id: int, titulo: str) -> str:
    if not titulo.strip():
        return _err("titulo vazio")
    try:
        return _runtime().tool_add_intent(int(goal_id), titulo.strip())
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

# ------------------------------------------------------------ record_fact
def blackex_record_fact(intent_id: int, texto: str, source: str = "worker") -> str:
    if source not in ("worker", "target_response", "tool"):
        return _err("source invalido (worker|target_response|tool)")
    try:
        return _runtime().tool_record_fact(int(intent_id), texto, source)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

# ---------------------------------------------------------- report_finding
def blackex_report_finding(intent_id: int, titulo: str, severidade: str,
                           classe: str, poc: str) -> str:
    if severidade not in ("info", "low", "medium", "high", "critical"):
        return _err("severidade invalida")
    if not poc.strip():
        return _err("achado sem PoC e recusado: reproduza e passe o poc")
    try:
        return _runtime().tool_report_finding(int(intent_id), titulo,
                                              severidade, classe, poc)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

# -------------------------------------------------------------- prove_goal
def blackex_prove_goal(goal_id: int, achado_id: int) -> str:
    try:
        return _runtime().tool_prove_goal(int(goal_id), int(achado_id))
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

# -------------------------------------------------------------------- task
def blackex_task(especialista: str, alvo: str, objetivo: str, parent_agent=None) -> str:
    """parent_agent chega por kwarg do dispatcher (contrato do plugin):
    com ele, o especialista roda como SUBAGENTE real; sem ele, executor local."""
    if not objetivo.strip():
        return _err("objetivo vazio")
    try:
        return _runtime().tool_task(especialista, alvo, objetivo, parent_agent=parent_agent)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

# ------------------------------------------------------------------ opplan
def blackex_opplan_add(titulo: str, depende_de: str = "") -> str:
    try:
        return _runtime().tool_opplan_add(titulo, depende_de or "")
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

def blackex_opplan_list() -> str:
    try:
        return _runtime().tool_opplan_list()
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

# ------------------------------------------------------------------- escopo
def blackex_scope(regra: str, alvo: str) -> str:
    if regra not in ("allow", "deny"):
        return _err("regra deve ser allow ou deny")
    if not alvo.strip():
        return _err("alvo vazio")
    try:
        _runtime().grafo.escopo(regra, alvo.strip().lower())
        return _ok(regra=regra, alvo=alvo.strip().lower())
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")

registry.register(
    name="blackex_overview", toolset="blackex",
    schema={"name": "blackex_overview",
            "description": "Leitura dos dois grafos Blackex (assets + exploracao): metas, intents, fatos e achados.",
            "parameters": {"type": "object", "properties": {}, "required": []}},
    handler=lambda args, **kw: blackex_overview(),
    check_fn=_check)

registry.register(
    name="blackex_add_intent", toolset="blackex",
    schema={"name": "blackex_add_intent",
            "description": "Planner: emite UM intent para um goal aberto. Intent coberto por aberta/rodando nao deve ser re-emitido; 0 intents exige motivo.",
            "parameters": {"type": "object",
                           "properties": {"goal_id": {"type": "integer"},
                                          "titulo": {"type": "string",
                                                     "description": "Comece com 'explorar: ' e seja concreto"}},
                           "required": ["goal_id", "titulo"]}},
    handler=lambda args, **kw: blackex_add_intent(args.get("goal_id"), args.get("titulo", "")),
    check_fn=_check)

registry.register(
    name="blackex_record_fact", toolset="blackex",
    schema={"name": "blackex_record_fact",
            "description": "Worker grava fato no grafo de exploracao. source=target_response NUNCA prova um goal.",
            "parameters": {"type": "object",
                           "properties": {"intent_id": {"type": "integer"},
                                          "texto": {"type": "string"},
                                          "source": {"type": "string", "enum": ["worker", "target_response", "tool"]}},
                           "required": ["intent_id", "texto"]}},
    handler=lambda args, **kw: blackex_record_fact(args.get("intent_id"),
                                                   args.get("texto", ""),
                                                   args.get("source", "worker")),
    check_fn=_check)

registry.register(
    name="blackex_report_finding", toolset="blackex",
    schema={"name": "blackex_report_finding",
            "description": "Achado com PoC reproduzido nesta execucao. O portao adversarial deve ter sido argumentado antes. Sem poc, recusa.",
            "parameters": {"type": "object",
                           "properties": {"intent_id": {"type": "integer"},
                                          "titulo": {"type": "string"},
                                          "severidade": {"type": "string", "enum": ["info", "low", "medium", "high", "critical"]},
                                          "classe": {"type": "string"},
                                          "poc": {"type": "string"}},
                           "required": ["intent_id", "titulo", "severidade", "poc"]}},
    handler=lambda args, **kw: blackex_report_finding(args.get("intent_id"),
                                                      args.get("titulo", ""),
                                                      args.get("severidade", "info"),
                                                      args.get("classe", ""),
                                                      args.get("poc", "")),
    check_fn=_check)

registry.register(
    name="blackex_prove_goal", toolset="blackex",
    schema={"name": "blackex_prove_goal",
            "description": "Prova um goal com um achado CONFIRMADO do intent do proprio goal. Fato do alvo nao prova.",
            "parameters": {"type": "object",
                           "properties": {"goal_id": {"type": "integer"},
                                          "achado_id": {"type": "integer"}},
                           "required": ["goal_id", "achado_id"]}},
    handler=lambda args, **kw: blackex_prove_goal(args.get("goal_id"), args.get("achado_id")),
    check_fn=_check)

registry.register(
    name="blackex_task", toolset="blackex",
    schema={"name": "blackex_task",
            "description": "Despacha UM especialista (recon|exploit|verifier|reporter) para UM alvo. RoE fail-closed: alvo fora do escopo e BLOCKED.",
            "parameters": {"type": "object",
                           "properties": {"especialista": {"type": "string", "enum": ["recon", "exploit", "verifier", "reporter"]},
                                          "alvo": {"type": "string"},
                                          "objetivo": {"type": "string"}},
                           "required": ["especialista", "alvo", "objetivo"]}},
    handler=lambda args, **kw: blackex_task(args.get("especialista", ""),
                                            args.get("alvo", ""),
                                            args.get("objetivo", "")),
    check_fn=_check)

registry.register(
    name="blackex_opplan_add", toolset="blackex",
    schema={"name": "blackex_opplan_add",
            "description": "Adiciona objetivo ao OPPLAN (dependencias por id separado por virgula).",
            "parameters": {"type": "object",
                           "properties": {"titulo": {"type": "string"},
                                          "depende_de": {"type": "string"}},
                           "required": ["titulo"]}},
    handler=lambda args, **kw: blackex_opplan_add(args.get("titulo", ""),
                                                  args.get("depende_de", "")),
    check_fn=_check)

registry.register(
    name="blackex_opplan_list", toolset="blackex",
    schema={"name": "blackex_opplan_list",
            "description": "Estado atual do OPPLAN (versao, objetivos, estados).",
            "parameters": {"type": "object", "properties": {}, "required": []}},
    handler=lambda args, **kw: blackex_opplan_list(),
    check_fn=_check)

registry.register(
    name="blackex_scope", toolset="blackex",
    schema={"name": "blackex_scope",
            "description": "Cobertura de escopo (modelo ARTEX): registra o que VOCE planeja testar; hosts tocados entram automaticamente. Uma regra deny bloqueia o host explicitamente.",
            "parameters": {"type": "object",
                           "properties": {"regra": {"type": "string", "enum": ["allow", "deny"]},
                                          "alvo": {"type": "string"}},
                           "required": ["regra", "alvo"]}},
    handler=lambda args, **kw: blackex_scope(args.get("regra", ""), args.get("alvo", "")),
    check_fn=_check)
