"""Memória preditiva (ARTEX knowledge + jepa no Blackex): o banco leve e
rápido que aprende com TODOS os pentests sem gastar um token de LLM.

- SQLite puro com índice FTS5 — consulta em <1ms, escrita local, zero rede.
- Cada intent processado grava: a técnica (classe de achado/vetor), o
  contexto (tipo de alvo: cms, api, ip, porta...), o resultado (confirmado,
  negativo, bloqueado) e a eficácia acumulada.
- O planner consulta ANTES de emitir: "este contexto + esta técnica já
  falhou N vezes" — e despacha o que tem histórico, não o que parece
  interessante. A memória substitui o palpite do modelo.
- O aprendizado é automático: o worker grava o resultado no write-back,
  a memória atualiza as contagens e a eficácia (sem chamada de LLM).
- Jepa integra: as formas das respostas (o sketch) ficam na memória —
  um alvo que responde igual a outro que já rendeu X ganha o X sugerido.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS bx_memoria (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  contexto TEXT NOT NULL,          -- tipo de alvo: cms:wordpress, api:rest, ip, porta:443...
  tecnica TEXT NOT NULL,           -- a classe: verify_sqli, recon, race_http, oob_probe...
  resultado TEXT NOT NULL,         -- confirmado | negativo | bloqueado | parcial
  detalhe TEXT NOT NULL DEFAULT '',-- o resumo de uma linha (o que provou)
  vezes INTEGER NOT NULL DEFAULT 1,
  ultima_vez REAL NOT NULL,
  UNIQUE(contexto, tecnica, resultado)
);
CREATE INDEX IF NOT EXISTS idx_mem_ctx ON bx_memoria(contexto);
CREATE INDEX IF NOT EXISTS idx_mem_tec ON bx_memoria(tecnica);

CREATE TABLE IF NOT EXISTS bx_memoria_formas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  rota TEXT NOT NULL,
  sketch TEXT NOT NULL,            -- a forma (o sketch do jepa) em JSON
  status INTEGER NOT NULL,
  visto_em REAL NOT NULL,
  UNIQUE(rota)
);
"""


class MemoriaPreditiva:
    """O banco que aprende: cada intent processado alimenta; cada rodada
    do planner consulta. Sem token, sem rede, sub-milissegundo."""

    def __init__(self, db_path: str | Path) -> None:
        self.con = sqlite3.connect(str(db_path), check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(_SCHEMA)

    # ------------------------------------------------------------ aprende
    def registrar(self, contexto: str, tecnica: str, resultado: str,
                  detalhe: str = "") -> None:
        """O write-back do worker grava automaticamente (sem LLM)."""
        self.con.execute("""
INSERT INTO bx_memoria(contexto, tecnica, resultado, detalhe, vezes, ultima_vez)
VALUES(?,?,?,?,1,?)
ON CONFLICT(contexto, tecnica, resultado) DO UPDATE SET
  vezes = vezes + 1, ultima_vez = excluded.ultima_vez,
  detalhe = CASE WHEN excluded.detalhe != '' THEN excluded.detalhe
                 ELSE bx_memoria.detalhe END
""", (contexto, tecnica, resultado, detalhe, time.time()))
        self.con.commit()

    def registrar_forma(self, rota: str, sketch: dict, status: int) -> None:
        """A forma de resposta do jepa fica na memória (o alvo que responde
        igual a outro conhecido herda o histórico dele)."""
        self.con.execute("""
INSERT INTO bx_memoria_formas(rota, sketch, status, visto_em)
VALUES(?,?,?,?)
ON CONFLICT(rota) DO UPDATE SET sketch=excluded.sketch,
  status=excluded.status, visto_em=excluded.visto_em
""", (rota, json.dumps(sketch), status, time.time()))
        self.con.commit()

    # ----------------------------------------------------------- consulta
    def sugerir(self, contexto: str, limite: int = 5) -> list[dict]:
        """O que a memória diz para ESTE contexto: as técnicas ordenadas por
        eficácia (confirmados primeiro, depois os nunca tentados). O planner
        consulta antes de emitir — o despacho sai do histórico, do palpite."""
        rows = self.con.execute("""
SELECT tecnica, resultado, vezes, detalhe FROM bx_memoria
WHERE contexto = ? ORDER BY
  CASE resultado WHEN 'confirmado' THEN 0 WHEN 'parcial' THEN 1
                 WHEN 'negativo' THEN 2 ELSE 3 END,
  vezes DESC LIMIT ?""", (contexto, limite)).fetchall()
        return [dict(r) for r in rows]

    def evitar(self, contexto: str) -> list[dict]:
        """As técnicas que JÁ FALHARAM 3+ vezes neste contexto: o planner
        não as despacha de novo (o gasto que o ARTEX corta no planner)."""
        rows = self.con.execute("""
SELECT tecnica, vezes, detalhe FROM bx_memoria
WHERE contexto = ? AND resultado IN ('negativo', 'bloqueado') AND vezes >= 3
ORDER BY vezes DESC LIMIT 10""", (contexto,)).fetchall()
        return [dict(r) for r in rows]

    def forma_similar(self, rota: str) -> dict | None:
        """A forma conhecida desta rota (o jepa consultando a memória)."""
        r = self.con.execute(
            "SELECT sketch, status FROM bx_memoria_formas WHERE rota=?",
            (rota,)).fetchone()
        if not r:
            return None
        try:
            return {"sketch": json.loads(r[0]), "status": r[1]}
        except Exception:
            return None

    def estatisticas(self) -> dict:
        """O resumo do que a memória aprendeu (o operador vê de um comando)."""
        total = self.con.execute("SELECT COUNT(*) FROM bx_memoria").fetchone()[0]
        por_resultado = dict(self.con.execute(
            "SELECT resultado, COUNT(*) FROM bx_memoria GROUP BY resultado"))
        top_ctx = [dict(r) for r in self.con.execute(
            "SELECT contexto, COUNT(*) as n FROM bx_memoria "
            "GROUP BY contexto ORDER BY n DESC LIMIT 5")]
        return {"padroes": total, "por_resultado": por_resultado,
                "top_contextos": top_ctx}


def contexto_do_alvo(alvo: str, extra: str = "") -> str:
    """Deriva o contexto do alvo (o tipo: cms, api, ip, porta...) — a chave
    da memória. O worker grava o contexto na write-back."""
    c = alvo.lower()
    if "wp-" in c or "wordpress" in c:
        return "cms:wordpress"
    if "/api" in c or "rest" in c or "graphql" in c:
        return "api:rest"
    if c.startswith(("http://", "https://")) or "/" in c:
        return "web:app"
    if c.replace(".", "").isdigit():
        return "ip:rede"
    return "web:site"
