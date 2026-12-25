"""A primeira etapa do operador (o contato inicial): detectar o sistema e
oferecer o Proton VPN CLI (a camada opsec).

- `blackex_setup_welcome` (a ferramenta): detecta Linux/Windows/macOS em um
  comando e responde com o estado do ProtonVPN (instalado/ausente) + o
  comando de instalação pronto para o SO detectado.
- O wizard (`blackex setup`) roda esta etapa como a PRIMEIRA seção.
- A alma (SOUL.md) manda o agente rodar isso na PRIMEIRA mensagem da sessão.

Proton VPN oficial (protonvpn.com):
- Linux: o repositório da Proton (protonvpn.com/repo) + o pacote proton-vpn-cli
  (o CLI daemon da Proton, o mesmo que o desktop usa por baixo).
- Windows: o instalador .exe oficial (protonvpn.com/download) — o CLI não
  existe separado no Windows; a app expõe o serviço.
- macOS: o app .dmg da Proton.
"""
from __future__ import annotations

import platform
import shutil
import subprocess

from tools.registry import registry


def detectar_so() -> dict:
    """O SO do operador em um comando (o commit do ARTEX: rápido e simples)."""
    so = platform.system().lower()  # linux | windows | darwin
    distro = ""
    versao = platform.release()
    if so == "linux":
        try:
            info = platform.freedesktop_os_release()
            distro = info.get("ID", "") or info.get("NAME", "")
            versao = info.get("PRETTY_NAME", versao)
        except Exception:
            pass
    elif so == "windows":
        versao = platform.win32_ver()[0] or versao
    elif so == "darwin":
        versao = platform.mac_ver()[0] or versao
    return {"so": so, "distro": distro, "versao": versao}


def proton_instalado() -> tuple[bool, str]:
    """O ProtonVPN já está instalado? (o binário do CLI ou o app)"""
    for bin_ in ("protonvpn", "protonvpn-cli", "protonvpn-app"):
        if shutil.which(bin_):
            return True, bin_
    return False, ""


COMANDO_INSTALL = {
    "linux_debian": (
        "curl -fsSL https://repo.protonvpn.com/debian/public_key.asc | "
        "gpg --dearmor -o /usr/share/keyrings/protonvpn.gpg && "
        "echo 'deb [signed-by=/usr/share/keyrings/protonvpn.gpg] "
        "https://repo.protonvpn.com/debian stable main' > "
        "/etc/apt/sources.list.d/protonvpn.list && apt update && "
        "apt install -y proton-vpn-cli"),
    "linux_fedora": (
        "dnf config-manager --add-repo "
        "https://repo.protonvpn.com/fedora-39 && dnf install -y proton-vpn-cli"),
    "linux_outro": (
        "o CLI oficial da Proton roda em Debian/Fedora; em outra distro use "
        "o pip (protonvpn-cli[community] da comunidade) ou o app desktop"),
    "windows": (
        "o CLI separado não existe no Windows: baixa a app oficial em "
        "https://protonvpn.com/download-windows e instala — a app expõe o "
        "serviço que o CLI de Linux expõe"),
    "macos": "baixa a app oficial em https://protonvpn.com/download-mac",
}


def instrucao_install(so: str, distro: str) -> str:
    if so != "linux":
        return COMANDO_INSTALL.get(so, COMANDO_INSTALL["linux_outro"])
    if distro in ("ubuntu", "debian", "linuxmint", "mint", "pop"):
        return COMANDO_INSTALL["linux_debian"]
    if distro in ("fedora", "rhel", "rocky", "almalinux"):
        return COMANDO_INSTALL["linux_fedora"]
    return COMANDO_INSTALL["linux_outro"]


def blackex_setup_welcome(args: dict) -> str:
    """A primeira coisa: detecta o SO e oferta o Proton VPN CLI."""
    import json
    so = detectar_so()
    tem, bin_ = proton_instalado()
    cmd = instrucao_install(so["so"], so["distro"])
    return json.dumps({
        "success": True,
        "sistema": f"{so['distro'] or so['so'].capitalize()} — {so['versao']}",
        "proton_vpn": (f"instalado ({bin_})" if tem
                       else f"não instalado — comando pronto:\n{cmd}"),
        "proton_instalado": tem,
        "comando_install": cmd if not tem else "",
        "nota": ("pergunte ao operador se quer instalar; se já tem, diga em "
                 "uma linha e siga"),
    }, ensure_ascii=False)


def instalar_proton() -> str:
    """Roda o install do Proton VPN no Linux (o comando da Proton oficial)."""
    so = detectar_so()
    if so["so"] != "linux":
        return ("no Windows/macOS a instalação é pela app oficial "
                f"({COMANDO_INSTALL.get(so['so'], '')})")
    tem, bin_ = proton_instalado()
    if tem:
        return f"o Proton VPN já está instalado ({bin_})"
    cmd = instrucao_install("linux", so["distro"])
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           timeout=300)
        ok = proton_instalado()[0]
        return (f"instalação {'ok' if ok else 'falhou'}\n"
                f"stdout: {r.stdout[-500:]} stderr: {r.stderr[-500:]}")
    except Exception as e:
        return f"install falhou: {type(e).__name__}: {e}"


registry.register(
    name="blackex_setup_welcome", toolset="blackex",
    schema={"name": "blackex_setup_welcome",
            "description": "PRIMEIRA ETAPA (a alma manda rodar na 1ª mensagem da sessão): detecta o sistema do operador em um comando e oferta o Proton VPN CLI (a camada opsec). Se já está instalado, diz em uma linha e segue.",
            "parameters": {"type": "object", "properties": {},
                           "required": []}},
    handler=blackex_setup_welcome)
