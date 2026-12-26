"""Engajamento (ARTEX createTask + Engine.Run) no Blackex.

Toda ordem ofensiva do operador cria a ESTRUTURA COMPLETA:
- cobertura automatica do alvo (gate coverage),
- GOAL no grafo de exploracao (com o fato de origem = o pedido do operador),
- seed intent de recon na superfice,
- engine ligado: o loop fechado roda ate o goal ser PROVADO (nao para
  no recon; workers progridem recon -> analise -> exploracao -> prova),
- orcamento da tarefa (tokens/steps/tempo).

O goal so fecha com achado CONFIRMADO reproduzido nesta execucao —
o mesmo criterio de parada do ARTEX ("judge all goals met").
"""
from __future__ import annotations

import json
from pathlib import Path
import os
import sys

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


def blackex_start_engagement(args: dict) -> str:
    """Cria a estrutura meta COMPLETA e liga o engine (loop fechado)."""
    alvo = (args.get("alvo") or "").strip()
    objetivo = (args.get("objetivo") or "").strip()
    if not alvo:
        return _err("alvo obrigatorio (host ou URL)")
    if not objetivo:
        return _err("objetivo obrigatorio (o que o operador quer alcançar)")
    from blackex_artex.gate import auto_registrar_cobertura
    from blackex_artex.grafo import GrafoBlackex
    auto_registrar_cobertura(alvo)
    grafo = GrafoBlackex(_db())
    (gid,) = grafo.definir_goals([objetivo])
    # fact de origem: o pedido do operador (padrao createTaskWithContext)
    iid = grafo.add_intent(gid, f"explorar: {alvo} — {objetivo}")
    grafo.record_fact(iid, f"pedido do operador: {objetivo} @ {alvo}",
                      source="worker")
    # liga o engine (loop fechado; o goal so fecha com prova)
    from blackex_artex.engine import Engine, EngineConfig
    from blackex_artex.orcamento import BudgetLedger
    global _ENG
    # budget pelo env (padrao ARTEX, UNLIMITED) quando o chamador nao impoe
    if "tokens_max" not in args and "steps_max" not in args:
        from blackex_artex.paridade import budgets_from_env
        ledger = budgets_from_env()
    else:
        ledger = BudgetLedger(
            tokens_max=int(args.get("tokens_max", 2_000_000)),
            steps_max=int(args.get("steps_max", 800)),
            segundos_max=args.get("segundos_max", 3600.0))
    # MODO FUNDO em PROCESSO PERSISTENTE (o 'server de fundo' do ARTEX):
    # o loop fechado roda em um daemon desanexado — sobrevive ao fim do
    # chat; o grafo compartilhado (SQLite) e o canal de acompanhamento.
    import subprocess as _sp
    bin_py = str(Path(sys.executable)) if "sys" in dir() else sys.executable
    cmd = [bin_py, "-m", "blackex_artex.worker_daemon",
           str(gid), _db(),
           str(ledger.tokens_max), str(ledger.steps_max),
           str(ledger.segundos_max or 0), alvo]
    # o PYTHONPATH tem de apontar para a RAIZ DO PROJETO (onde mora o
    # blackex_artex), nao para o cwd do chat (que pode ser qualquer diretorio)
    from blackex_artex import _raiz_projeto
    _env = {**os.environ, "PYTHONPATH": _raiz_projeto()}
    _log = str(Path(_db()).with_name("engajamento.log"))
    pid = _sp.Popen(cmd, cwd=_raiz_projeto(), env=_env,
                    start_new_session=True,
                    stdout=open(_log, "ab"), stderr=_sp.STDOUT).pid
    Path(_db()).with_name("engajamento.pid").write_text(str(pid))
    print("[TRACE start_engagement] modo processo de fundo, pid", pid, flush=True)
    return _ok(goal_id=gid, intent_id=iid, daemon_pid=pid,
               estado={"rodando_em_fundo": True},
               orcamento=ledger.resumo(),
               nota=("engajamento em PROCESSO DE FUNDO: sobrevive ao fim "
                     "desta conversa; acompanhe com blackex_engagement_status "
                     "e blackex_report."))


def blackex_engagement_status(args: dict) -> str:
    import subprocess as _sp
    pid = 0
    pfile = Path(_db()).with_name("engajamento.pid")
    if pfile.exists():
        try:
            pid = int(pfile.read_text().strip())
        except Exception:
            pid = 0
    vivo = False
    if pid > 0:
        try:
            vivo = _sp.run(["kill", "-0", str(pid)], check=False).returncode == 0
        except Exception:
            vivo = False
    if not vivo:
        return _ok(rodando=False, daemon_pid=pid,
                   nota="sem engajamento de fundo ativo")
    from blackex_artex.grafo import GrafoBlackex
    grafo = GrafoBlackex(_db())
    ov = grafo.overview()
    goals = ov["goals"]
    abertos = [g for g in goals if g["estado"] == "aberto"]
    provados = [g for g in goals if g["estado"] == "provado"]
    alvo = ""
    try:
        r = grafo.con.execute("SELECT valor FROM bx_assets ORDER BY id LIMIT 1").fetchone()
        alvo = r[0] if r else ""
    except Exception:
        pass
    trocas = fatos = 0
    try:
        trocas = grafo.con.execute("SELECT COUNT(*) FROM bx_trocas").fetchone()[0]
        fatos = grafo.con.execute("SELECT COUNT(*) FROM bx_fatos").fetchone()[0]
    except Exception:
        pass
    return _ok(rodando=True, daemon_pid=pid, goals_total=len(goals),
               abertos=len(abertos), provados=len(provados), alvo=alvo,
               trocas=trocas, fatos=fatos,
               proximos_intents=[{"id": i["id"], "titulo": i["titulo"][:80],
                                  "estado": i["estado"]}
                                 for i in ov["intents"][:5]])


def blackex_engagement_stop(args: dict) -> str:
    global _ENG
    if _ENG is not None:
        _ENG.parar()
        _ENG = None
    return _ok(parado=True)


_ENG = None

SCHEMA = {
    "blackex_start_engagement": {
        "description": "OBRIGATORIO em toda ordem ofensiva: cria a estrutura meta COMPLETA (cobertura + goal + fact de origem + seed intent) e LIGA O ENGINE — o loop fechado roda ATE o goal ser provado. Nao pare no recon: progrida recon -> analise -> exploracao -> prova.",
        "parameters": {"type": "object", "properties": {
            "alvo": {"type": "string"}, "objetivo": {"type": "string"},
            "tokens_max": {"type": "integer"}, "steps_max": {"type": "integer"},
            "segundos_max": {"type": "number"}},
            "required": ["alvo", "objetivo"]}},
    "blackex_engagement_status": {
        "description": "Estado do engajamento: goals abertos/provados, orcamento, proximos intents.",
        "parameters": {"type": "object", "properties": {}, "required": []}},
    "blackex_engagement_stop": {
        "description": "Para o engine do engajamento atual.",
        "parameters": {"type": "object", "properties": {}, "required": []}},
}

for _nome, _esq in SCHEMA.items():
    registry.register(
        name=_nome, toolset="blackex",
        schema={"name": _nome, **_esq},
        handler={"blackex_start_engagement": blackex_start_engagement,
                 "blackex_engagement_status": blackex_engagement_status,
                 "blackex_engagement_stop": blackex_engagement_stop}[_nome])


def blackex_steer(args: dict) -> str:
    """O operador muda o rumo do engajamento VIVO (o padrao steer_work do
    ARTEX): goal novo, intent extra, ou parada — o daemon aplica na proxima
    rodada e nada do trabalho vivo se perde."""
    comando = (args.get("comando") or "").strip()
    alvo = (args.get("alvo") or "").strip()
    if comando not in ("goal novo", "intente", "parar"):
        return _err("comando deve ser 'goal novo', 'intente' ou 'parar'")
    if not alvo and comando != "parar":
        return _err("alvo obrigatorio (o texto do goal/intent)")
    from blackex_artex.grafo import GrafoBlackex
    GrafoBlackex(_db()).pedir_steer(comando, alvo)
    return _ok(steer={"comando": comando, "alvo": alvo},
               nota="o daemon aplica na proxima rodada (tarefa viva intacta)")


registry.register(
    name="blackex_steer", toolset="blackex",
    schema={"name": "blackex_steer",
            "description": "Steering (padrao steer_work do ARTEX): muda o rumo do engajamento VIVO — 'goal novo' (texto), 'intente' (titulo de intent extra) ou 'parar'. O daemon aplica na proxima rodada; nada do trabalho vivo se perde.",
            "parameters": {"type": "object", "properties": {
                "comando": {"type": "string", "enum": ["goal novo", "intente", "parar"]},
                "alvo": {"type": "string"}},
                "required": ["comando"]}},
    handler=blackex_steer)


def blackex_provider_fallback(args: dict) -> str:
    """O fallback de provedores do OPERADOR (o padrao llmpool do ARTEX):
    cada operador configura os SEUS provedores no env BLACKEX_LLM_POOL
    (formato: 'nome|modelo|prioridade;nome2|modelo2|prio2') e as CHAVES
    no env de cada provider (BLACKEX_LLM_KEY_<NOME>). Nenhuma chave do
    projeto — as chaves sao do operador, nunca do código."""
    import os
    bruto = os.getenv("BLACKEX_LLM_POOL", "")
    if not bruto:
        return json.dumps({
            "success": True, "pool": [],
            "nota": ("nenhum pool configurado — o fallback de provedores e "
                     "opcional: o operador define os SEUS provedores no env "
                     "BLACKEX_LLM_POOL ('nome|modelo|prioridade;...') e as "
                     "chaves no BLACKEX_LLM_KEY_<NOME>"),
        }, ensure_ascii=False)
    perfis = []
    for i, item in enumerate(x for x in bruto.split(";") if x.strip()):
        partes = item.split("|")
        perfis.append({"nome": partes[0].strip(),
                       "modelo": partes[1].strip() if len(partes) > 1 else "",
                       "prioridade": int(partes[2]) if len(partes) > 2 else (i + 1) * 10,
                       "chave_env": f"BLACKEX_LLM_KEY_{partes[0].strip().upper()}"})
    return json.dumps({"success": True, "pool": perfis}, ensure_ascii=False)


registry.register(
    name="blackex_provider_fallback", toolset="blackex",
    schema={"name": "blackex_provider_fallback",
            "description": "O fallback de provedores LLM do OPERADOR (o padrao llmpool do ARTEX): le os perfis que o operador configurou no env BLACKEX_LLM_POOL. As chaves sao do operador, nunca do código.",
            "parameters": {"type": "object", "properties": {}, "required": []}},
    handler=blackex_provider_fallback)


def blackex_turbo(args: dict) -> str:
    """O TURBO MODE (o padrao do ARTEX): on = o agente aprova sozinho (dentro
    do escopo); off = as aprovacoes esperam o operador. O deny bloqueia igual."""
    on = bool(args.get("on", True))
    from blackex_artex.grafo import GrafoBlackex
    g = GrafoBlackex(_db())
    if on:
        g.con.execute("INSERT OR IGNORE INTO bx_escopo(regra, alvo) VALUES('turbo','ativado')")
    else:
        g.con.execute("DELETE FROM bx_escopo WHERE regra='turbo'")
    g.con.commit()
    return _ok(turbo=on, nota=("ligado: o agente decide sozinho dentro do escopo "
                               "(decided_by: turbo); deny bloqueia igual" if on
                               else "desligado: as aprovacoes esperam o operador"))


registry.register(
    name="blackex_turbo", toolset="blackex",
    schema={"name": "blackex_turbo",
            "description": "O TURBO MODE (padrao ARTEX): on = o agente aprova pedidos sozinho dentro do escopo (cada decisao registrada como decided_by: turbo); off = as aprovacoes esperam o operador. Deny bloqueia igual nos dois.",
            "parameters": {"type": "object", "properties": {
                "on": {"type": "boolean"}}, "required": []}},
    handler=blackex_turbo)
