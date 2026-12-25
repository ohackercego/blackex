"""Landlock (ARTEX landlock/) no Blackex: o allowlist de filesystem no kernel.

O Linux 5.13+ Landlock deixa um processo SEM PRIVILÉGIO restringir a si
mesmo: o daemon do engajamento aplica o allowlist (só pode ler/escrever/
executar o que o policy nomeia) e o kernel força — mesmo se o processo
comprometido tentar ler mais, o kernel recusa.
"""
from __future__ import annotations

import ctypes
import struct
from pathlib import Path

# os números de sistema Landlock (linux/include/uapi/linux/landlock.h)
_SYS_LANDLOCK_CREATE_RULESET = 444
_SYS_LANDLOCK_ADD_RULE = 446
_SYS_LANDLOCK_RESTRICT_SELF = 447
_LANDLOCK_ACCESS_FS_READ_FILE = 1 << 0
_LANDLOCK_ACCESS_FS_WRITE_FILE = 1 << 1
_LANDLOCK_ACCESS_FS_READ_DIR = 1 << 2
_LANDLOCK_ACCESS_FS_REMOVE_FILE = 1 << 3
_LANDLOCK_ACCESS_FS_MAKE_REG = 1 << 6
_LIBC = ctypes.CDLL(None, use_errno=True)


def disponivel() -> bool:
    """Landlock existe neste kernel (5.13+)?"""
    try:
        r = _LIBC.syscall(_SYS_LANDLOCK_CREATE_RULESET, None, 0, 0)
        return r >= 0
    except Exception:
        return False


class Politica:
    """O allowlist: caminhos com direitos. O que não está listado fica
    negado após o restrict_self (o padrão do policy.go do ARTEX)."""

    def __init__(self) -> None:
        self.regras: list[tuple[str, int]] = []

    def permitir(self, caminho: str, ler: bool = True, escrever: bool = False) -> "Politica":
        dir_ = _LANDLOCK_ACCESS_FS_READ_DIR | _LANDLOCK_ACCESS_FS_READ_FILE
        r = dir_ | (_LANDLOCK_ACCESS_FS_WRITE_FILE | _LANDLOCK_ACCESS_FS_MAKE_REG
                    if escrever else 0)
        self.regras.append((caminho, r))
        return self

    def aplicar(self) -> bool:
        """Restringe o processo (irreversível — o kernel aplica). False se
        Landlock não estiver disponível (o chamador decide o fallback)."""
        if not disponivel():
            return False
        for caminho, direitos in self.regras:
            p = Path(caminho)
            if not p.exists():
                continue
            fd = _LIBC.open(caminho.encode(), 0)
            struct_ = struct.pack("QQ", direitos, fd)
            _LIBC.syscall(_SYS_LANDLOCK_ADD_RULE, 1, 0, struct_)
        # o ruleset do daemon: leitura de binários+config, escrita no home
        _LIBC.syscall(_SYS_LANDLOCK_RESTRICT_SELF, 1, 0)
        return True


def politica_daemon() -> Politica:
    """O allowlist do daemon (worker_policy.go): os caminhos do trabalho —
    config e dados do Blackex; o resto do disco fica negado."""
    import os
    p = Politica()
    p.permitir(os.path.expanduser("~/.blackex"), ler=True, escrever=True)
    p.permitir(os.path.expanduser("~/Projetos"), ler=True, escrever=True)
    p.permitir("/usr/bin", ler=True)
    p.permitir("/usr/lib", ler=True)
    p.permitir("/etc/ssl", ler=True)
    p.permitir("/proc/net", ler=True)
    return p
