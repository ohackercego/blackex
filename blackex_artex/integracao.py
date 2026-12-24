"""Integra o enxerto ao agente Blackex (Hermes).

Exposto como toolset: o agente ganha ferramentas grafo_* e task_* que
escrevem nos dois grafos e despacham especialistas. O agente continua
sendo o Hermes (loop, skills, memoria); o que muda e o modelo de
operacao: intents + provas + escopo fail-closed.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from blackex_artex.grafo import GrafoBlackex
from blackex_artex.planner_worker import Planner, Worker
from blackex_artex.escudo import envolver_dado, tail_untrusted
from blackex_decepticon.orquestrador import Orquestrador, OPPLAN


class BlackexRuntime:
    """Estado compartilhado dos enxertos para uma sessao do agente."""

    def __init__(self, db: str | Path = ":memory:", registro: Callable[[str, str], None] | None = None) -> None:
        self.grafo = GrafoBlackex(db)
        self.planner = Planner(self.grafo)
        self.worker = Worker(self.grafo)
        # o RoE vive no grafo (blackex_scope): o orquestrador consulta o mesmo
        # escopo fail-closed na hora do despacho
        self.orquestrador = Orquestrador(
            registro=registro, consulta_escopo=self.grafo.permitido)
        self.opplan = OPPLAN()

    # ------------------------------------------------------------- ferramentas
    def tool_grafo_overview(self) -> str:
        return json.dumps(self.grafo.overview(), ensure_ascii=False)

    def tool_add_intent(self, goal_id: int, titulo: str) -> str:
        return json.dumps({"intent_id": self.grafo.add_intent(goal_id, titulo)})

    def tool_record_fact(self, intent_id: int, texto: str, source: str = "worker") -> str:
        return json.dumps({"fato_id": self.grafo.record_fact(intent_id, texto, source)})

    def tool_report_finding(self, intent_id: int, titulo: str, severidade: str,
                            classe: str, poc: str) -> str:
        return json.dumps({"achado_id": self.grafo.report_finding(
            intent_id, titulo, severidade, classe, poc)})

    def tool_prove_goal(self, goal_id: int, achado_id: int) -> str:
        ok = self.grafo.prove_goal(goal_id, achado_id, "")
        return json.dumps({"provado": ok})

    def tool_task(self, especialista: str, alvo: str, objetivo: str,
                  executar: Callable[[str, str], dict] | None = None,
                  parent_agent=None) -> str:
        """Despacha UM especialista. Com parent_agent, o especialista e um
        SUBAGENTE real do Blackex (delegate_task); sem agente pai, cai no
        executor local (testes/stub)."""
        if executar is None:
            from .especialistas import construir_despachante
            executar = construir_despachante(parent_agent)
        return json.dumps(self.orquestrador.task(especialista, alvo, objetivo, executar))

    def tool_opplan_add(self, titulo: str, depende_de: str = "") -> str:
        deps = [int(x) for x in depende_de.split(",") if x.strip()]
        return json.dumps({"objetivo_id": self.opplan.add(titulo, deps)})

    def tool_opplan_list(self) -> str:
        return json.dumps({"versao": self.opplan.versao, "objetivos": [
            {"id": o.id, "titulo": o.titulo, "estado": o.estado,
             "depende_de": o.depende_de} for o in self.opplan.objetivos]})

    # ------------------------------------------------------------- prompt tail
    def tail_do_prompt(self, corpo: str) -> str:
        """Anexa os blocos code-owned (nunca armazenados em prompt editavel)."""
        return tail_untrusted(corpo)

    def envolver_saida_ferramenta(self, nome: str, conteudo: str) -> str:
        return envolver_dado(nome, conteudo)
