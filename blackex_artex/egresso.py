"""Governador de egresso (ARTEX) no Blackex.

Token bucket por host com teto de concorrencia, jitter e backoff em
429/503. Todo acesso externo passa por `chamar`; o sender de probes e o
sistema de ferramentas recebem o acesso mediado, nunca o cru.
"""
from __future__ import annotations

import random
import threading
from typing import Callable
import time
from collections import defaultdict
from dataclasses import dataclass, field
from urllib.parse import urlsplit


@dataclass
class Perfil:
    req_por_seg: float = 4.0
    burst: int = 8
    concorrencia: int = 4
    backoff_base_s: float = 1.0
    backoff_max_s: float = 60.0
    jitter: float = 0.15


class Governador:
    """Estado por host: tokens, janela aberta (429/503) e contagem ativa."""

    def __init__(self, perfil: Perfil | None = None) -> None:
        self.perfil = perfil or Perfil()
        self._lock = threading.Lock()
        self._tokens: dict[str, float] = {}
        self._ultimo: dict[str, float] = {}
        self._bloqueado_ate: dict[str, float] = {}
        self._falhas: dict[str, int] = defaultdict(int)
        self._ativos: dict[str, int] = defaultdict(int)

    @staticmethod
    def host_de(url: str) -> str:
        return (urlsplit(url).hostname or "").lower()

    def _agora(self) -> float:
        return time.monotonic()

    def permitir(self, host: str) -> bool:
        with self._lock:
            t = self._agora()
            if self._bloqueado_ate.get(host, 0) > t:
                return False
            if self._ativos[host] >= self.perfil.concorrencia:
                return False
            cap = self.perfil.burst
            tokens = self._tokens.get(host, float(cap))
            ultimo = self._ultimo.get(host, t)
            tokens = min(float(cap), tokens + (t - ultimo) * self.perfil.req_por_seg)
            if tokens < 1.0:
                self._tokens[host] = tokens
                self._ultimo[host] = t
                return False
            self._tokens[host] = tokens - 1.0
            self._ultimo[host] = t
            self._ativos[host] += 1
            return True

    def liberar(self, host: str) -> None:
        with self._lock:
            self._ativos[host] = max(0, self._ativos[host] - 1)

    def falhou(self, host: str, status: int | None = None) -> float:
        """429/503 abre janela com backoff exponencial + jitter; devolve os
        segundos de espera (0 = nenhuma janela)."""
        with self._lock:
            if status not in (429, 503):
                self._falhas[host] = max(0, self._falhas[host] - 1)
                return 0.0
            self._falhas[host] += 1
            espera = min(self.perfil.backoff_max_s,
                         self.perfil.backoff_base_s * (2 ** (self._falhas[host] - 1)))
            espera *= 1 + random.uniform(0, self.perfil.jitter)
            self._bloqueado_ate[host] = self._agora() + espera
            return espera

    def esperar_slot(self, host: str, timeout: float = 10.0) -> bool:
        """Bloqueia ate o host ter slot; False em timeout."""
        fim = self._agora() + timeout
        while self._agora() < fim:
            if self.permitir(host):
                return True
            time.sleep(0.05)
        return False

    def chamar(self, url: str, envio: Callable, *args, **kw):
        """Executa `envio` mediado: slot de token + concorrencia + backoff.
        `envio(url, *args)` deve devolver objeto com `.status`."""
        host = self.host_de(url)
        if not self.esperar_slot(host):
            raise RuntimeError(f"egress: sem slot para {host} em 10s")
        try:
            r = envio(url, *args, **kw)
            status = getattr(r, "status", None)
            if status in (429, 503):
                self.falhou(host, status)
            else:
                self.falhou(host)  # sucesso reseta falhas gradualmente
            return r
        finally:
            self.liberar(host)


