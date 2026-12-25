"""O daemon do engajamento (o 'server de fundo' do ARTEX no Blackex).

O loop fechado roda em um PROCESSO PERSISTENTE (nao em threads do chat):
`blackex_start_engagement` cria o processo desanexado (start_new_session),
que roda o engine ate o goal ser provado ou o budget esgotar. O chat
despacha e acompanha pelo grafo (que e compartilhado via SQLite).

Uso: .venv/bin/python -m blackex_artex.worker_daemon <goal_id> <db> [tokens] [steps] [segundos]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path


def main() -> None:
    goal_id = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    db = sys.argv[2] if len(sys.argv) > 2 else str(
        Path.home() / ".blackex" / "blackex_grafos.db")
    tokens = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    steps = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    segundos = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0

    from .grafo import GrafoBlackex
    from .engine import Engine, EngineConfig
    from .orcamento import BudgetLedger
    from .especialistas import construir_despachante

    ledger = BudgetLedger(
        tokens_max=tokens if tokens > 0 else 5_000_000,
        steps_max=steps if steps > 0 else 100_000,
        segundos_max=segundos if segundos > 0 else None)
    eng = Engine(GrafoBlackex(db),
                 EngineConfig(intervalo_s=2.0),
                 ledger=ledger,
                 modo_worker="fundo",
                 despachante=construir_despachante(None))
    est = eng.rodar(goal_id)
    # o daemon vive ate o loop terminar (goal provado/budget) ou 24h de teto
    teto = time.monotonic() + 24 * 3600
    while est is not None and not est.parada.is_set() \
            and time.monotonic() < teto:
        time.sleep(5)
        goals = eng.g.overview()["goals"]
        if goals and all(g["estado"] == "provado" for g in goals):
            break
        if not ledger.permitido():
            break
    # registra o fim no grafo (o estado fica pro status do chat)
    try:
        Path(db).with_name("engajamento.pid").unlink(missing_ok=True)
    except Exception:
        pass


if __name__ == "__main__":
    main()
