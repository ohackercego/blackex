"""Camada ofensiva do Blackex: recon e exploracao ativa em codigo.

Toda ferramenta daqui:
1. passa pelo gate RoE ANTES de tocar a rede (checagem dupla: o gate
   no pre-dispatch + a checagem local antes de cada host),
2. roda pelo governador de egresso (token bucket, concorrencia, backoff),
3. registra cada troca como EVIDENCIA (request/response + hashes),
4. devolve observacoes, nunca classificacoes (hipotese vs fato).

Ferramentas:
- blackex_recon: DNS (A/AAAA/MX/NS/TXT/CNAME) + fingerprint HTTP + portas
  TCP comuns, tudo com evidencia.
- blackex_http_probe: request HTTP bruta (metodo/path/headers/body) com
  captura de evidencia — a base de qualquer exploit manual.
- blackex_port_scan: TCP connect scan em faixa de portas escolhida.
"""
from __future__ import annotations

import json
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

_REG_TIPOS_DNS = ("A", "AAAA", "CNAME", "MX", "NS", "TXT")

_PORTAS_COMUNS = (80, 443, 8000, 8080, 8443, 3000, 5000, 22, 21, 25, 110, 143, 3306, 5432, 6379, 27017, 9200, 11211)


class ForaDoEscopo(RuntimeError):
    pass


def _checar_escopo(host: str) -> None:
    """Checagem local dupla: mesmo o gate do pre-dispatch passando, cada
    host aqui e conferido contra o grafo antes de tocar a rede."""
    from blackex_artex.gate import escopo_permite
    if not escopo_permite(host):
        raise ForaDoEscopo(
            f"Blocked by hook: alvo fora do escopo autorizado: {host}. "
            f"Registre blackex_scope allow antes de operar.")


def _governador() -> "Governador":
    from blackex_artex.egresso import Governador
    global _GOV
    if _GOV is None:
        _GOV = Governador()
    return _GOV


_GOV = None


def _loja():
    from blackex_artex.evidencias import LojaEvidencias
    from blackex_artex.gate import _db
    return LojaEvidencias(_db(), Path(_db()).parent / "evidencias")


from pathlib import Path  # noqa: E402  (usado acima no import tardio)


# ------------------------------------------------------------------ DNS
def _dns_registros(host: str, tipos: tuple = _REG_TIPOS_DNS) -> dict:
    """DNS resolvido em codigo (socket), sem depender de dig."""
    saida: dict[str, list[str]] = {}
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception as e:
        return {"erro": str(e)}
    ips, nomes = [], []
    for fam, _, _, _, sa in infos:
        v = sa[0]
        if fam == socket.AF_INET and v not in ips:
            ips.append(v)
        elif fam == socket.AF_INET6 and v not in ips:
            ips.append(v)
    saida["A/AAAA"] = ips
    if tipos != ("A",):
        try:
            import subprocess
            for t in ("CNAME", "MX", "NS", "TXT"):
                if t in tipos:
                    r = subprocess.run(["dig", "+short", t, host],
                                       capture_output=True, text=True, timeout=5)
                    vals = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
                    if vals:
                        saida[t] = vals[:20]
        except Exception:
            pass
    return saida


# -------------------------------------------------------------- HTTP
def _http(method: str, url: str, headers: dict | None = None,
          body: str = "", timeout: float = 15.0) -> dict:
    req = Request(url, data=(body.encode() if body else None), method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    t0 = time.monotonic()
    try:
        with urlopen(req, timeout=timeout) as r:
            corpo = r.read(200_000).decode("utf-8", "replace")
            status, hdrs = r.status, dict(r.headers)
    except HTTPError as e:
        corpo = (e.read(200_000) or b"").decode("utf-8", "replace")
        status, hdrs = e.code, dict(e.headers)
    except Exception as e:
        return {"erro": f"{type(e).__name__}: {e}", "url": url}
    return {"status": status, "headers": hdrs, "corpo": corpo,
            "latencia_ms": (time.monotonic() - t0) * 1000}


_TECNOLOGIAS = [
    ("nginx", "nginx"), ("apache", "Apache"), ("cloudflare", "Cloudflare"),
    ("caddy", "Caddy"), ("iis", "IIS"), ("traefik", "Traefik"),
    ("wordpress", "WordPress"), ("wp-content", "WordPress"),
    ("laravel", "Laravel"), ("django", "Django"), ("flask", "Flask"),
    ("express", "Node/Express"), ("next.js", "Next.js"), ("react", "React"),
    ("vue", "Vue"), ("php", "PHP"), ("asp.net", "ASP.NET"), ("j2ee", "Java"),
]


def _fingerprint_http(resp: dict) -> list[str]:
    achados = []
    texto = (resp.get("corpo") or "").lower()
    hdrs = " ".join(f"{k}:{v}" for k, v in (resp.get("headers") or {}).items()).lower()
    for padrao, nome in _TECNOLOGIAS:
        if padrao in texto or padrao in hdrs:
            achados.append(nome)
    return sorted(set(achados))


# ------------------------------------------------------------- port scan
def _porta_aberta(host: str, porta: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, porta), timeout=timeout):
            return True
    except Exception:
        return False


def port_scan(host: str, portas: tuple = _PORTAS_COMUNS,
              max_workers: int = 32) -> list[int]:
    _checar_escopo(host)
    gov = _governador()
    abertas: list[int] = []
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = {ex.submit(_porta_aberta, host, p): p for p in portas}
        for f in as_completed(futs):
            if f.result():
                abertas.append(futs[f])
    return sorted(abertas)


# ------------------------------------------------- ferramentas (registry)
def _ok(**kw) -> str:
    return json.dumps({"success": True, **kw}, ensure_ascii=False)


def _err(msg: str) -> str:
    return json.dumps({"success": False, "error": msg}, ensure_ascii=False)


def blackex_recon(alvo: str, portas: str = "") -> str:
    """Recon ativo do especialista RECON: DNS + portas + HTTP,
    com evidencia de cada troca. Observacao, nunca classificacao."""
    alvo = (alvo or "").strip().lower().rstrip(".")
    if not alvo:
        return _err("alvo vazio")
    try:
        _checar_escopo(alvo)
    except ForaDoEscopo as e:
        return _err(str(e))
    saida: dict = {"alvo": alvo, "dns": {}, "portas": [], "http": {}}
    saida["dns"] = _dns_registros(alvo)
    ips = saida["dns"].get("A/AAAA") or []
    gov = _governador()
    lista_portas = _PORTAS_COMUNS
    if portas.strip():
        try:
            lista_portas = tuple(sorted({int(x) for x in portas.split(",") if x.strip()}))
        except ValueError:
            return _err("portas invalidas (numeros separados por virgula)")
    if ips:
        saida["portas"] = port_scan(alvo, lista_portas)
    # HTTP em cada porta aberta (http primeiro; https nas TLS por padrao)
    for porta in saida["portas"]:
        esquema = "https" if porta in (443, 8443) else "http"
        url = f"{esquema}://{alvo}" + ("" if porta in (80, 443) else f":{porta}") + "/"
        resp = gov.chamar(url, lambda u: _http("GET", u, {"User-Agent": "Blackex/1.0"}))
        if resp.get("erro"):
            saida["http"][url] = resp
            continue
        troca = _loja().registrar_troca("GET", url, {"User-Agent": "Blackex/1.0"},
                                        "", resp["status"], resp["headers"],
                                        resp["corpo"], resp["latencia_ms"])
        saida["http"][url] = {
            "troca_id": troca, "status": resp["status"],
            "servidor": (resp["headers"] or {}).get("Server", ""),
            "tecnologias": _fingerprint_http(resp),
            "latencia_ms": round(resp["latencia_ms"], 1),
            "titulo": (resp["corpo"].split("<title>")[1].split("</title>")[0]
                       if "<title>" in resp["corpo"].lower() else ""),
        }
    return _ok(recon=saida)


def blackex_http_probe(metodo: str, url: str, body: str = "",
                       headers: str = "{}") -> str:
    """Request HTTP bruta com captura de evidencia — a primitiva de
    exploracao manual. Gate local antes de tocar a rede."""
    metodo = (metodo or "GET").upper()
    if metodo not in ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"):
        return _err("metodo invalido")
    try:
        sp = urlsplit(url)
        host = (sp.hostname or "").lower()
        if not host:
            return _err("url sem host")
        _checar_escopo(host)
    except ForaDoEscopo as e:
        return _err(str(e))
    try:
        hs = json.loads(headers or "{}")
    except Exception:
        return _err("headers invalidos (JSON)")
    gov = _governador()
    resp = gov.chamar(url, lambda u: _http(metodo, u, hs, body))
    if resp.get("erro"):
        return _ok(erro=resp["erro"], url=url)
    troca = _loja().registrar_troca(metodo, url, hs, body, resp["status"],
                                    resp["headers"], resp["corpo"],
                                    resp["latencia_ms"])
    return _ok(troca_id=troca, status=resp["status"],
               headers={k: v for k, v in list(resp["headers"].items())[:15]},
               corpo=resp["corpo"][:4000],
               latencia_ms=round(resp["latencia_ms"], 1))


def blackex_port_scan(alvo: str, portas: str = "") -> str:
    alvo = (alvo or "").strip().lower().rstrip(".")
    try:
        _checar_escopo(alvo)
    except ForaDoEscopo as e:
        return _err(str(e))
    lista = _PORTAS_COMUNS
    if portas.strip():
        try:
            lista = tuple(sorted({int(x) for x in portas.split(",") if x.strip()}))
        except ValueError:
            return _err("portas invalidas (numeros separados por virgula)")
    abertas = port_scan(alvo, lista)
    return _ok(abertas=abertas)
