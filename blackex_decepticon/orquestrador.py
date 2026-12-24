"""Enxerto Decepticon no Blackex: orquestrador + especialistas + OPPLAN.

Modelo do Decepticon preservado:
- O orquestrador NAO tem shell; todo trabalho ofensivo vai por task()
  para especialistas (recon, exploit, verifier...).
- Cada especialista devolve um pacote observavel (OBSERVATIONS / BLOCKED /
  BUDGET_EXHAUSTED), observacao separada de hipotese.
- OPPLAN versionado com objetivos e dependencias; RoE checada antes de
  cada despacho (fail-closed).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

# especialistas do catalogo padrao (prompt own em prompts_blackex/)
ESPECIALISTAS = {
    "recon": {"descricao": "inventario de superficie com evidencia"},
    "exploit": {"descricao": "PoC a partir de primitivas validadas"},
    "verifier": {"descricao": "verificacao independente de achados"},
    "reporter": {"descricao": "consolidacao de relatorio"},
}


@dataclass
class Objetivo:
    id: int
    titulo: str
    estado: str = "pendente"      # pendente|pronto|em_execucao|completo|bloqueado
    depende_de: list[int] = field(default_factory=list)
    resultado: str = ""


class OPPLAN:
    """Plano versionado; cada mudanca incrementa a versao."""

    def __init__(self) -> None:
        self.objetivos: list[Objetivo] = []
        self.versao = 0
        self._seq = 0

    def add(self, titulo: str, depende_de: list[int] | None = None) -> int:
        self._seq += 1
        deps = depende_de or []
        estado = "pendente" if deps else "pronto"
        self.objetivos.append(
            Objetivo(id=self._seq, titulo=titulo, estado=estado,
                     depende_de=deps))
        self.versao += 1
        return self._seq

    def prontos(self) -> list[Objetivo]:
        """Objetivo vira pronto quando todas as dependencias estao completas."""
        completos = {o.id for o in self.objetivos if o.estado == "completo"}
        for o in self.objetivos:
            if (o.estado == "pendente" and o.depende_de
                    and all(d in completos for d in o.depende_de)):
                o.estado = "pronto"
                self.versao += 1
        return [o for o in self.objetivos if o.estado == "pronto"]

    def iniciar(self, id: int) -> None:
        self._set(id, "em_execucao")

    def completar(self, id: int, resultado: str) -> None:
        self._set(id, "completo", resultado)

    def bloquear(self, id: int, motivo: str) -> None:
        self._set(id, "bloqueado", motivo)

    def _set(self, id: int, estado: str, resultado: str = "") -> None:
        for o in self.objetivos:
            if o.id == id:
                o.estado = estado
                o.resultado = resultado
                self.versao += 1
                return
        raise KeyError(id)


class Orquestrador:
    """Sem shell: so despacha task() e sintetiza."""

    def __init__(self, roe: set[str] | None = None, registro=None,
                 consulta_escopo=None) -> None:
        self.roe = roe                # alvos autorizados fixos (opcional)
        self._consulta_escopo = consulta_escopo  # Callable(alvo)->bool do grafo
        self.registro = registro      # callable(alvo, acao) para log/auditoria
        self.historico: list[dict] = []

    def _no_escopo(self, alvo: str) -> bool:
        if self._consulta_escopo is not None:
            return self._consulta_escopo(alvo)
        if not self.roe:
            return False
        return alvo in self.roe or any(
            alvo.endswith("." + r) for r in self.roe)

    def task(self, especialista: str, alvo: str, objetivo: str,
             executar) -> dict:
        """Despacha UM especialista. Fail-closed no escopo; o especialista
        e uma funcao `executar(alvo, objetivo)` injetada pelo chamador
        (no fork real, o subagente do Hermes)."""
        if especialista not in ESPECIALISTAS:
            return {"estado": "BLOCKED", "motivo": f"especialista desconhecido: {especialista}"}
        if not self._no_escopo(alvo):
            return {"estado": "BLOCKED",
                    "motivo": f"alvo fora do RoE: {alvo}"}
        if self.registro:
            self.registro(alvo, f"{especialista}: {objetivo}")
        try:
            pacote = executar(alvo, objetivo)
        except Exception as e:
            pacote = {"estado": "BLOCKED", "motivo": f"{type(e).__name__}: {e}"}
        pacote.setdefault("especialista", especialista)
        pacote.setdefault("alvo", alvo)
        self.historico.append(pacote)
        return pacote

    def sintetizar(self) -> dict:
        ok = [p for p in self.historico if p.get("estado") == "OBSERVATIONS"]
        bloqueados = [p for p in self.historico if p.get("estado") == "BLOCKED"]
        return {"observacoes": len(ok), "bloqueados": len(bloqueados),
                "detalhes": self.historico}
