"""notify (ARTEX notify/) no Blackex: o daemon de fundo entrega o resultado
da tarefa ao operador pelo gateway. Canais: telegram/whatsapp (o gateway ja
entrega multiplataforma) e webhook generico. PII mascarada e guardas SSRF
(host privado na lista negra — o padrao do notify do ARTEX)."""
from __future__ import annotations

import json
import re
import urllib.request

# hosts privados nunca recebem webhook (o guarda SSRF do notify do ARTEX)
_PRIVADOS = re.compile(
    r"^(127\.|10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.|localhost|169\.254\.|fd[0-9a-f])", re.I)


def mascarar_pii(texto: str) -> str:
    """O padrao de masking do notify: emails/telefones/chaves nunca saem."""
    t = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+", "[email]", texto)
    t = re.sub(r"\+?55?\d{10,13}", "[tel]", t)
    t = re.sub(r"\b[A-Fa-f0-9]{32,64}\b", "[token]", t)
    return t


def entregar(texto: str, webhook_url: str = "", telegram_chat: str = "",
             telegram_token_env: str = "TELEGRAM_BOT_TOKEN") -> dict:
    """Entrega o resumo da tarefa. Telegram pelo bot do gateway; webhook
    generico (com guarda de host privado)."""
    corpo = mascarar_pii(texto[:3500])
    feitos: list[str] = []
    falhas: list[str] = []
    if webhook_url:
        host = ""
        m = re.match(r"https?://([^/:]+)", webhook_url or "")
        if m:
            host = m.group(1)
        if _PRIVADOS.match(host or ""):
            falhas.append(f"webhook bloqueado (host privado): {host}")
        else:
            try:
                req = urllib.request.Request(
                    webhook_url, data=json.dumps({"texto": corpo}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                urllib.request.urlopen(req, timeout=10)
                feitos.append("webhook")
            except Exception as e:
                falhas.append(f"webhook: {type(e).__name__}: {e}")
    if telegram_chat:
        import os
        token = os.getenv(telegram_token_env, "")
        if token:
            try:
                req = urllib.request.Request(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    data=json.dumps({"chat_id": telegram_chat,
                                     "text": corpo}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                urllib.request.urlopen(req, timeout=10)
                feitos.append("telegram")
            except Exception as e:
                falhas.append(f"telegram: {type(e).__name__}: {e}")
    return {"entregues": feitos, "falhas": falhas}
