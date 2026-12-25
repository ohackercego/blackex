"""mcphttp (ARTEX mcphttp/) + o inbound do chatbridge: o cliente MCP sobre
HTTP (o servidor MCP do Blackex expõe as ferramentas) e a attribution de
URL/credencial de URL (o padrao url_credential.go: a credencial embutida na
URL é um achado, nunca um dado de login)."""
from __future__ import annotations

import json
import urllib.request
from urllib.parse import urlsplit, parse_qs


def mcp_listar(endpoint: str) -> list[dict]:
    """MCP tools/list sobre HTTP (mcphttp/client.go): o inventário de um
    servidor MCP externo (o que o alvo expõe via MCP é superfície)."""
    try:
        req = urllib.request.Request(
            endpoint, data=json.dumps({"jsonrpc": "2.0", "id": 1,
                                       "method": "tools/list"}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        r = json.loads(urllib.request.urlopen(req, timeout=10).read())
        return r.get("result", {}).get("tools", [])
    except Exception:
        return []


def mcp_chamar(endpoint: str, ferramenta: str, args: dict) -> dict:
    try:
        req = urllib.request.Request(
            endpoint, data=json.dumps({"jsonrpc": "2.0", "id": 2,
                                       "method": "tools/call",
                                       "params": {"name": ferramenta,
                                                  "arguments": args}}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        r = json.loads(urllib.request.urlopen(req, timeout=15).read())
        return {"ok": True, "resultado": r.get("result", {})}
    except Exception as e:
        return {"ok": False, "erro": f"{type(e).__name__}: {e}"}


def atribuir_url(url: str) -> dict:
    """url_credential.go: a credencial EMBUTIDA na URL (user:pass@host,
    token na query) é um ACHADO (credencial exposta), nunca um dado de
    login para usar — o worker registra e o relatório mostra."""
    sp = urlsplit(url)
    achados: list[str] = []
    if sp.username:
        achados.append(f"credencial na URL: usuario={sp.username}")
    q = parse_qs(sp.query)
    for chave in ("token", "api_key", "apikey", "access_token", "secret"):
        if chave in q:
            achados.append(f"segredo na query: {chave}={q[chave][0][:4]}...")
    return {"url": f"{sp.scheme}://{sp.netloc}", "achados": achados}
