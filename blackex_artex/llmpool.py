"""llmpool (ARTEX llmpool/pool.go + health.go) no Blackex: cadeia de perfis
LLM com failover por saude.

- Member: um perfil LLM (nome, modelo, prioridade).
- RecordCall aplica a politica de saude: soft trip (recusa do provedor)
  nao derruba um perfil saudavel (o soft-block transitório do Vyce entra
  aqui como health='soft'), fail/hardFail degrada com cooldown.
- A cadeia serve o proximo perfil ordenado por (prioridade, saude).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class Member:
    id: int
    nome: str
    modelo: str
    prioridade: int = 100
    # saude: ok | soft (bloqueio transitório) | fail (erro) | hard (fora)
    saude: str = "ok"
    cooldown_ate: float = 0.0
    falhas_seguidas: int = 0


class Pool:
    """A cadeia de perfis: o proximo saudavel na ordem de prioridade.
    Politica do health.go: recusa medida (soft) nunca derruba um perfil
    saudavel; falhas de infra (fail) acumulam e bencam com cooldown."""

    def __init__(self, membros: list[Member] | None = None) -> None:
        self.membros = membros or []

    @classmethod
    def do_env(cls) -> "Pool":
        """Perfis do BLACKEX_LLM_POOL: 'nome|modelo|prioridade;...' com a
        chave de cada um no env (BLACKEX_LLM_KEY_<NOME>) — o padrao dos
        providers custom do Hermes."""
        import os
        bruto = os.getenv("BLACKEX_LLM_POOL", "")
        membros: list[Member] = []
        for i, item in enumerate(x for x in bruto.split(";") if x.strip()):
            partes = item.split("|")
            nome = partes[0].strip()
            modelo = partes[1].strip() if len(partes) > 1 else ""
            prio = int(partes[2]) if len(partes) > 2 else (i + 1) * 10
            membros.append(Member(id=i + 1, nome=nome, modelo=modelo,
                                  prioridade=prio))
        return cls(membros)

    def _ordenada(self) -> list[Member]:
        agora = time.time()
        # a politica do health.go: o cooldown E a penalidade — fora dele o
        # perfil preferido volta (saude soft/fail nao demove quem voltou)
        elegiveis = [m for m in self.membros
                     if m.saude != "hard" and m.cooldown_ate <= agora]
        return sorted(elegiveis, key=lambda m: m.prioridade)

    def proximo(self) -> Member | None:
        """O proximo perfil a usar (saudaveis por prioridade)."""
        ordem = self._ordenada()
        return ordem[0] if ordem else None

    def record_call(self, membro: Member, resultado: str) -> None:
        """RecordCall (health.go:163): aplica a politica a um chamada."""
        if resultado in ("ok", "soft", "fail", "hard"):
            membro.saude = resultado
        if resultado == "soft":
            # recusa medida: bloqueio transitório curto (o provedor volta)
            membro.cooldown_ate = time.time() + 120
        elif resultado == "fail":
            membro.falhas_seguidas += 1
            membro.cooldown_ate = time.time() + 60 * min(30, 2 ** membro.falhas_seguidas)
        elif resultado == "hard":
            membro.saude = "hard"  # fora ate o operador religar
        else:  # sucesso: zera a saude
            membro.saude = "ok"
            membro.falhas_seguidas = 0
            membro.cooldown_ate = 0.0
