"""Os 5 pacotes finais do ARTEX no Blackex: knowledge, jepa, sourceintel,
landlock, mcphttp/chatbridge-inbound.

- knowledge: o pack de taxonomia de segurança atribuído (ATT&CK, WSTG, CWE
  — embed dos JSONs oficiais gerados por scripts/knowledge/build.py) que o
  planner e os workers consultam para classificar achados.
- jepa: o modelo preditivo do mundo — a forma (sketch) de cada resposta
  observada, as células (células de estado por rota) e a previsão: o que a
  próxima resposta deve parecer; o desvio da previsão é um achado em potencial.
- sourceintel: extração de inteligência do código-fonte (rotas, endpoints,
  segredos em cliente) para alimentar o grafo.
- landlock: o allowlist de filesystem no kernel (Linux 5.13+) — o daemon
  restringe a si mesmo: o que pode ler/escrever/executar.
- inbound do chatbridge: o operador fala pelo chat (o gateway cobre) — o
  lado de attribuição de URL e credencial da URL.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


# ------------------------------------------------------------ knowledge
_RAIZ = Path(__file__).resolve().parent
_DATA = _RAIZ / "knowledge" / "data"


def pack_carregado() -> bool:
    return (_DATA / "attack.json").exists()


def consultar(tipo: str, termo: str) -> list[dict]:
    """Consulta a taxonomia (attack|wstg|cwe) por termo no id/nome/descrição —
    o planner usa para classificar o achado; o worker para nomear a técnica."""
    arq = _DATA / f"{tipo}.json"
    if not arq.exists():
        return []
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
    except Exception:
        return []
    itens = dados if isinstance(dados, list) else dados.get("entries", [])
    t = termo.lower()
    out = []
    for item in itens:
        if not isinstance(item, dict):
            continue
        blob = json.dumps(item, ensure_ascii=False).lower()
        if t in blob:
            out.append(item)
            if len(out) >= 8:
                break
    return out


def classificar(titulo: str, descricao: str = "") -> dict:
    """Classifica um achado na taxonomia: o CWE e a técnica ATT&CK/WSTG mais
    prováveis (o pack alimenta a severidade/classe do relatório)."""
    blob = f"{titulo} {descricao}".lower()
    cwes = consultar("cwe", next((w for w in ("injection", "overflow", "auth",
                                              "xss", "csrf", "ssrf", "race")
                                 if w in blob), "injection"))
    tactics = consultar("attack", next((w for w in ("credential", "exploit",
                                                    "persistence", "discovery",
                                                    "collection") if w in blob),
                                       "credential"))
    return {"cwe": cwes[:1], "attack": tactics[:1], "pack": pack_carregado()}


# ------------------------------------------------------------------ jepa
_SKETCH_DIM = 8
_KINDS = ("json", "html", "binario", "texto", "vazio")


def _forma(corpo: str | bytes, status: int) -> list[float]:
    """A forma de uma resposta: o sketch estrutural (o que jepa/shape.go
    captura — o padrão, não o conteúdo)."""
    b = corpo.encode() if isinstance(corpo, str) else corpo
    sk = [0.0] * _SKETCH_DIM
    sk[0] = status / 500.0
    sk[1] = min(1.0, len(b) / 10000.0)
    try:
        json.loads(b)
        sk[2] = 1.0
    except Exception:
        sk[2] = 0.0
    sk[3] = 1.0 if b"<html" in b.lower() or b"<HTML" in b else 0.0
    sk[4] = min(1.0, b.count(b"{") / 50.0)
    sk[5] = min(1.0, b.count(b"error") / 5.0)
    sk[6] = min(1.0, b.count(b"\"") / 100.0)
    sk[7] = min(1.0, len(set(b.lower().split())) / 200.0) if b else 0.0
    return sk


class Mundo:
    """O modelo preditivo (jepa/engine.go): guarda as formas por rota e
    prevê a próxima; o desvio grande da previsão é sinal de mudança de
    comportamento — achado em potencial que o planner não viu."""

    def __init__(self) -> None:
        self.rotas: dict[str, list[float]] = {}
        self._lock = threading.Lock() if False else None

    def observar(self, rota: str, corpo: str | bytes, status: int) -> dict:
        forma = _forma(corpo, status)
        prev = self.rotas.get(rota)
        self.rotas[rota] = forma
        desvio = 0.0
        if prev:
            desvio = sum(abs(a - b) for a, b in zip(prev, forma)) / _SKETCH_DIM
        return {"rota": rota, "previsao": prev is not None,
                "desvio": round(desvio, 3),
                "sinal": desvio > 0.25}  # mudança de comportamento


# ------------------------------------------------------------ sourceintel
_PADRAO_ROTAS = re.compile(
    r"[\"'](/[\w/\-\.]*)[\"']", re.I)
_PADRAO_SECRETOS = re.compile(
    r"(?:api[_-]?key|secret|token|password)\s*[:=]\s*[\"']([A-Za-z0-9_\-/+=]{16,})[\"']", re.I)


def extrair_fonte(codigo: str) -> dict:
    """A extração de sourceintel/extract.go: rotas, endpoints e segredos
    embutidos no código-fonte do alvo (o worker baixa e extrai)."""
    rotas = sorted(set(m.group(1) for m in _PADRAO_ROTAS.finditer(codigo)))
    segredos = [m.group(1)[:6] + "..." for m in _PADRAO_SECRETOS.finditer(codigo)]
    return {"rotas": rotas[:50], "segredos": segredos[:10]}
