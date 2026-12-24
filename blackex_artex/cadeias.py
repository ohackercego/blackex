"""Unlocked chains (ARTEX) no Blackex.

Cadeias de exploit computadas por REGRAS FIXAS a partir do grafo:
achados confirmados + capacidades concedidas -> proximo passo priorizado.
O planner le e despacha; o modelo nunca inventa cadeia.

Regra do ARTEX: uma entrada que repousa so em vuln_confirmed diz o que
tal achado costuma dar, nao o que foi mostrado — o worker precisa mostrar.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

# capacidades por classe de achado confirmado (a tabela de proximo passo)
# mesma ideia do capability ledger do ARTEX: o worker GRANTA o que provou
_CAPACIDADES_POR_CLASSE: dict[str, list[dict]] = {
    "sqli": [
        {"next": "dump de tabelas do banco", "nivel": "db_read"},
        {"next": "leitura de arquivo via LOAD_FILE", "nivel": "file_read"},
    ],
    "rce": [
        {"next": "revshell estavel", "nivel": "shell"},
        {"next": "dump de credenciais no host", "nivel": "host_read"},
        {"next": "movimentacao lateral", "nivel": "lateral"},
    ],
    "lfi": [{"next": "leitura de config/creds", "nivel": "file_read"}],
    "ssrf": [{"next": "acesso a servicos internos", "nivel": "internal"}],
    "auth_bypass": [{"next": "enumeracao de contas admin", "nivel": "user"}],
    "file_upload": [{"next": "rce via upload", "nivel": "shell"}],
}

_ORTDEM = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


@dataclass
class Entrada:
    chain_id: int
    achado_id: int
    classe: str
    severidade: str
    next: str
    nivel: str
    evidencia_ids: list[int] = field(default_factory=list)
    prioridade: int = 0


def computar_cadeias(con: sqlite3.Connection) -> list[Entrada]:
    """Apenas achados CONFIRMADOS geram entradas; so sem intent ja feito
    com o mesmo next (nao duplicar)."""
    con.execute("""
CREATE TABLE IF NOT EXISTS bx_cadeias (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  achado_id INTEGER NOT NULL,
  classe TEXT NOT NULL,
  next TEXT NOT NULL,
  nivel TEXT NOT NULL,
  prioridade INTEGER NOT NULL DEFAULT 0,
  intent_feito INTEGER NOT NULL DEFAULT 0,
  criado_em REAL NOT NULL,
  UNIQUE(achado_id, next)
)""")
    con.commit()
    achados = con.execute(
        "SELECT id, classe, severidade FROM bx_achados WHERE confianca='confirmado'"
    ).fetchall()
    saidas: list[Entrada] = []
    for a in achados:
        for cap in _CAPACIDADES_POR_CLASSE.get(a["classe"] or "", []):
            existe = con.execute(
                "SELECT 1 FROM bx_cadeias WHERE achado_id=? AND next=?",
                (a["id"], cap["next"])).fetchone()
            if existe:
                continue
            prio = _ORTDEM.get(a["severidade"], 0) * 10
            cur = con.execute(
                "INSERT INTO bx_cadeias(achado_id, classe, next, nivel,"
                " prioridade, criado_em) VALUES(?,?,?,?,?,?)",
                (a["id"], a["classe"], cap["next"], cap["nivel"], prio, 0))
            saidas.append(Entrada(
                chain_id=cur.lastrowid, achado_id=a["id"], classe=a["classe"],
                severidade=a["severidade"], next=cap["next"], nivel=cap["nivel"],
                prioridade=prio))
    con.commit()
    pendentes = con.execute(
        "SELECT id, achado_id, classe, next, nivel, prioridade FROM bx_cadeias"
        " WHERE intent_feito=0 ORDER BY prioridade DESC, id").fetchall()
    return [Entrada(chain_id=r["id"], achado_id=r["achado_id"],
                    classe=r["classe"], severidade="", next=r["next"],
                    nivel=r["nivel"], prioridade=r["prioridade"])
            for r in pendentes]


def marcar_feito(con: sqlite3.Connection, chain_id: int) -> None:
    con.execute("UPDATE bx_cadeias SET intent_feito=1 WHERE id=?", (chain_id,))
    con.commit()
