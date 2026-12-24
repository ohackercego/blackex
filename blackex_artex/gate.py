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
from typing import Any, Optional

RECUSA = "Blocked by hook:"

# ferramentas com efeito externo (saim da maquina): o gate se aplica
_FERRAMENTAS_EXTERNO = {
    "terminal", "process_manage",
    "browser_exec", "browser_cdp", "browser_dialog", "browser_vault",
    "web_search", "web_extract",
    "blackex_task",
    "delegate_task",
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
    from pathlib import Path
    import sqlite3
    db_path = _db()
    if not Path(db_path).exists():
        return (f"{RECUSA} escopo nao definido: registre blackex_scope allow "
                f"para o alvo antes de operar (fail-closed).")
    try:
        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT regra, alvo FROM bx_escopo").fetchall()
    except Exception:
        rows = []
    finally:
        try:
            con.close()
        except Exception:
            pass
    if not rows:
        return (f"{RECUSA} escopo nao definido: registre blackex_scope allow "
                f"para o alvo antes de operar (fail-closed).")

    texto = _args_para_texto(function_name, function_args or {})
    hosts = _hosts_no_texto(texto)
    if not hosts:
        # sem host na chamada (ex. blackex_task sem alvo na descricao):
        # o despacho em si passou pelo gate do orquestrador
        return None

    negados = {r[1] for r in rows if r[0] == "deny"}
    permitidos = {r[1] for r in rows if r[0] == "allow"}

    def em_lista(host: str, lista: set[str]) -> bool:
        return host in lista or any(host.endswith("." + p) for p in lista)

    for h in hosts:
        if em_lista(h, negados):
            return f"{RECUSA} alvo em deny no escopo: {h}"
        if not em_lista(h, permitidos):
            return (f"{RECUSA} alvo fora do escopo autorizado: {h}. "
                    f"Registre blackex_scope allow antes de operar.")
    return None
