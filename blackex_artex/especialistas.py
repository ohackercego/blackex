"""Especialistas do Decepticon como subagentes reais do Blackex.

Cada especialista e um delegate_task com prompt/objetivo proprio, no
mesmo modelo do Decepticon: o especialista devolve OBSERVATIONS,
BLOCKED ou BUDGET_EXHAUSTED; observacao separada de hipotese.

O delegador usa o spawn real do Hermes (agent.subagents.spawn.delegate_task)
quando ha parent_agent; em teste/sem agente, cai no executor injetado.
"""
from __future__ import annotations

from typing import Callable

# prompt por especialista (resumo do prompts/standard do Decepticon)
PROMPTS = {
    "recon": (
        "Voce e o RECON do Blackex: investigador de alvos. Entregavel e um pacote "
        "de OBSERVACOES de alta fidelidade: o que viu, onde viu e a evidencia bruta. "
        "Separe observacao de hipotese; classificacao nao e fato. Colete servico/versao, "
        "endpoint, entrada, autenticacao e exposicao com request/response exatos. "
        "Evite desenvolvimento de payload e expansao de acesso. Salve em recon/SUMMARY.md "
        "e retorne RECON_OBSERVATIONS: ..., RECON_BLOCKED: ... ou RECON_BUDGET_EXHAUSTED."
    ),
    "exploit": (
        "Voce e o EXPLOITER do Blackex: transforma primitivas validadas em exploits. "
        "Comece SOMENTE de achados validados (sem descobrir bugs novos). Tente ativamente "
        "refutar antes de confirmar; eliminacao exige evidencia no mesmo padrao da "
        "confirmacao. Retorne EXPLOIT_RESULT: ... com PoC reproduzido ou EXPLOIT_BLOCKED: ..."
    ),
    "verifier": (
        "Voce e o VERIFIER do Blackex: verificacao independente de achados. "
        "Reproduza o PoC sem ler a analise original; reporte reproduz/nao reproduz "
        "com evidencia exata. Retorne VERIFY_RESULT: ..."
    ),
    "reporter": (
        "Voce e o REPORTER do Blackex: consolida observacoes em relatorio. "
        "Nao infle severidade; negativo e resultado valido; separe hipotese de fato. "
        "Retorne REPORT: ..."
    ),
}


def _subagente_disponivel() -> bool:
    try:
        from agent.subagents.spawn import delegate_task  # noqa: F401
        return True
    except Exception:
        return False


def executar_especialista(alvo: str, objetivo: str) -> dict:
    """Executor padrao: sem subagente (contexto de teste), devolve pacote
    OBSERVATIONS com notas — o contrato do pacote e mantido."""
    esp = "recon"
    return {"estado": "OBSERVATIONS", "notas": f"({esp} stub) {objetivo} em {alvo}"}


def construir_despachante(parent_agent) -> Callable[[str, str], dict]:
    """Retorna a funcao que o Orquestrador chama: roda o especialista como
    subagente real quando ha parent_agent; senao, executor local."""
    if parent_agent is None:
        return executar_especialista

    def despachar(alvo: str, objetivo: str) -> dict:
        from agent.subagents.spawn import delegate_task
        try:
            bruto = delegate_task(
                goal=f"especialista: {objetivo}",
                context=(f"alvo={alvo}\nobjetivo={objetivo}\n"
                         "Voce opera sob o modelo Blackex: observacao e hipotese "
                         "sao separadas; sem PoC reproduzido nao ha achado."),
                parent_agent=parent_agent,
            )
        except Exception as e:
            return {"estado": "BLOCKED", "motivo": f"{type(e).__name__}: {e}"}
        # delegate_task devolve JSON string
        import json
        try:
            dados = json.loads(bruto)
        except Exception:
            dados = {"estado": "BLOCKED", "motivo": f"resposta nao-JSON: {str(bruto)[:200]}"}
        except Exception as e:  # falha do spawn real vira BLOCKED, nunca quebra o loop
            return {"estado": "BLOCKED", "motivo": f"{type(e).__name__}: {e}"}
        # mapeia o resultado do subagente para o contrato do pacote
        resultados = dados.get("results") or ([dados] if "status" in dados else [])
        falhas = [r for r in resultados if r.get("status") != "completed"]
        if not resultados:
            return {"estado": "BLOCKED", "motivo": "subagente sem resultado"}
        if falhas:
            return {"estado": "BLOCKED",
                    "motivo": "; ".join(str(f.get("summary") or f.get("error", "erro"))[:200]
                                        for f in falhas)}
        return {"estado": "OBSERVATIONS",
                "notas": "\n".join(str(r.get("summary", ""))[:800] for r in resultados)}

    return despachar
