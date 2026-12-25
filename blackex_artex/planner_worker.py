"""Planner/worker do ARTEX no Blackex.

Planner: le o overview dos dois grafos, emite intents (0..N por rodada,
com motivo), nunca executa. Worker: executa UM intent e escreve de volta
(fatos/achados) antes de terminar. Falsification-first: antes de explorar
uma cadeia, probe diferencial minimo.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .grafo import GrafoBlackex
from .memoria import MemoriaPreditiva, contexto_do_alvo

@dataclass
class Decisao:
    intents: list[str] = field(default_factory=list)
    motivos: list[str] = field(default_factory=list)
    prove: list[tuple[int, int]] = field(default_factory=list)  # (goal, achado)
    espera: str = ""
    sugestoes: list = field(default_factory=list)
    evitar_tecnicas: list = field(default_factory=list)


class Planner:
    """Decide a rodada a partir do grafo. Regras do ARTEX:
    - intent ja coberto por aberta/rodando: nao re-emitir
    - 0 intents e resultado normal, mas exige motivo legitimo
    - fato source=target_response nao prova goal
    """

    def __init__(self, grafo: GrafoBlackex) -> None:
        self.g = grafo

    def rodada(self, alvo: str = "") -> Decisao:
        d = Decisao()
        ov = self.g.overview()
        # memoria preditiva: o despacho sai do historico (sem token, <1ms)
        try:
            db = self.g.con.execute("PRAGMA database_list").fetchall()[0][2]
            self._mem = MemoriaPreditiva(db)
            d.sugestoes = self._mem.sugerir(contexto_do_alvo(alvo))
            d.evitar_tecnicas = [e["tecnica"] for e in self._mem.evitar(contexto_do_alvo(alvo))]
        except Exception:
            pass
        agora = __import__("time").time()
        # not_before: intents agendados ficam fora da fila ate a janela
        prontos = [i for i in ov["intents"] if not i.get("not_before") or i["not_before"] <= agora]
        agendados = [i for i in ov["intents"] if i.get("not_before") and i["not_before"] > agora]
        abertas = {i["titulo"] for i in prontos
                   if i["estado"] in ("aberta", "rodando")}
        feitas = {i["titulo"] for i in ov["intents"] if i["estado"] == "done"}
        for goal in self.g.goals_abertos():
            # 1) algum achado confirmado deste goal prova?
            for ach in ov["achados"]:
                if ach["confianca"] != "confirmado":
                    continue
                intent = next((i for i in ov["intents"]
                               if i["id"] == ach["intent_id"]), None)
                if intent and intent["goal_id"] == goal["id"]:
                    if self.g.prove_goal(goal["id"], ach["id"], intent["titulo"]):
                        d.prove.append((goal["id"], ach["id"]))
            # 2) goal ainda aberto e sem cobertura? emite intent
            if any(g["id"] == goal["id"] for g in self.g.goals_abertos()):
                titulo = f"explorar: {goal['texto']}"
                if titulo not in abertas and titulo not in feitas:
                    d.intents.append(titulo)
                    d.motivos.append(f"goal {goal['id']} sem cobertura")
        if not d.intents and not d.prove:
            d.espera = ("sem direcao nova: metas cobertas por intents abertos "
                        "ou ja provadas")
        return d


class Worker:
    """Executa um intent. O executor real (bash/ferramentas do Hermes) fica
    fora: `executar` recebe uma funcao e grava o que ela devolve."""

    def __init__(self, grafo: GrafoBlackex, alvo: str = "", tecnica: str = "") -> None:
        self.g = grafo
        self._alvo = alvo
        self._tecnica = tecnica

    def executar(self, intent_id: int, acao) -> dict:
        self.g.intent_estado(intent_id, "rodando")
        try:
            resultado = acao()
        except Exception as e:  # falha de execucao = estado blocked
            self.g.intent_estado(intent_id, "blocked", str(e))
            return {"intent": intent_id, "estado": "blocked", "erro": str(e)}
        # write-back imediato (nada de guardar para o fim)
        if isinstance(resultado, dict):
            for fato in resultado.get("fatos", []):
                self.g.record_fact(intent_id, fato, source="worker")
            for ach in resultado.get("achados", []):
                self.g.report_finding(
                    intent_id, ach.get("titulo", ""), ach.get("severidade", "info"),
                    ach.get("classe", ""), ach.get("poc", ""), ach.get("evidencia"))
        self.g.intent_estado(intent_id, "done",
                             str(resultado.get("resumo", ""))[:200])
        # memoria preditiva: o resultado alimenta o banco (sem token, <1ms)
        try:
            db = self.g.con.execute("PRAGMA database_list").fetchall()[0][2]
            mem = MemoriaPreditiva(db)
            ach = resultado.get("achados", []) if isinstance(resultado, dict) else []
            resultado_r = ("confirmado" if any(
                a.get("evidencia") for a in ach) else "negativo")
            mem.registrar(contexto_do_alvo(self._alvo or ""), 
                          self._tecnica or "generico", resultado_r,
                          str(resultado.get("resumo", ""))[:200])
        except Exception:
            pass  # a memoria nunca derruba o worker
        return {"intent": intent_id, "estado": "done", "resultado": resultado}
