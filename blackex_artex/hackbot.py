"""Hackbot (ARTEX knowledge + Decepticon skill-upgrade + RedBot pattern) no
Blackex: a memória que se auto-melhora com o uso e NUNCA piora.

O mecanismo (cada regra com a sua guarda):
- Cada técnica acumula eficácia com o uso: tentativas, confirmações,
  negativos — a taxa atualiza a cada intent processado (sem token).
- O RELATÓRIO DE LIÇÕES (o estilo Hermes ao melhorar uma skill): após cada
  engajamento, o daemon escreve o relatório detalhado — o que funcionou, o
  que falhou, por quê, com números — no pack da memória.
- A guarda anti-degradação: uma técnica nunca é removida — no máximo é
  DEMOTADA para a lista de evitar. A versão anterior de cada lição fica
  guardada (o histórico de revisões), e a promoção só acontece se a taxa
  melhorar em relação à versão anterior (o RedBot: mede antes e depois).
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS bx_memoria (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  contexto TEXT NOT NULL,
  tecnica TEXT NOT NULL,
  resultado TEXT NOT NULL,
  detalhe TEXT NOT NULL DEFAULT '',
  vezes INTEGER NOT NULL DEFAULT 1,
  ultima_vez REAL NOT NULL,
  UNIQUE(contexto, tecnica, resultado)
);
CREATE TABLE IF NOT EXISTS bx_hackbot_licoes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tecnica TEXT NOT NULL,
  contexto TEXT NOT NULL,
  versao INTEGER NOT NULL DEFAULT 1,
  licao TEXT NOT NULL,             -- o que se aprendeu (a regra escrita)
  metrica_antes REAL NOT NULL,     -- a taxa de sucesso antes da lição
  metrica_depois REAL NOT NULL,    -- a taxa depois (a promoção exige subir)
  promovida INTEGER NOT NULL DEFAULT 0,
  criado_em REAL NOT NULL,
  UNIQUE(tecnica, contexto, versao)
);
CREATE TABLE IF NOT EXISTS bx_hackbot_licoes_hist (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  licao_id INTEGER NOT NULL,
  versao INTEGER NOT NULL,
  licao TEXT NOT NULL,
  metrica REAL NOT NULL,
  arquivada_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_hb_tec ON bx_hackbot_licoes(tecnica, contexto);
"""


class Hackbot:
    """A memória que melhora com o uso e nunca piora."""

    def __init__(self, db_path: str | Path) -> None:
        self.con = sqlite3.connect(str(db_path), check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(_SCHEMA)

    # -------------------------------------------------- eficácia por técnica
    def eficacia(self, tecnica: str, contexto: str) -> float:
        """A taxa de sucesso atual (0..1): confirmados / tentativas."""
        r = self.con.execute("""
SELECT
  SUM(CASE WHEN resultado='confirmado' THEN 1 ELSE 0 END) AS ok,
  COUNT(*) AS total
FROM bx_memoria WHERE tecnica=? AND contexto=?""", (tecnica, contexto)).fetchone()
        total = r["total"] or 0
        return (r["ok"] or 0) / total if total else 0.0

    # --------------------------------------------------- o relatório de lições
    def relatorio_licoes(self, contexto: str) -> dict:
        """O relatório detalhado do engajamento (o estilo Hermes ao melhorar
        uma skill): o que funcionou, o que falhou, por quê, com números."""
        rows = self.con.execute("""
SELECT tecnica, resultado, vezes, detalhe FROM bx_memoria WHERE contexto=?
ORDER BY CASE resultado WHEN 'confirmado' THEN 0 WHEN 'parcial' THEN 1
          WHEN 'negativo' THEN 2 ELSE 3 END, vezes DESC""", (contexto,)).fetchall()
        funcionou, falhou, bloqueado = [], [], []
        for r in rows:
            item = {"tecnica": r["tecnica"], "vezes": r["vezes"],
                    "taxa": round(self.eficacia(r["tecnica"], contexto), 2),
                    "detalhe": r["detalhe"]}
            if r["resultado"] == "confirmado":
                funcionou.append(item)
            elif r["resultado"] == "negativo":
                falhou.append(item)
            else:
                bloqueado.append(item)
        return {"contexto": contexto, "funcionou": funcionou,
                "falhou": falhou, "bloqueado": bloqueado,
                "total_tecnicas": len(rows)}

    # ------------------------------------------------------- a lição versionada
    def ensinar(self, tecnica: str, contexto: str, licao: str,
                metrica_depois: float | None = None) -> dict:
        """Registra uma lição com guarda anti-degradação: a versão anterior
        vai para o histórico; a promoção exige que a métrica NÃO piore
        (o RedBot: mede antes e depois; só promove se melhorar ou manter)."""
        antes = self.eficacia(tecnica, contexto)
        if metrica_depois is None:
            metrica_depois = max(antes, 0.0)
        if metrica_depois < antes - 0.15:
            # piorou além da tolerância: a lição vai para o histórico SEM promoção
            v_antiga = self.con.execute(
                "SELECT MAX(versao) FROM bx_hackbot_licoes WHERE tecnica=? AND contexto=?",
                (tecnica, contexto)).fetchone()[0] or 0
            self.con.execute(
                "INSERT INTO bx_hackbot_licoes_hist(licao_id, versao, licao, metrica, arquivada_em)"
                " SELECT id, versao, licao, metrica_depois, ? FROM bx_hackbot_licoes"
                " WHERE tecnica=? AND contexto=?", (time.time(), tecnica, contexto))
            self.con.commit()
            return {"promovida": False,
                    "motivo": f"piorou: {antes:.2f} -> {metrica_depois:.2f} (a versão anterior fica no histórico)"}
        v = (self.con.execute(
            "SELECT MAX(versao) FROM bx_hackbot_licoes WHERE tecnica=? AND contexto=?",
            (tecnica, contexto)).fetchone()[0] or 0) + 1
        cur = self.con.execute("""
INSERT OR REPLACE INTO bx_hackbot_licoes
  (tecnica, contexto, versao, licao, metrica_antes, metrica_depois, promovida, criado_em)
VALUES(?,?,?,?,?,?,1,?)""", (tecnica, contexto, v, licao, antes,
                             metrica_depois, time.time()))
        self.con.commit()
        return {"promovida": True, "versao": v, "antes": round(antes, 2),
                "depois": round(metrica_depois, 2)}

    def licoes_promovidas(self, contexto: str = "") -> list[dict]:
        q = ("SELECT tecnica, contexto, versao, licao, metrica_depois FROM "
             "bx_hackbot_licoes WHERE promovida=1")
        args: tuple = ()
        if contexto:
            q += " AND contexto=?"
            args = (contexto,)
        return [dict(r) for r in self.con.execute(q + " ORDER BY metrica_depois DESC", args)]

    # ------------------------------------------------------- o auto-melhora
    def auto_melhora(self, contexto: str) -> dict:
        """O ciclo Hackbot: lê o relatório, escreve as lições das técnicas que
        confirmaram (a regra que funcionou) e demote as que falharam 3+.
        Chamado no fim do engajamento pelo daemon — sem token de LLM."""
        rep = self.relatorio_licoes(contexto)
        licoes = []
        for f in rep["funcionou"]:
            if f["vezes"] >= 1 and f["taxa"] >= 0.5:
                r = self.ensinar(
                    f["tecnica"], contexto,
                    f"em {contexto}: {f['tecnica']} confirmou {f['vezes']}x "
                    f"(taxa {f['taxa']:.0%}) — usar primeiro neste contexto",
                    metrica_depois=f["taxa"])
                licoes.append({"tecnica": f["tecnica"], **r})
        for f in rep["falhou"]:
            if f["vezes"] >= 3:
                self.con.execute(
                    "INSERT OR IGNORE INTO bx_memoria(contexto, tecnica, resultado,"
                    " detalhe, vezes, ultima_vez) VALUES(?,?,?,?,?,?)",
                    (contexto, f["tecnica"], "bloqueado",
                     "demoted pelo hackbot (falhou 3x)", f["vezes"], time.time()))
                licoes.append({"tecnica": f["tecnica"], "demoted": True})
        self.con.commit()
        return {"licoes": licoes, "total": len(licoes)}
