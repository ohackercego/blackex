"""Loja de evidencias do ARTEX no Blackex.

Cada troca HTTP capturada vira evidencia: request/response com hash
SHA-256 dos corpos, guardado em disco (blobs/) e indexado no grafo.
Um achado so e valido se apontar evidencias; o verifier re-lê as
evidencias, nao a analise do worker.

Esquema das tabelas adicionais no mesmo sqlite do grafo:
- bx_trocas: request/response capturados (metodo, url, headers, corpo,
  status, latencia)
- bx_evidencias: troca(s) anexadas a um achado, com hash
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlsplit

_SCHEMA_EXTRA = """
CREATE TABLE IF NOT EXISTS bx_trocas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  metodo TEXT NOT NULL,
  url TEXT NOT NULL,
  host TEXT NOT NULL,
  req_headers TEXT NOT NULL DEFAULT '{}',
  req_body BLOB,
  status INTEGER,
  resp_headers TEXT NOT NULL DEFAULT '{}',
  resp_body BLOB,
  latencia_ms REAL,
  req_sha256 TEXT NOT NULL,
  resp_sha256 TEXT NOT NULL,
  criado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trocas_host ON bx_trocas(host, criado_em);
CREATE INDEX IF NOT EXISTS idx_trocas_url ON bx_trocas(url);
"""


class LojaEvidencias:
    """Guarda trocas capturadas e liga achados a elas (por hash)."""

    def __init__(self, db_path: str | Path, pasta: str | Path) -> None:
        self.pasta = Path(pasta)
        (self.pasta / "blobs").mkdir(parents=True, exist_ok=True)
        novo = not Path(db_path).exists()
        self.con = sqlite3.connect(str(db_path))
        self.con.row_factory = sqlite3.Row
        self.con.executescript(_SCHEMA_EXTRA)
        self.con.executescript("""
CREATE TABLE IF NOT EXISTS bx_achados (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  intent_id INTEGER NOT NULL,
  titulo TEXT NOT NULL,
  severidade TEXT NOT NULL DEFAULT 'info',
  classe TEXT NOT NULL DEFAULT '',
  confianca TEXT NOT NULL DEFAULT 'hipotese',
  poc TEXT NOT NULL DEFAULT '',
  evidencia_json TEXT NOT NULL DEFAULT '{}',
  criado_em REAL NOT NULL
);""")

    # ---------------------------------------------------------------- captura
    def registrar_troca(self, metodo: str, url: str, req_headers: dict,
                        req_body: bytes | str, status: int,
                        resp_headers: dict, resp_body: bytes | str,
                        latencia_ms: float | None = None) -> int:
        if isinstance(req_body, str):
            req_body = req_body.encode("utf-8", "replace")
        if isinstance(resp_body, str):
            resp_body = resp_body.encode("utf-8", "replace")
        host = urlsplit(url).hostname or ""
        req_sha = hashlib.sha256(req_body or b"").hexdigest()
        resp_sha = hashlib.sha256(resp_body or b"").hexdigest()
        cur = self.con.execute(
            "INSERT INTO bx_trocas(metodo,url,host,req_headers,req_body,status,"
            "resp_headers,resp_body,latencia_ms,req_sha256,resp_sha256,criado_em)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (metodo, url, host, json.dumps(req_headers), req_body, status,
             json.dumps(resp_headers), resp_body, latencia_ms,
             req_sha, resp_sha, time.time()))
        self.con.commit()
        troca_id = cur.lastrowid
        # corpos grandes vao para blobs; no banco fica o hash
        for sha, corpo in ((req_sha, req_body), (resp_sha, resp_body)):
            # corpo vazio tambem e evidencia: o hash pode apontar para "nada"
            caminho = self.pasta / "blobs" / sha[:2] / f"{sha}.bin"
            if not caminho.exists():
                caminho.parent.mkdir(parents=True, exist_ok=True)
                caminho.write_bytes(corpo or b"")
        return troca_id

    # ------------------------------------------------------------- evidencia
    def anexar(self, achado_id: int, troca_id: int, nota: str = "") -> int:
        """Amarra um achado as trocas que o provam."""
        self.con.execute(
            "CREATE TABLE IF NOT EXISTS bx_evidencias ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "achado_id INTEGER NOT NULL, troca_id INTEGER NOT NULL,"
            "nota TEXT NOT NULL DEFAULT '', criado_em REAL NOT NULL)")
        cur = self.con.execute(
            "INSERT INTO bx_evidencias(achado_id, troca_id, nota, criado_em)"
            " VALUES(?,?,?,?)", (achado_id, troca_id, nota, time.time()))
        self.con.commit()
        return cur.lastrowid

    def trocas_do_achado(self, achado_id: int) -> list[dict]:
        self.con.execute(
            "CREATE TABLE IF NOT EXISTS bx_evidencias ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "achado_id INTEGER NOT NULL, troca_id INTEGER NOT NULL,"
            "nota TEXT NOT NULL DEFAULT '', criado_em REAL NOT NULL)")
        return [dict(r) for r in self.con.execute(
            "SELECT t.*, e.nota FROM bx_evidencias e JOIN bx_trocas t"
            " ON t.id = e.troca_id WHERE e.achado_id=? ORDER BY t.id",
            (achado_id,))]

    def exportar_verificacao(self, achado_id: int) -> dict:
        """Pacote que o verifier re-lê: achado + trocas brutas + hashes.
        Nao inclui a analise do worker (que pode estar errada)."""
        ach = self.con.execute(
            "SELECT * FROM bx_achados WHERE id=?", (achado_id,)).fetchone()
        if ach is None:
            return {}
        trocas = self.trocas_do_achado(achado_id)
        for t in trocas:
            for sha in ("req_sha256", "resp_sha256"):
                blob = self.pasta / "blobs" / t[sha][:2] / f"{t[sha]}.bin"
                t[sha + "_presente"] = blob.exists()
        return {"achado": dict(ach), "trocas": trocas}

    def limpar_antigas(self, dias: int) -> int:
        """Retencao de trafego (padrao do ARTEX): trocas fora da janela saem,
        evidencias atadas a achados ficam."""
        limite = time.time() - dias * 86400
        cur = self.con.execute(
            "DELETE FROM bx_trocas WHERE criado_em < ? AND id NOT IN"
            " (SELECT troca_id FROM bx_evidencias)", (limite,))
        self.con.commit()
        return cur.rowcount
