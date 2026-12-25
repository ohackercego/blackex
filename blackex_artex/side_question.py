"""Side question (ARTEX) e relatorio no Blackex.

Side question: o agente pode pedir ao operador uma resposta no meio do
run; o intent fica suspenso ate a resposta chegar (fila + get/pedido).
Report: entregaveis markdown/csv/json dos achados do grafo.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any


class PerguntaPendente:
    """Uma pergunta do agente ao operador, com janela de resposta."""

    def __init__(self, id: int, pergunta: str, intent_id: int | None,
                 criado_em: float, resposta: str | None = None) -> None:
        self.id = id
        self.pergunta = pergunta
        self.intent_id = intent_id
        self.criado_em = criado_em
        self.resposta = resposta


class SideQuestion:
    """Fila em sqlite; intent suspenso ate responder/tiempo expirar."""

    def __init__(self, db_path: str) -> None:
        self.con = sqlite3.connect(str(db_path), check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript("""
CREATE TABLE IF NOT EXISTS bx_perguntas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pergunta TEXT NOT NULL,
  intent_id INTEGER,
  resposta TEXT,
  criado_em REAL NOT NULL,
  respondida_em REAL
);""")
        self._lock = threading.Lock()

    def perguntar(self, pergunta: str, intent_id: int | None = None,
                  timeout_s: float = 300.0) -> str | None:
        """Registra e espera a resposta. Devolve a resposta ou None (timeout)."""
        cur = self.con.execute(
            "INSERT INTO bx_perguntas(pergunta, intent_id, criado_em) VALUES(?,?,?)",
            (pergunta, intent_id, time.time()))
        self.con.commit()
        pid = cur.lastrowid
        fim = time.time() + timeout_s
        while time.time() < fim:
            r = self.con.execute(
                "SELECT resposta FROM bx_perguntas WHERE id=? AND resposta IS NOT NULL",
                (pid,)).fetchone()
            if r is not None:
                return r["resposta"]
            time.sleep(0.5)
        return None

    def responder(self, id: int, resposta: str) -> bool:
        with self._lock:
            cur = self.con.execute(
                "UPDATE bx_perguntas SET resposta=?, respondida_em=? WHERE id=?",
                (resposta, time.time(), id))
            self.con.commit()
            return cur.rowcount > 0

    def pendentes(self) -> list[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT * FROM bx_perguntas WHERE resposta IS NULL ORDER BY id")]


class Report:
    """Entregaveis dos achados (padrao do ARTEX: markdown, csv, json)."""

    def __init__(self, con: sqlite3.Connection) -> None:
        self.con = con

    def _achados(self) -> list[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT * FROM bx_achados ORDER BY id")]

    def _overview(self) -> dict:
        try:
            goals = [dict(r) for r in self.con.execute(
                "SELECT id, texto, estado FROM bx_goals")]
        except Exception:
            goals = []
        return {"goals": goals}

    def _trocas(self) -> int:
        try:
            return self.con.execute("SELECT COUNT(*) FROM bx_trocas").fetchone()[0]
        except Exception:
            return 0

    def markdown(self) -> str:
        ach = self._achados()
        ov = self._overview()
        linhas = ["# Relatório Blackex", ""]
        # sumario executivo (o padrao do report/ do ARTEX)
        provados = [g for g in ov.get("goals", []) if g["estado"] == "provado"]
        abertos = [g for g in ov.get("goals", []) if g["estado"] == "aberto"]
        confirmados = [a for a in ach if a["confianca"] == "confirmado"]
        hipoteses = [a for a in ach if a["confianca"] == "hipotese"]
        linhas.append("## Sumário executivo")
        linhas.append(f"- Goals provados: {len(provados)} | abertos: {len(abertos)}")
        linhas.append(f"- Achados confirmados: {len(confirmados)} | hipóteses: {len(hipoteses)}")
        linhas.append(f"- Trocas com evidência: {self._trocas()}")
        linhas.append("")
        if not ach:
            linhas.append("Nenhum achado registrado — resultado negativo válido.")
            return "\n".join(linhas)
        # matriz por severidade
        linhas.append("## Matriz de achados")
        ordem = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
        for a in sorted(ach, key=lambda x: ordem.get(str(x["severidade"]).lower(), 5)):
            linhas.append(f"### [{str(a['severidade']).upper()}] {a['titulo']}")
            linhas.append(f"- classe: {a['classe'] or '-'} | confiança: {a['confianca']}")
            if a["poc"]:
                linhas.append(f"- PoC: `{str(a['poc'])[:400]}`")
            linhas.append(f"- Remediação: aplicar o fix correspondente à classe "
                          f"({a['classe'] or 'especificar'}); revalidar após o patch")
            linhas.append("")
        return "\n".join(linhas)

    def json_report(self) -> str:
        return json.dumps({"achados": self._achados()},
                          ensure_ascii=False, indent=2, default=str)

    def csv_report(self) -> str:
        import csv, io
        ach = self._achados()
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["id", "intent_id", "titulo", "severidade", "classe",
                    "confianca", "poc"])
        for a in ach:
            w.writerow([a["id"], a["intent_id"], a["titulo"], a["severidade"],
                        a["classe"], a["confianca"], a["poc"]])
        return out.getvalue()
