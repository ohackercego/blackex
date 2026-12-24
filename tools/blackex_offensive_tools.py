"""Ferramentas ofensivas do Blackex no registry.

Recon ativo (DNS + portas + HTTP com evidencia), HTTP probe bruto e port
scan — todas com gate local (escopo) ANTES de tocar a rede e egresso
mediado. A sandbox tambem passa pelo gate (host no comando e checado).
"""
from __future__ import annotations

import json

from tools.registry import registry


def blackex_recon_tool(args: dict) -> str:
    from blackex_decepticon.ofensivo import blackex_recon
    return blackex_recon(args.get("alvo", ""), args.get("portas", ""))


def blackex_http_probe_tool(args: dict) -> str:
    from blackex_decepticon.ofensivo import blackex_http_probe
    return blackex_http_probe(args.get("metodo", "GET"), args.get("url", ""),
                              args.get("body", ""), args.get("headers", "{}"))


def blackex_port_scan_tool(args: dict) -> str:
    from blackex_decepticon.ofensivo import blackex_port_scan
    return blackex_port_scan(args.get("alvo", ""), args.get("portas", ""))


SCHEMA = {
    "blackex_recon": {
        "description": "Recon ativo: DNS (A/AAAA/MX/NS/TXT), portas TCP comuns e fingerprint HTTP, com cada troca capturada como evidencia. Gate RoE antes de tocar a rede; fail-closed.",
        "parameters": {"type": "object", "properties": {
            "alvo": {"type": "string"},
            "portas": {"type": "string", "description": "opcional: numeros separados por virgula"}},
            "required": ["alvo"]}},
    "blackex_http_probe": {
        "description": "Request HTTP bruta (GET/POST/PUT/DELETE/PATCH/HEAD/OPTIONS) com corpo e headers customizados, capturada como evidencia (hash + blobs). A primitiva de exploracao manual.",
        "parameters": {"type": "object", "properties": {
            "metodo": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"]},
            "url": {"type": "string"}, "body": {"type": "string"},
            "headers": {"type": "string", "description": "JSON de headers"}},
            "required": ["url"]}},
    "blackex_port_scan": {
        "description": "TCP connect scan em portas escolhidas (com concorrencia limitada pelo egresso). Gate RoE antes.",
        "parameters": {"type": "object", "properties": {
            "alvo": {"type": "string"},
            "portas": {"type": "string"}},
            "required": ["alvo"]}},
}

for _nome, _esq in SCHEMA.items():
    registry.register(
        name=_nome, toolset="blackex",
        schema={"name": _nome, **_esq},
        handler={"blackex_recon": blackex_recon_tool,
                 "blackex_http_probe": blackex_http_probe_tool,
                 "blackex_port_scan": blackex_port_scan_tool}[_nome])
