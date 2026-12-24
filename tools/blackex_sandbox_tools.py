"""Ferramentas de sandbox e governanca do Blackex (camada Decepticon).

- blackex_sbx_exec: executa comando NA SANDBOX (daemon HTTP, workspace
  isolado) — o agente nunca roda bash no processo principal (padrao
  Decepticon: o sandbox tem no docker socket, sem acesso ao grafo).
- blackex_roe_create: materializa a RoE (plan/roe.json) — a MESMA rotina
  para toda superficie; authorization_reference obrigatoria.
- blackex_roe_read: le a RoE materializada (validacao canonica).
- blackex_ct_expand: descoberta passiva via Certificate Transparency
  (crt.sh), filtrada ao escopo autorizado; nunca toca o alvo.
- blackex_authorized: consulta a matriz autorizacao x especialista.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from tools.registry import registry


def _home() -> Path:
    try:
        from blackex_constants import get_blackex_home
        return Path(get_blackex_home())
    except Exception:
        return Path.home() / ".blackex"


def _ok(**kw) -> str:
    return json.dumps({"success": True, **kw}, ensure_ascii=False)


def _err(msg: str) -> str:
    return json.dumps({"success": False, "error": msg}, ensure_ascii=False)


# ---------------------------------------------------------------- sandbox
_DAEMON = None
_PORTA = 0


def _daemon():
    global _DAEMON, _PORTA
    if _DAEMON is None:
        from blackex_decepticon.sandbox import SandboxDaemon
        ws = _home() / "sandbox_workspace"
        _DAEMON = SandboxDaemon(ws)
        _PORTA = _DAEMON.iniciar()
    return _DAEMON, _PORTA


def blackex_sbx_exec(comando: str, timeout: int = 120) -> str:
    if not comando.strip():
        return _err("comando vazio")
    try:
        from blackex_decepticon.sandbox import cliente_exec
        _, porta = _daemon()
        r = cliente_exec(porta, comando, int(timeout))
        return _ok(**r)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


# --------------------------------------------------------------- roe
def blackex_roe_create(nome: str, alvos: str, authorization_reference: str,
                       fora_do_escopo: str = "") -> str:
    if not alvos.strip():
        return _err("alvos vazios (separados por virgula)")
    try:
        from blackex_decepticon.governanca import materializar_roe, expandir_ct
        pasta = _home() / "engajamentos" / nome.strip().replace("/", "-")
        lista = [a.strip() for a in alvos.split(",") if a.strip()]
        fora = [a.strip() for a in fora_do_escopo.split(",") if a.strip()]
        caminho = materializar_roe(nome, lista, fora, pasta=pasta,
                                   authorization_reference=authorization_reference)
        # descoberta passiva enriquece a lista so com o que ja e publico
        desc = expandir_ct(lista)
        return _ok(roe=str(caminho),
                   subdominios_ct={k: v[:20] for k, v in desc.items()})
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


def blackex_roe_read(nome: str) -> str:
    try:
        from blackex_decepticon.governanca import ler_roe
        roe = ler_roe(_home() / "engajamentos" / nome.strip().replace("/", "-"))
        if roe is None:
            return _err("RoE nao materializada")
        return _ok(roe=roe)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


# -------------------------------------------------------- passivas/matrix
def blackex_ct_expand(alvo: str) -> str:
    if not alvo.strip():
        return _err("alvo vazio")
    try:
        from blackex_decepticon.governanca import expandir_ct
        r = expandir_ct([a.strip() for a in alvo.split(",") if a.strip()])
        return _ok(descobertos=r)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


def blackex_authorized(especialista: str, acao: str) -> str:
    try:
        from blackex_decepticon.governanca import autorizado, _MATRIZ
        return _ok(autorizado=autorizado(especialista, acao),
                   matriz=sorted(_MATRIZ.get(especialista, [])))
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


SCHEMA = {
    "blackex_sbx_exec": {
        "description": "Executa comando NA SANDBOX (daemon HTTP, workspace isolado, PATH restrito, timeout duro, comandos destrutivos negados). O agente nunca tem shell direto.",
        "parameters": {"type": "object", "properties": {
            "comando": {"type": "string"}, "timeout": {"type": "integer"}},
            "required": ["comando"]}},
    "blackex_roe_create": {
        "description": "Materializa a RoE (plan/roe.json) pela MESMA rotina de qualquer superficie; authorization_reference obrigatoria; enriquece com subdominios publicos (CT, passivo).",
        "parameters": {"type": "object", "properties": {
            "nome": {"type": "string"}, "alvos": {"type": "string"},
            "authorization_reference": {"type": "string"},
            "fora_do_escopo": {"type": "string"}},
            "required": ["nome", "alvos", "authorization_reference"]}},
    "blackex_roe_read": {
        "description": "Le a RoE materializada (validacao canonica: sem reference ou in_scope, rejeita).",
        "parameters": {"type": "object", "properties": {"nome": {"type": "string"}},
                       "required": ["nome"]}},
    "blackex_ct_expand": {
        "description": "Subdominios publicos em Certificate Transparency (crt.sh) para o raiz autorizado; filtro rigoroso: so o raiz e .raiz; nunca toca o alvo.",
        "parameters": {"type": "object", "properties": {"alvo": {"type": "string"}},
                       "required": ["alvo"]}},
    "blackex_authorized": {
        "description": "Consulta a matriz de autorizacao especialista x acao (validacao canonica sem conceder execucao).",
        "parameters": {"type": "object", "properties": {
            "especialista": {"type": "string", "enum": ["recon", "exploit", "verifier", "reporter"]},
            "acao": {"type": "string"}},
            "required": ["especialista", "acao"]}},
}

_HANDLERS = {
    "blackex_sbx_exec": lambda a: blackex_sbx_exec(a.get("comando", ""),
                                                   a.get("timeout", 120)),
    "blackex_roe_create": lambda a: blackex_roe_create(a.get("nome", ""),
                                                       a.get("alvos", ""),
                                                       a.get("authorization_reference", ""),
                                                       a.get("fora_do_escopo", "")),
    "blackex_roe_read": lambda a: blackex_roe_read(a.get("nome", "")),
    "blackex_ct_expand": lambda a: blackex_ct_expand(a.get("alvo", "")),
    "blackex_authorized": lambda a: blackex_authorized(a.get("especialista", ""),
                                                       a.get("acao", "")),
}

for _nome, _esq in SCHEMA.items():
    registry.register(
        name=_nome, toolset="blackex",
        schema={"name": _nome, **_esq},
        handler=_HANDLERS[_nome])
