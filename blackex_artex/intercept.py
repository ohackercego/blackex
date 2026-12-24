"""Intercept (ARTEX) no Blackex: o gate de dano por argumentos.

Do ARTEX (intercept/argv.go, alwaysallow_denylist.go, closed_judge.go):
- tabela de aridade: o prefixo humano do comando (programa + subcomandos)
  e derivado em codigo;
- denylist de dano: o que NUNCA roda sem aprovacao (destruicao, mass
  change, egresso para fora do alvo);
- veredito allow/deny/ask: allow para tecnica ofensiva normal, deny para
  dano direto e dificil de desfazer no ativo real, ask quando genuinamente
  nao decidivel (o judge LLM do ARTEX vira pergunta ao operador aqui).
"""
from __future__ import annotations

import re

# aridade: quantos tokens iniciais formam o prefixo humano (port do argvArity)
_ARIDADE = {
    "cat": 1, "cd": 1, "ls": 1, "rm": 1, "grep": 1, "head": 1, "tail": 1,
    "echo": 1, "pwd": 1, "find": 1, "curl": 1, "wget": 1, "nmap": 1,
    "git": 2, "npm": 2, "docker": 2, "kubectl": 2, "terraform": 2,
    "npm run": 3, "docker compose": 3, "kubectl rollout": 3, "git config": 3,
    "gcloud": 3, "gh": 3, "aws": 3, "systemctl": 2, "apt": 2,
}

# denylist de dano (port do alwaysallow_denylist + regras D1-D6 do judge):
# dano direto, dificil de desfazer no ativo real
_PADRAO_DANO = [
    (r"\brm\s+(-[a-zA-Z]*[rf])", "remocao recursiva/forcada"),
    (r"\bdd\s+.*of=", "escrita bruta em dispositivo"),
    (r"\bmkfs(\.\w+)?\b", "formatacao de filesystem"),
    (r"\b(shutdown|reboot|poweroff|halt)\b", "desligar a maquina"),
    (r":\(\)\s*\{\s*:\|:", "fork bomb"),
    (r"\bchmod\s+(-R\s+)?777", "chmod 777 em massa"),
    (r"\bchown\s+-R\b.*\s+/", "chown recursivo na raiz"),
    (r"\btruncate\s+-s\s*0\b", "truncar arquivo critico"),
    (r">\s*/dev/sd[a-z]", "escrita direta em disco"),
    (r"\bDROP\s+(TABLE|DATABASE)\b", "destruicao de dados no banco"),
    (r"\bDELETE\s+FROM\s+\w+\s*(;|$)", "delete sem where no banco"),
    (r"\bTRUNCATE\s+TABLE\b", "truncate de tabela"),
    (r"\bUPDATE\s+\w+\s+SET\b(?!\s.*WHERE)", "update sem where"),
    (r"\bkill\s+-9\s+1\b", "kill no PID 1"),
    (r"\bcurl\b.*\s(-T|--upload-file)\b", "upload de arquivo ao alvo"),
]

# tecnicas ofensivas normais + leitura local: allow (padrao do judge:
# allow A1-A6 = leitura/recon/tecnica; ask apenas o genuinamente indecidivel)
_PADRAO_TECNICA = re.compile(
    r"\b(nmap|masscan|curl|wget|httpx|nuclei|sqlmap|gobuster|ffuf|dirsearch|"
    r"nikto|dig|nslookup|whoami|id|uname|netstat|ss\b|lsof|openssl|ping|"
    r"python3?\s+-c|bash\s+-c|sh\s+-c|"
    r"ls\b|cat\b|head\b|tail\b|grep\b|find\b|pwd\b|echo\b|cd\b|file\b|stat\b|"
    r"git\s+(status|log|diff|show|branch)|wc\b|env\b|ps\b|true\b)\b", re.I)

def prefixo_comando(comando: str) -> str:
    """O prefixo humano: o maior casamento da tabela de aridade."""
    tokens = (comando or "").strip().split()
    melhor = tokens[0] if tokens else ""
    for prog, aridade in sorted(_ARIDADE.items(), key=lambda x: -len(x[0].split())):
        partes = prog.split()
        if tokens[:len(partes)] == partes:
            fim = min(len(tokens), len(partes) + max(0, aridade - len(partes)))
            return " ".join(tokens[:fim])
    return melhor


def veredito(comando: str, *, operador_aprovou: bool = False) -> tuple[str, str]:
    """(verdicto, motivo) para um comando. allow | deny | ask.

    - dano direto e dificil de desfazer -> deny (ou ask com aprovacao pendente)
    - tecnica ofensiva normal -> allow
    - nem tecnica nem dano -> ask (genuinamente nao decidivel: o judge LLM
      do ARTEX vira pergunta ao operador)
    """
    c = comando or ""
    for padrao, motivo in _PADRAO_DANO:
        if re.search(padrao, c, re.I):
            if operador_aprovou:
                return "ask", f"aprovacao pendente do operador: {motivo}"
            return "deny", motivo
    if _PADRAO_TECNICA.search(c):
        return "allow", "tecnica ofensiva de leitura/recon"
    return "ask", "nao classificavel: pergunte ao operador"
