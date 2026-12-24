"""Ledgers do ARTEX no Blackex: hypothesis, capability, mutation lease.

- upsert_hypothesis: hipoteses com sinal de reavaliacao (nao-convergencia
  apos N provas -> o planner trata como advisory).
- record_capability: o que o worker PROVOU (grants desbloqueiam cadeias).
- lease_status: conflito de mutacao por host (stateful targets) — o
  worker NUNCA usa sleep para esperar; consulta o lease.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS bx_hypotheses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  intent_id INTEGER NOT NULL,
  hipotese TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'aberta',  -- aberta|refutada|confirmada
  provas INTEGER NOT NULL DEFAULT 0,
  nao_convergencia INTEGER NOT NULL DEFAULT 0,
  criado_em REAL NOT NULL,
  UNIQUE(intent_id, hipotese)
);
CREATE TABLE IF NOT EXISTS bx_capabilities (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  achado_id INTEGER NOT NULL,
  nome TEXT NOT NULL,
  nivel TEXT NOT NULL DEFAULT '',
  evidencia_json TEXT NOT NULL DEFAULT '{}',
  criado_em REAL NOT NULL,
  UNIQUE(achado_id, nome)
);
CREATE TABLE IF NOT EXISTS bx_leases (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  host TEXT NOT NULL,
  operacao TEXT NOT NULL,
  adquirido_em REAL NOT NULL,
  expira_em REAL NOT NULL,
  UNIQUE(host, operacao)
);
"""


class Ledgers:
    def __init__(self, db_path: str | Path) -> None:
        self.con = sqlite3.connect(str(db_path))
        self.con.row_factory = sqlite3.Row
        self.con.executescript(_SCHEMA)

    # ------------------------------------------------------------- hypothesis
    def upsert_hypothesis(self, intent_id: int, hipotese: str,
                          refutada: bool | None = None) -> dict:
        cur = self.con.execute(
            "INSERT OR IGNORE INTO bx_hypotheses(intent_id, hipotese, criado_em)"
            " VALUES(?,?,?)", (intent_id, hipotese, time.time()))
        if cur.lastrowid:
            self.con.commit()
        row = self.con.execute(
            "SELECT * FROM bx_hypotheses WHERE intent_id=? AND hipotese=?",
            (intent_id, hipotese)).fetchone()
        if refutada is True:
            self.con.execute(
                "UPDATE bx_hypotheses SET estado='refutada' WHERE id=?", (row["id"],))
        elif refutada is False:
            self.con.execute(
                "UPDATE bx_hypotheses SET estado='confirmada', provas=provas+1 WHERE id=?",
                (row["id"],))
        else:
            self.con.execute(
                "UPDATE bx_hypotheses SET provas=provas+1 WHERE id=?", (row["id"],))
        self.con.commit()
        return dict(self.con.execute(
            "SELECT * FROM bx_hypotheses WHERE id=?", (row["id"],)).fetchone())

    def sinal_nao_convergencia(self, intent_id: int, hipotese: str) -> bool:
        """Advisory: >= 3 provas sem confirmacao = sinal para o planner
        reavaliar (o padrao do hypothesis_reassessment do ARTEX)."""
        self.upsert_hypothesis(intent_id, hipotese)
        row = self.con.execute(
            "SELECT provas FROM bx_hypotheses WHERE intent_id=? AND hipotese=?",
            (intent_id, hipotese)).fetchone()
        if row and row["provas"] >= 3:
            self.con.execute(
                "UPDATE bx_hypotheses SET nao_convergencia=1 WHERE intent_id=?"
                " AND hipotese=?", (intent_id, hipotese))
            self.con.commit()
            return True
        return False

    # ------------------------------------------------------------ capability
    def record_capability(self, achado_id: int, nome: str,
                          nivel: str = "", evidencia: dict | None = None) -> int:
        cur = self.con.execute(
            "INSERT OR IGNORE INTO bx_capabilities(achado_id, nome, nivel,"
            " evidencia_json, criado_em) VALUES(?,?,?,?,?)",
            (achado_id, nome, nivel, str(evidencia or {}), time.time()))
        self.con.commit()
        return cur.lastrowid

    def capacidades(self) -> list[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT * FROM bx_capabilities ORDER BY id")]

    # ----------------------------------------------------------------- lease
    def adquirir_lease(self, host: str, operacao: str,
                       ttl_s: float = 60.0) -> tuple[bool, float]:
        """Adquire ou reporta o conflito (mutation lease). Devolve
        (adquirido, segundos_restantes_do_conflito)."""
        agora = time.time()
        row = self.con.execute(
            "SELECT expira_em FROM bx_leases WHERE host=? AND operacao=?",
            (host, operacao)).fetchone()
        if row and row["expira_em"] > agora:
            return False, row["expira_em"] - agora
        self.con.execute(
            "INSERT OR REPLACE INTO bx_leases(host, operacao, adquirido_em,"
            " expira_em) VALUES(?,?,?,?)", (host, operacao, agora, agora + ttl_s))
        self.con.commit()
        return True, 0.0

    def liberar_lease(self, host: str, operacao: str) -> None:
        self.con.execute("DELETE FROM bx_leases WHERE host=? AND operacao=?",
                         (host, operacao))
        self.con.commit()
