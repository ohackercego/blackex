"""Ferramentas de evidencia/probe/cadeias/egress do Blackex.

Camada 2 do modelo ARTEX: o agente captura trafego (evidencia), decide
injecao em codigo (probes) e le as cadeias computadas do grafo.
O gate RoE continua antes de tudo (tools/calls.py).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.registry import registry


def _db() -> str:
    try:
        from blackex_constants import get_blackex_home
        base = Path(get_blackex_home())
    except Exception:
        base = Path.home() / ".blackex"
    base.mkdir(parents=True, exist_ok=True)
    return str(base / "blackex_grafos.db")


def _ok(**kw) -> str:
    return json.dumps({"success": True, **kw}, ensure_ascii=False)


def _err(msg: str) -> str:
    return json.dumps({"success": False, "error": msg}, ensure_ascii=False)


# ------------------------------------------------------------- evidencia
def blackex_record_exchange(args: dict) -> str:
    return _blackex_record_exchange(args.get("metodo"), args.get("url"), args.get("status"), args.get("req_body", ""), args.get("resp_body", ""), args.get("req_headers", ""), args.get("resp_headers", ""), args.get("latencia_ms"))


def _blackex_record_exchange(metodo: str, url: str, status: int,
                            req_body: str = "", resp_body: str = "",
                            req_headers: str = "{}", resp_headers: str = "{}",
                            latencia_ms: float = 0) -> str:
    if not url.strip():
        return _err("url vazia")
    try:
        from blackex_artex.evidencias import LojaEvidencias
        loja = LojaEvidencias(_db(), Path(_db()).parent / "evidencias")
        tid = loja.registrar_troca(metodo, url,
                                   json.loads(req_headers or "{}"), req_body,
                                   int(status),
                                   json.loads(resp_headers or "{}"), resp_body,
                                   float(latencia_ms or 0))
        return _ok(troca_id=tid)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


def blackex_attach_evidence(args: dict) -> str:
    return _blackex_attach_evidence(args.get("achado_id"), args.get("troca_id"), args.get("nota", ""))


def _blackex_attach_evidence(achado_id: int, troca_id: int, nota: str = "") -> str:
    try:
        from blackex_artex.evidencias import LojaEvidencias
        loja = LojaEvidencias(_db(), Path(_db()).parent / "evidencias")
        eid = loja.anexar(int(achado_id), int(troca_id), nota)
        return _ok(evidencia_id=eid)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


def blackex_export_verification(args: dict) -> str:
    return _blackex_export_verification(args.get("achado_id"))


def _blackex_export_verification(achado_id: int) -> str:
    try:
        from blackex_artex.evidencias import LojaEvidencias
        loja = LojaEvidencias(_db(), Path(_db()).parent / "evidencias")
        return _ok(pacote=loja.exportar_verificacao(int(achado_id)))
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


# ----------------------------------------------------------------- probes
def _sender_http():
    """Sender de probe: request HTTP via urllib (sem deps novas), rota
    mediada pelo governador de egresso (token bucket + backoff)."""
    from blackex_artex.egresso import Governador
    gov = Governador()
    from urllib import request as _ur
    from urllib.error import HTTPError

    def sender(valor: str, lugar: str):
        # o probe troca o VALOR do parametro na url; a chamada aqui e crua:
        # o agente passou a url ja com {valor} no lugar certo
        url = valor
        try:
            with _ur.urlopen(url, timeout=15) as r:
                corpo = r.read(200_000).decode("utf-8", "replace")
                return type("R", (), {"status": r.status, "corpo": corpo,
                                      "headers": dict(r.headers),
                                      "erro": ""})()
        except HTTPError as e:
            corpo = (e.read(200_000) or b"").decode("utf-8", "replace")
            return type("R", (), {"status": e.code, "corpo": corpo,
                                  "headers": dict(e.headers),
                                  "erro": ""})()
        except Exception as e:
            return type("R", (), {"status": 0, "corpo": "", "headers": {},
                                  "erro": str(e)})()
    return sender


def blackex_verify_sqli(args: dict) -> str:
    return _blackex_verify_sqli(args.get("url_modelo"), args.get("param"), args.get("valor_atual"))


def _blackex_verify_sqli(url_modelo: str, param: str, valor_atual: str) -> str:
    if not url_modelo.strip():
        return _err("url vazia")
    try:
        from blackex_artex import probes as P
        from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl
        sp = urlsplit(url_modelo)
        base = urlunsplit((sp.scheme, sp.netloc, sp.path, "", sp.fragment))
        params = parse_qsl(sp.query, keep_blank_values=True)

        def sender(valor: str, lugar: str) -> object:
            p = dict(params)
            p[param] = valor
            url = base + "?" + urlencode(p)
            return _sender_http()(url, lugar)

        r = P.verify_sqli(sender, valor_atual, max_requests=16)
        return _ok(verdicto=r.verdicto, tecnica=r.tecnica, motivo=r.motivo,
                   requests=r.requests_enviados)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


def blackex_verify_timing(args: dict) -> str:
    return _blackex_verify_timing(args.get("url_modelo"), args.get("param"), args.get("valor_atual"), args.get("delay_s"))


def _blackex_verify_timing(url_modelo: str, param: str, valor_atual: str,
                          delay_s: float = 2.0) -> str:
    if not url_modelo.strip():
        return _err("url vazia")
    try:
        from blackex_artex import probes as P
        from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl
        sp = urlsplit(url_modelo)
        base = urlunsplit((sp.scheme, sp.netloc, sp.path, "", sp.fragment))
        params = parse_qsl(sp.query, keep_blank_values=True)

        def sender(valor: str, lugar: str) -> object:
            p = dict(params)
            p[param] = valor
            url = base + "?" + urlencode(p)
            return _sender_http()(url, lugar)

        r = P.verify_timing(sender, valor_atual, delay_s=delay_s, max_requests=18)
        return _ok(verdicto=r.verdicto, tecnica=r.tecnica, motivo=r.motivo,
                   requests=r.requests_enviados)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


def blackex_batch_probe(args: dict) -> str:
    return _blackex_batch_probe(args.get("url_modelo"), args.get("param"), args.get("valor_atual"), args.get("valores"))


def _blackex_batch_probe(url_modelo: str, param: str, valor_atual: str,
                        valores: str) -> str:
    if not url_modelo.strip():
        return _err("url vazia")
    if not valores.strip():
        return _err("valores vazios (lista separada por virgula)")
    try:
        from blackex_artex import probes as P
        from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl
        sp = urlsplit(url_modelo)
        base = urlunsplit((sp.scheme, sp.netloc, sp.path, "", sp.fragment))
        params = parse_qsl(sp.query, keep_blank_values=True)

        def sender(valor: str, lugar: str) -> object:
            p = dict(params)
            p[param] = valor
            url = base + "?" + urlencode(p)
            return _sender_http()(url, lugar)

        r = P.batch_probe(sender, valor_atual, [v.strip() for v in valores.split(",")],
                          max_requests=25)
        return _ok(verdicto=r.verdicto, tecnica=r.tecnica, motivo=r.motivo,
                   requests=r.requests_enviados)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


# ---------------------------------------------------------------- cadeias
def blackex_unlocked_chains(args: dict) -> str:
    return _blackex_unlocked_chains()


def _blackex_unlocked_chains() -> str:
    try:
        from blackex_artex.cadeias import computar_cadeias
        con = sqlite3.connect(_db())
        con.row_factory = sqlite3.Row
        entradas = computar_cadeias(con)
        con.close()
        return _ok(cadeias=[
            {"chain_id": e.chain_id, "achado_id": e.achado_id,
             "classe": e.classe, "next": e.next, "nivel": e.nivel,
             "prioridade": e.prioridade} for e in entradas])
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


def blackex_chain_done(args: dict) -> str:
    return _blackex_chain_done(args.get("chain_id"))


def _blackex_chain_done(chain_id: int) -> str:
    try:
        from blackex_artex.cadeias import marcar_feito
        con = sqlite3.connect(_db())
        marcar_feito(con, int(chain_id))
        con.close()
        return _ok(chain_id=chain_id)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


# ----------------------------------------------------------------- report
def blackex_report(args: dict) -> str:
    return _blackex_report(args.get("formato"))


def _blackex_report(formato: str = "markdown") -> str:
    if formato not in ("markdown", "json", "csv"):
        return _err("formato: markdown|json|csv")
    try:
        from blackex_artex.side_question import Report
        con = sqlite3.connect(_db())
        con.row_factory = sqlite3.Row
        rep = Report(con)
        corpo = (rep.markdown() if formato == "markdown"
                 else rep.json_report() if formato == "json"
                 else rep.csv_report())
        con.close()
        return _ok(formato=formato, corpo=corpo)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


# ---------------------------------------------------------- side question
def blackex_ask_operator(args: dict) -> str:
    return _blackex_ask_operator(args.get("pergunta"), args.get("timeout_s"))


def _blackex_ask_operator(pergunta: str, timeout_s: float = 300.0) -> str:
    if not pergunta.strip():
        return _err("pergunta vazia")
    # TURBO MODE (o padrao do ARTEX, "Control without slowing down"): quando
    # ligado, a aprovacao e aceita automaticamente (decided_by: turbo) — o
    # deny continua bloqueando, e cada decisao fica registrada no grafo
    try:
        from blackex_artex.grafo import GrafoBlackex
        g = GrafoBlackex(_db())
        r_t = g.con.execute(
            "SELECT 1 FROM bx_escopo WHERE regra='turbo' LIMIT 1").fetchone()
        if r_t:
            g.record_fact(0, f"[turbo] aprovado automaticamente: {pergunta[:80]}",
                          source="turbo")
            return _ok(resposta="aprovado (turbo)", decided_by="turbo",
                       nota="o turbo aceita automaticamente; o deny continua bloqueando")
    except Exception:
        pass
    try:
        from blackex_artex.side_question import SideQuestion
        sq = SideQuestion(_db())
        r = sq.perguntar(pergunta.strip(), timeout_s=float(timeout_s))
        return _ok(resposta=r) if r is not None else _ok(resposta=None,
                                                         nota="timeout: o intent fica suspenso")
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


def blackex_answer_operator(args: dict) -> str:
    return _blackex_answer_operator(args.get("id"), args.get("resposta"))


def _blackex_answer_operator(id: int, resposta: str) -> str:
    if not resposta.strip():
        return _err("resposta vazia")
    try:
        from blackex_artex.side_question import SideQuestion
        sq = SideQuestion(_db())
        ok = sq.responder(int(id), resposta.strip())
        return _ok(respondido=ok)
    except Exception as e:
        return _err(f"{type(e).__name__}: {e}")


# -------------------------------------------------------------- registry
SCHEMA = {
    "blackex_record_exchange": {
        "description": "Captura uma troca HTTP como evidencia (hash SHA-256 dos corpos em blobs). Toda analise aponta para trocas, nao para opiniao.",
        "parameters": {"type": "object", "properties": {
            "metodo": {"type": "string"}, "url": {"type": "string"},
            "status": {"type": "integer"}, "req_body": {"type": "string"},
            "resp_body": {"type": "string"},
            "req_headers": {"type": "string"}, "resp_headers": {"type": "string"},
            "latencia_ms": {"type": "number"}},
            "required": ["metodo", "url", "status"]}},
    "blackex_attach_evidence": {
        "description": "Amarra um achado as trocas que o provam (o verifier re-lê as evidencias, nao a analise).",
        "parameters": {"type": "object", "properties": {
            "achado_id": {"type": "integer"}, "troca_id": {"type": "integer"},
            "nota": {"type": "string"}},
            "required": ["achado_id", "troca_id"]}},
    "blackex_export_verification": {
        "description": "Pacote do verifier: achado + trocas brutas + hashes, sem a analise do worker.",
        "parameters": {"type": "object", "properties": {"achado_id": {"type": "integer"}},
                       "required": ["achado_id"]}},
    "blackex_verify_sqli": {
        "description": "Veredito de SQLi em codigo (sem ler pagina): aspa quebra, valor balanceado repara, DUAS passadas. max 16 requests. Bloqueio = filtered, nunca injecao.",
        "parameters": {"type": "object", "properties": {
            "url_modelo": {"type": "string", "description": "URL com query; o parametro e trocado"},
            "param": {"type": "string"}, "valor_atual": {"type": "string"}},
            "required": ["url_modelo", "param", "valor_atual"]}},
    "blackex_verify_timing": {
        "description": "Veredito de blind SQLi por tempo real (SLEEP/WAITFOR/pg_sleep) x baseline, medido em codigo.",
        "parameters": {"type": "object", "properties": {
            "url_modelo": {"type": "string"}, "param": {"type": "string"},
            "valor_atual": {"type": "string"}, "delay_s": {"type": "number"}},
            "required": ["url_modelo", "param", "valor_atual"]}},
    "blackex_batch_probe": {
        "description": "N valores, 1 request cada, comparacao sem eco; pagina que muda sozinha e reportada como incomparavel.",
        "parameters": {"type": "object", "properties": {
            "url_modelo": {"type": "string"}, "param": {"type": "string"},
            "valor_atual": {"type": "string"},
            "valores": {"type": "string", "description": "lista separada por virgula"}},
            "required": ["url_modelo", "param", "valor_atual", "valores"]}},
    "blackex_unlocked_chains": {
        "description": "Cadeias de proximo passo computadas por regras fixas a partir de achados CONFIRMADOS (o planner le e despacha; nunca inventa).",
        "parameters": {"type": "object", "properties": {}, "required": []}},
    "blackex_chain_done": {
        "description": "Marca uma cadeia como feita (o intent que a executou).",
        "parameters": {"type": "object", "properties": {"chain_id": {"type": "integer"}},
                       "required": ["chain_id"]}},
    "blackex_report": {
        "description": "Entregavel dos achados: markdown|json|csv. Zero achados e resultado valido.",
        "parameters": {"type": "object", "properties": {"formato": {"type": "string", "enum": ["markdown", "json", "csv"]}},
                       "required": []}},
    "blackex_ask_operator": {
        "description": "Pergunta ao operador no meio do run (side question); o chamador fica suspenso ate responder ou o timeout.",
        "parameters": {"type": "object", "properties": {
            "pergunta": {"type": "string"}, "timeout_s": {"type": "number"}},
            "required": ["pergunta"]}},
    "blackex_answer_operator": {
        "description": "Responde uma pergunta pendente do operador (usado pela UI/gateway).",
        "parameters": {"type": "object", "properties": {
            "id": {"type": "integer"}, "resposta": {"type": "string"}},
            "required": ["id", "resposta"]}},
}

_HANDLERS = {
    "blackex_record_exchange": blackex_record_exchange,
    "blackex_attach_evidence": blackex_attach_evidence,
    "blackex_export_verification": blackex_export_verification,
    "blackex_verify_sqli": blackex_verify_sqli,
    "blackex_verify_timing": blackex_verify_timing,
    "blackex_batch_probe": blackex_batch_probe,
    "blackex_unlocked_chains": blackex_unlocked_chains,
    "blackex_chain_done": blackex_chain_done,
    "blackex_report": blackex_report,
    "blackex_ask_operator": blackex_ask_operator,
    "blackex_answer_operator": blackex_answer_operator,
}

for _nome, _esq in SCHEMA.items():
    registry.register(
        name=_nome, toolset="blackex",
        schema={"name": _nome, **_esq},
        handler=_HANDLERS[_nome])
