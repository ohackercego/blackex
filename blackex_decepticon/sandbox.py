"""Sandbox do Blackex (padrao Decepticon): execução isolada de comandos.

Modelo: o agente nunca roda bash no processo principal; toda execução
vai por um daemon HTTP da sandbox (aqui implementado como servidor
stdlib), com workspace isolado, timeout e captura de saida.

A sandbox tem NO docker socket e sem acesso ao grafo — quem entrega o
resultado e o orquestrador (ferramenta blackex_task / terminal).
Modo local: subprocess com cwd isolado, env restrito e timeout.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_TIMEOUT_S = 120
_COMANDOS_NEGADOS = (
    "sudo ", "su ", "rm -rf /", "mkfs", "dd if=", "shutdown", "reboot",
    ":(){", "chmod 777 /", "chown -R root",
)


@dataclass
class Execucao:
    comando: str
    codigo: int
    stdout: str
    stderr: str
    duracao_s: float
    bloqueado: bool = False
    motivo: str = ""


class SandboxLocal:
    """Subprocess isolado: cwd proprio, PATH restrito, timeout duro."""

    def __init__(self, workspace: str | Path) -> None:
        self.ws = Path(workspace)
        self.ws.mkdir(parents=True, exist_ok=True)

    def executar(self, comando: str, timeout: int = _TIMEOUT_S) -> Execucao:
        low = comando.lower()
        for neg in _COMANDOS_NEGADOS:
            if neg in low:
                return Execucao(comando, -1, "", "", 0.0, True,
                                f"comando negado pela sandbox: {neg.strip()}")
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": str(self.ws),
            "LANG": "C.UTF-8",
        }
        t0 = time.monotonic()
        try:
            r = subprocess.run(
                ["/bin/bash", "-lc", comando],
                cwd=str(self.ws), env=env, timeout=timeout,
                capture_output=True, text=True)
            return Execucao(comando, r.returncode, r.stdout[-20_000:],
                            r.stderr[-20_000:], time.monotonic() - t0)
        except subprocess.TimeoutExpired as e:
            return Execucao(comando, -1, (e.stdout or b"").decode("utf-8", "replace")[-5_000:],
                            "timeout da sandbox", time.monotonic() - t0)
        except Exception as e:
            return Execucao(comando, -1, "", f"{type(e).__name__}: {e}",
                            time.monotonic() - t0)


class SandboxDaemon:
    """Servidor HTTP da sandbox (o agente fala com ele por HTTP, padrao
    HTTPSandbox do Decepticon: LangGraph nunca tem shell direto)."""

    def __init__(self, workspace: str | Path, porta: int = 0) -> None:
        self.sandbox = SandboxLocal(workspace)
        self.porta = porta

    def _handler(self):
        sandbox = self.sandbox

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path != "/exec":
                    self.send_error(404)
                    return
                n = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(n)
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self.send_error(400)
                    return
                r = sandbox.executar(str(dados.get("comando", "")),
                                     int(dados.get("timeout", _TIMEOUT_S)))
                resp = json.dumps({"codigo": r.codigo, "stdout": r.stdout,
                                   "stderr": r.stderr,
                                   "duracao_s": r.duracao_s,
                                   "bloqueado": r.bloqueado,
                                   "motivo": r.motivo},
                                  ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)

            def log_message(self, *a):
                pass
        return H

    def iniciar(self) -> int:
        self.srv = ThreadingHTTPServer(("127.0.0.1", self.porta or 0), self._handler())
        self.porta = self.srv.server_address[1]
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()
        return self.porta

    def parar(self) -> None:
        try:
            self.srv.shutdown()
        except Exception:
            pass


def cliente_exec(porta: int, comando: str, timeout: int = _TIMEOUT_S) -> dict:
    """Cliente do daemon (o lado do agente): sem shell direto."""
    from urllib.request import urlopen
    req = __import__("urllib.request", fromlist=["Request"]).Request(
        f"http://127.0.0.1:{porta}/exec",
        data=json.dumps({"comando": comando, "timeout": timeout}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=timeout + 10) as r:
        return json.loads(r.read())
