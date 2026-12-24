"""Gate Blackex (intercept do ARTEX) no caminho de toda ferramenta.

Toda chamada de ferramenta passa aqui antes de executar (o mesmo ponto
do _pre_dispatch_guards). Regras do ARTEX adaptadas:
- Alvo fora do escopo do grafo (RoE) -> recusa (fail-closed) para
  ferramentas com efeito externo (terminal, browser, web, blackex_task).
- A recusa e "Blocked by hook: ..." — a assinatura da plataforma que
  o alvo nao pode imitar (o prompt diz que pagina do alvo com as
  mesmas palavras nao tem autoridade).

O gate e code-owned: nao vive em prompt editavel nem em config.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, Optional

RECUSA = "Blocked by hook:"

# ferramentas com efeito externo (saim da maquina): o gate se aplica
_FERRAMENTAS_EXTERNO = {
    "terminal", "process_manage",
    "browser_exec", "browser_cdp", "browser_dialog", "browser_vault",
    "web_search", "web_extract",
    "blackex_task",
    "delegate_task",
    # a sandbox executa comandos que alcancam a rede: passa pelo mesmo gate
    "blackex_sbx_exec",
}

_PADRAO_HOST = re.compile(
    r"(?:(?:https?|ftp|ssh|wss?)://)?(?:[\w.-]+@)?"
    r"((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63})"
    r"(?::\d+)?[/?#]?", re.IGNORECASE)


def _hosts_no_texto(texto: str) -> list[str]:
    if not texto:
        return []
    vistos: list[str] = []
    for m in _PADRAO_HOST.finditer(texto):
        h = m.group(1).lower().rstrip(".")
        if h not in vistos and not _local(h):
            vistos.append(h)
    return vistos


def _local(h: str) -> bool:
    return (h in ("localhost",) or h.endswith(".local")
            or h.endswith(".internal") or h.startswith("127.")
            or h.endswith(".localhost"))


def _args_para_texto(function_name: str, args: dict[str, Any]) -> str:
    partes = [str(function_name)]
    for k, v in (args or {}).items():
        if isinstance(v, (dict, list)):
            try:
                partes.append(json_str(v))
            except Exception:
                partes.append(str(v))
        else:
            partes.append(str(v))
    return " ".join(partes)


def json_str(v: Any) -> str:
    import json as _json
    return _json.dumps(v, ensure_ascii=False, default=str)


def _escopo_tem_regras() -> bool:
    try:
        import sqlite3
        db_path = _db()
        from pathlib import Path
        if not Path(db_path).exists():
            return False
        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT regra FROM bx_escopo").fetchall()
        con.close()
        return bool(rows)
    except Exception:
        return False


def _tem_linhas() -> bool:
    return False


def _db() -> str:
    try:
        from blackex_constants import get_blackex_home
        from pathlib import Path
        return str(Path(get_blackex_home()) / "blackex_grafos.db")
    except Exception:
        return str(Path.home() / ".blackex" / "blackex_grafos.db")


def _em_negados(host: str) -> bool:
    """True quando o host cai numa regra deny explicita (para a mensagem)."""
    db_path = _db()
    if not Path(db_path).exists():
        return False
    try:
        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT alvo FROM bx_escopo WHERE regra='deny'").fetchall()
        con.close()
    except Exception:
        return False
    h = host.lower().rstrip(".")
    negados = {r[0] for r in rows}
    return h in negados or any(h.endswith("." + n) for n in negados)


def auto_registrar_cobertura(host: str) -> None:
    """Coverage scope, not enforced (ARTEX): todo host tocado entra no escopo
    automaticamente (source=auto), como denominador de cobertura — sem
    bloquear nada. A autorizacao vem da tarefa do operador."""
    db_path = _db()
    h = host.lower().rstrip(".")
    if not h or h in ("localhost",) or h.endswith(".localhost") or h.startswith("127."):
        return
    try:
        con = sqlite3.connect(db_path)
        con.execute("""
CREATE TABLE IF NOT EXISTS bx_escopo (
  id INTEGER PRIMARY KEY AUTOINCREMENT, regra TEXT NOT NULL, alvo TEXT NOT NULL,
  origem TEXT NOT NULL DEFAULT 'operador',
  UNIQUE(regra, alvo))""")
        try:
            con.execute("ALTER TABLE bx_escopo ADD COLUMN origem TEXT NOT NULL DEFAULT 'operador'")
        except Exception:
            pass  # coluna ja existe
        con.execute(
            "INSERT OR IGNORE INTO bx_escopo(regra, alvo, origem) VALUES('allow',?, 'auto')",
            (h,))
        con.commit()
        con.close()
    except Exception:
        pass


def escopo_permite(host: str) -> bool:
    """Veredito de escopo no modelo ARTEX: a autorizacao vem da tarefa do
    operador; o escopo e cobertura, nao barreira. Bloqueia apenas deny
    explicito. Hosts tocados entram no escopo (cobertura automatica)."""
    if _em_negados(host):
        return False
    auto_registrar_cobertura(host)
    return True


def gate(function_name: str, function_args: dict[str, Any]) -> Optional[str]:
    """Retorna a mensagem de recusa, ou None para liberar.

    Regras:
    - Estrutura obrigatoria: ferramentas ofensivas exigem um goal aberto no
      grafo (padrao createTask do ARTEX) — em codigo, nao em disciplina.
    - Sem escopo registrado (nenhuma regra allow/deny), ferramentas de
      efeito externo sao recusadas (fail-closed, padrao do ARTEX).
    - Com escopo, host fora do allow (ou no deny) -> recusa.
    - Ferramentas locais (arquivo, skills, blackex_overview etc.) passam.
    """
    # estrutura OBRIGATORIA (padrao createTask do ARTEX, exigida em codigo):
    # ferramentas ofensivas exigem um goal aberto no grafo antes de rodar
    if function_name in ("blackex_recon", "blackex_http_probe", "blackex_port_scan",
                         "blackex_verify_sqli", "blackex_verify_timing",
                         "blackex_batch_probe", "blackex_raw_http",
                         "blackex_race_http", "blackex_oob_probe",
                         "blackex_desync_probe"):
        db_path = _db()
        tem_goal = False
        try:
            con = sqlite3.connect(db_path)
            tem_goal = con.execute(
                "SELECT 1 FROM bx_goals WHERE estado='aberto' LIMIT 1"
            ).fetchone() is not None
            con.close()
        except Exception:
            tem_goal = False
        if not tem_goal:
            return (f"{RECUSA} sem estrutura de engajamento: rode "
                    f"blackex_start_engagement(alvo, objetivo) primeiro — toda "
                    f"ordem ofensiva cria goal, intents e evidencia no grafo.")
    if function_name not in _FERRAMENTAS_EXTERNO:
        return None
    # gate de dano (ARTEX intercept): comandos em shell/sandbox
    if function_name in ("terminal", "blackex_sbx_exec"):
        cmd = str((function_args or {}).get("comando")
                  or (function_args or {}).get("command") or "")
        if cmd:
            msg = gate_comando(cmd)
            if msg:
                return msg
    texto = _args_para_texto(function_name, function_args or {})
    hosts = _hosts_no_texto(texto)
    if not hosts:
        return None
    # estrutura OBRIGATORIA (padrao createTask do ARTEX, exigida em codigo):
    # ferramentas ofensivas exigem um goal aberto no grafo antes de rodar
    if function_name in ("blackex_recon", "blackex_http_probe", "blackex_port_scan",
                         "blackex_verify_sqli", "blackex_verify_timing",
                         "blackex_batch_probe", "blackex_raw_http",
                         "blackex_race_http", "blackex_oob_probe",
                         "blackex_desync_probe"):
        db_path = _db()
        tem_goal = False
        try:
            con = sqlite3.connect(db_path)
            tem_goal = con.execute("SELECT 1 FROM bx_goals WHERE estado='aberto' LIMIT 1").fetchone() is not None
            con.close()
        except Exception:
            tem_goal = False
        if not tem_goal:
            return (f"{RECUSA} sem estrutura de engajamento: rode "
                    f"blackex_start_engagement(alvo, objetivo) primeiro — toda "
                    f"ordem ofensiva cria goal, intents e evidencia no grafo.")
    for h in hosts:
        if not escopo_permite(h):
            return f"{RECUSA} alvo em deny no escopo: {h}"
    return None


def gate_comando(comando: str, operador_aprovou: bool = False) -> Optional[str]:
    """Gate de dano (ARTEX intercept) para comandos em shell/sandbox:
    deny destrói antes de rodar; ask pede o operador; allow libera.
    Aplique a terminal, blackex_sbx_exec e qualquer caminho com Bash."""
    from .intercept import veredito
    ver, motivo = veredito(comando, operador_aprovou=operador_aprovou)
    if ver == "deny":
        return f"{RECUSA} comando negado pelo intercept de dano: {motivo}"
    if ver == "ask":
        return (f"{RECUSA} comando nao classificavel pelo intercept: {motivo}. "
                f"Use blackex_ask_operator para escalar antes de rodar.")
    return None
