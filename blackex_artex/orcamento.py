"""Orcamentos (ARTEX agent/budget.go) no Blackex.

- Ledger por tarefa: orcamento de tokens e de turnos (steps).
- Rodada do planner tem medidor proprio (wrapup inclusive).
- Worker herda o orcamento da tarefa: o limite e da TAREFA, nao do
  processo (o max_iterations e compartilhado com subagentes, padrao do
  Hermes — aqui espelhamos com o ledger).
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field


@dataclass
class Medidor:
    tokens: int = 0
    turnos: int = 0
    wrapup: bool = False
    _aberto: bool = True

    def registrar(self, tokens: int = 0, turnos: int = 0) -> None:
        if self._aberto:
            self.tokens += tokens
            self.turnos += turnos


class BudgetLedger:
    """Orcamento da tarefa: tokens, steps e paredes de tempo. Fail-closed:
    o metodo permitir() recusa quando esgotado."""

    def __init__(self, tokens_max: int = 500_000, steps_max: int = 300,
                 segundos_max: float | None = None) -> None:
        self.tokens_max = tokens_max
        self.steps_max = steps_max
        self.segundos_max = segundos_max
        self._inicio = time.monotonic()
        self.tokens_usados = 0
        self.steps_usados = 0
        self._lock = threading.Lock()
        self._medidor: Medidor | None = None
        self._llm_usage: list[dict] = []

    def abrir_rodada_planner(self, wrapup: bool = False) -> Medidor:
        with self._lock:
            self._medidor = Medidor(wrapup=wrapup)
            return self._medidor

    def fechar_rodada_planner(self) -> None:
        with self._lock:
            if self._medidor is not None:
                self.tokens_usados += self._medidor.tokens
                self.steps_usados += self._medidor.turnos
                self._medidor._aberto = False
                self._medidor = None

    def registrar_worker(self, tokens: int = 0, steps: int = 1) -> bool:
        """Registra uso de worker; False se o orcamento estourou."""
        with self._lock:
            self.tokens_usados += tokens
            self.steps_usados += steps
            return self.permitido()

    def permitido(self) -> bool:
        if self.tokens_usados >= self.tokens_max:
            return False
        if self.steps_usados >= self.steps_max:
            return False
        if self.segundos_max is not None:
            if time.monotonic() - self._inicio >= self.segundos_max:
                return False
        return True

    def restante_segundos(self) -> float | None:
        if self.segundos_max is None:
            return None
        return max(0.0, self.segundos_max - (time.monotonic() - self._inicio))

    def abaixo_de(self, fracao: float) -> bool:
        """Alerta de disciplina: restante abaixo de X% do orcamento."""
        rest_t = 1.0 - (self.tokens_usados / max(1, self.tokens_max))
        rest_s = 1.0 - (self.steps_usados / max(1, self.steps_max))
        return min(rest_t, rest_s) >= fracao

    def registrar_usage(self, perfil: str, tokens_entrada: int = 0,
                        tokens_saida: int = 0, custo_micros: int = 0) -> None:
        """llmrec (ARTEX llmrec/): o uso real por perfil, auditavel."""
        self._llm_usage.append({"perfil": perfil, "in": tokens_entrada,
                                "out": tokens_saida, "custo_micros": custo_micros,
                                "t": time.time()})

    def resumo(self) -> dict:
        return {
            "tokens": f"{self.tokens_usados}/{self.tokens_max}",
            "steps": f"{self.steps_usados}/{self.steps_max}",
            "segundos_restantes": (round(self.restante_segundos(), 1)
                                   if self.restante_segundos() is not None else None),
            "permitido": self.permitido(),
        }
