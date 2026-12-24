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
    from pathlib import Path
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


def escopo_permite(host: str) -> bool:
    """A decisao de escopo, usada pelo gate() e pela camada ofensiva.
    Fail-closed: sem regra allow cobrindo o host, False."""
    from pathlib import Path
    db_path = _db()
    if not Path(db_path).exists():
        return False
    try:
        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT regra, alvo FROM bx_escopo").fetchall()
        con.close()
    except Exception:
        return False
    if not rows:
        return False
    h = host.lower().rstrip(".")
    if h in ("localhost",) or h.endswith(".localhost") or h.startswith("127."):
        return True  # alvo local nunca sai da maquina
    negados = {r[1] for r in rows if r[0] == "deny"}
    permitidos = {r[1] for r in rows if r[0] == "allow"}
    if h in negados or any(h.endswith("." + n) for n in negados):
        return False
    return h in permitidos or any(h.endswith("." + p) for p in permitidos)


def gate(function_name: str, function_args: dict[str, Any]) -> Optional[str]:
    """Retorna a mensagem de recusa, ou None para liberar.

    Regras:
    - Sem escopo registrado (nenhuma regra allow/deny), ferramentas de
      efeito externo sao recusadas (fail-closed, padrao do ARTEX).
    - Com escopo, host fora do allow (ou no deny) -> recusa.
    - Ferramentas locais (arquivo, skills, blackex_overview etc.) passam.
    """
    if function_name not in _FERRAMENTAS_EXTERNO:
        return None
    texto = _args_para_texto(function_name, function_args or {})
    hosts = _hosts_no_texto(texto)
    if not hosts:
        # sem host na chamada (ex. blackex_task sem alvo na descricao):
        # o despacho em si passou pelo gate do orquestrador
        return None
    for h in hosts:
        if not escopo_permite(h):
            if _em_negados(h):
                return f"{RECUSA} alvo em deny no escopo: {h}"
            return (f"{RECUSA} alvo fora do escopo autorizado: {h}. "
                    f"Registre blackex_scope allow antes de operar.")
    return None
