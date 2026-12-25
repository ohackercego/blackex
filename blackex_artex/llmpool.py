"""llmpool (ARTEX llmpool/pool.go + health.go) no Blackex: cadeia de perfis
LLM com failover por saude.

- Member: um perfil LLM (nome, modelo, prioridade).
- RecordCall aplica a politica de saude: soft trip (recusa do provedor)
  nao derruba um perfil saudavel (o soft-block transitório do Vyce entra
  aqui como health='soft'), fail/hardFail degrada com cooldown.
- A cadeia serve o proximo perfil ordenado por (prioridade, saude).
"""
from __future__ import annotations

import threading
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


@dataclass
class RateLimit:
    """O teto de chamadas por provedor (o padrao do NIM gratuito: 20/s, 40/min).
    Personalizavel por provedor (o env BLACKEX_RATELIMIT_<NOME>: 'rps/rpm')."""
    por_segundo: int = 20
    por_minuto: int = 40

    def __init__(self, por_segundo: int = 20, por_minuto: int = 40) -> None:
        self.por_segundo = por_segundo
        self.por_minuto = por_minuto


class RateLimiter:
    """O controlador: registra as chamadas e bloqueia quando o teto estoura
    (o janela de 1s e a de 60s)."""

    def __init__(self) -> None:
        self._chamadas_seg: list[float] = []
        self._chamadas_min: list[float] = []
        self._lock = threading.Lock()

    def permitir(self, rl: RateLimit) -> tuple[bool, float]:
        """(pode_chamar, segundos_de_espera) — a checagem das duas janelas."""
        agora = time.time()
        with self._lock:
            self._chamadas_seg = [t for t in self._chamadas_seg if agora - t < 1.0]
            self._chamadas_min = [t for t in self._chamadas_min if agora - t < 60.0]
            if len(self._chamadas_seg) >= rl.por_segundo:
                espera = 1.0 - (agora - self._chamadas_seg[0])
                return False, max(0.05, espera)
            if len(self._chamadas_min) >= rl.por_minuto:
                espera = 60.0 - (agora - self._chamadas_min[0])
                return False, max(0.05, espera)
            self._chamadas_seg.append(agora)
            self._chamadas_min.append(agora)
            return True, 0.0


def rate_limit_do_env(nome: str) -> RateLimit:
    """O teto personalizado do operador (o env BLACKEX_RATELIMIT_<NOME>:
    'rps/rpm', ex: '20/40'). Default: 20/s, 40/min (o padrao do NIM gratuito)."""
    import os
    padrao = os.getenv(f"BLACKEX_RATELIMIT_{nome.upper()}", "").strip()
    if padrao and "/" in padrao:
        try:
            rps, rpm = padrao.split("/")
            return RateLimit(int(rps), int(rpm))
        except Exception:
            pass
    return RateLimit(20, 40)  # o padrao do NIM gratuito


# o Pool ganha o rate limiter por membro
_orig_pool_init = Pool.__init__
def pool_init_com_rate(self, membros=None):
    _orig_pool_init(self, membros)
    self._limiters: dict[int, tuple[RateLimiter, RateLimit]] = {}
Pool.__init__ = pool_init_com_rate

def _limiter_do(self, membro: Member):
    if membro.id not in self._limiters:
        self._limiters[membro.id] = (
            RateLimiter(), rate_limit_do_env(membro.nome))
    return self._limiters[membro.id]

def pode_chamar(self, membro: Member) -> tuple[bool, float]:
    rl, rl_val = _limiter_do(self, membro)
    return rl.permitir(rl_val)
Pool._limiter_do = _limiter_do
Pool.pode_chamar = pode_chamar
