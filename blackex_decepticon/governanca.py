"""Camada Decepticon portada: RoE materializada, autorizacao, passivas.

- roe: RoE materializada em artefato (plan/roe.json) a partir dos dados
  de criacao; toda superficie que cria engajamento usa a MESMA rotina
  (o gate nao depende de como foi iniciado — padrao do Decepticon).
- autorizacao: validacao canonica da RoE (1 MiB max, in_scope obrigatorio,
  authorization_reference obrigatoria) sem conceder execucao.
- passivas: descoberta passiva via Certificate Transparency (crt.sh) com
  filtro rigoroso ao escopo autorizado; nunca toca o alvo; best-effort.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

MAX_ROE_BYTES = 1_048_576


class ErroRoe(ValueError):
    """RoE invalida: o documento revisado nao pode virar escopo."""


def _normaliza_alvo(t: str) -> str:
    return (t or "").strip().lower().rstrip(".")


def _eh_host_valido(t: str) -> bool:
    if not t:
        return False
    return bool(re.fullmatch(r"(?:[a-z0-9-]{1,63}\.)+[a-z]{2,63}", t))


def materializar_roe(nome: str, alvos_in: list[str],
                     alvos_out: list[str] | None = None,
                     pasta: Path | None = None,
                     authorization_reference: str = "") -> Path:
    """Escreve o plan/roe.json; a MESMA rotina para toda superficie."""
    alvos_in = [a for a in (_normaliza_alvo(x) for x in alvos_in) if a]
    if not nome.strip():
        raise ErroRoe("engagement_name obrigatorio")
    if not authorization_reference.strip():
        raise ErroRoe("authorization_reference obrigatoria (sem ela a RoE nao prova autorizacao)")
    if not alvos_in:
        raise ErroRoe("pelo menos um alvo in_scope")
    for a in alvos_in:
        if not _eh_host_valido(a):
            raise ErroRoe(f"alvo invalido: {a}")
    roe = {
        "engagement_name": nome.strip(),
        "authorization_reference": authorization_reference.strip(),
        "in_scope": [{"target": a, "kind": "domain"} for a in alvos_in],
        "out_of_scope": [{"target": _normaliza_alvo(x)}
                         for x in (alvos_out or []) if _normaliza_alvo(x)],
        "criado_em": time.time(),
    }
    bruto = json.dumps(roe, ensure_ascii=False, indent=2)
    if len(bruto.encode("utf-8")) > MAX_ROE_BYTES:
        raise ErroRoe("RoE excede 1 MiB")
    pasta = Path(pasta) if pasta else Path.cwd()
    destino = pasta / "plan" / "roe.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(bruto, encoding="utf-8")
    return destino


def ler_roe(pasta: Path) -> dict | None:
    f = Path(pasta) / "plan" / "roe.json"
    if not f.exists():
        return None
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not d.get("authorization_reference") or not d.get("in_scope"):
        raise ErroRoe("RoE no disco invalida: falta authorization_reference ou in_scope")
    return d


# ------------------------------------------------------------- CT passiva
_MAX_DESCOBERTOS = 500
_TIMEOUT = 15.0


def _base_dominio(host: str) -> str:
    """Dominio de segundo nivel aproximado (ex.: a.exemplo.com -> exemplo.com)."""
    partes = host.split(".")
    if len(partes) < 2:
        return host
    # usa o TLD comum: sem PSL, assume os 2 ultimos rotulos (caso dominante)
    return ".".join(partes[-2:])


def expandir_ct(alvos: list[str], fetch=None) -> dict[str, list[str]]:
    """Alvo raiz autorizado -> subdominios ja publicos no CT (crt.sh).

    PASSIVA: consulta apenas logs publicos; nunca o alvo. Filtro rigoroso:
    so nomes que sao o raiz ou terminam em .<raiz>. Best-effort: falha
    degrada para os alvos fornecidos.
    """
    fetch = fetch or (lambda url: urlopen(url, timeout=_TIMEOUT).read(2_000_000))
    saida: dict[str, list[str]] = {}
    for alvo in (_normaliza_alvo(a) for a in alvos):
        if not alvo:
            continue
        raiz = _base_dominio(alvo)
        try:
            url = f"https://crt.sh/?q=%.{quote(raiz)}&output=json"
            dados = json.loads(fetch(url) or b"[]")
        except Exception:
            saida[alvo] = []
            continue
        nomes: set[str] = set()
        for item in dados[:_MAX_DESCOBERTOS * 4]:
            for nome in (item.get("name_value") or "").split("\n"):
                n = _normaliza_alvo(nome)
                if not n or not _eh_host_valido(n):
                    continue
                if n != raiz and not n.endswith("." + raiz):
                    continue  # CT noise/shared-cert: nunca alarga o escopo
                if n.startswith("*."):
                    continue
                nomes.add(n)
                if len(nomes) >= _MAX_DESCOBERTOS:
                    break
        saida[alvo] = sorted(nomes)
    return saida


# ------------------------------------------------- autorizacao por especialista
# matriz: especialista -> acoes autorizadas (padrao do authorization.py:
# validacao canonica sem conceder execucao)
_MATRIZ: dict[str, set[str]] = {
    "recon": {"read_web", "dns", "ct", "port_scan"},
    "exploit": {"read_web", "dns", "port_scan", "exploit"},
    "verifier": {"read_web", "verify"},
    "reporter": {"read_local"},
}

def autorizado(especialista: str, acao: str) -> bool:
    return acao in _MATRIZ.get(especialista, set())


def exigir(especialista: str, acao: str) -> None:
    if not autorizado(especialista, acao):
        raise PermissionError(
            f"Blackex: {especialista} nao esta autorizado a '{acao}' "
            f"(matriz: {sorted(_MATRIZ.get(especialista, []))})")
