# BLACKEX — plano de completude vs ARTEX/Decepticon

Estado 24/12/2026. Fork do Hermes com a arquitetura dos dois enxertada.
Repo: https://github.com/ohackercego/blackex (branch main).

## Feito (commits 1..13)
- Renome completo hermes->blackex (codigo, modulos, docs, fixtures, snapshot).
- blackex_artex: dois grafos (assets+exploracao), planner/worker, escopo
  fail-closed, escudo code-owned, gate RoE no pre-dispatch de toda ferramenta,
  especialistas via subagentes reais (delegate_task).
- blackex_decepticon: orquestrador sem shell, especialistas, OPPLAN versionado.
- Prompts completos: 4 papeis do ARTEX + 21 especialistas + 16 tecnicas
  llm-redteam (AATMF v3) do Decepticon.
- Toolset blackex no core de todas as plataformas (cli/telegram/discord/cron).
- SOUL.md com identidade e modelo operacional (aprovado pelo operador).
- 20 testes dos enxertos + CI do Hermes: 3.189 passando (2 falhas de ambiente).

## Falta (prioridade de valor)
### Do ARTEX (Go)
1. traffic/: proxy MITM de gravacao (52 arq) — evidencia por request/response.
   Substituto Python: middleware de tráfego com mitmproxy no enxerto.
2. evidence/: loja de evidencias atada a achados (store.go, exportverify/).
3. verify_sqli / verify_timing / batch_probe: verificacoes decididas em
   codigo (Go compara respostas; o modelo nao le pagina) — portar como tools.
4. egress/: governador de ruido (token bucket por host, backoff 429/503).
5. sidequestion/: pergunta ao operador no meio do run (suspensao de intent).
6. report/: entregaveis markdown/csv/json de achados.
7. llmpool/: rotacao e saude de provedores (o Hermes ja tem; falta o padrao
   de circuito do ARTEX: failover com usage recording).
8. unlocked_chains: cadeias de exploit computadas em codigo a partir do grafo.
### Do Decepticon (Python)
9. roe_materialization.py + provision_roe.py: RoE materializada em artefato.
10. authorization.py: matriz de autorizacao por especialista/acao.
11. graph_registry.py: workflows registrados com hash/version pin.
12. Sandbox Kali (backends/http_sandbox.py): sandbox dedicado com daemon.
13. Neo4j: grafo de ataque + catalogo Skillogy (hoje: sqlite simples).
14. Passivas: passive_discovery.py (OSINT sem tocar o alvo).

## Ordem proposta
1->2->3 (evidencia fim-a-fim: capturar, guardar, provar), depois 4 (brakes de
ruido), 5 (loop humano), 8 (cadeias), 9->10->11 (governanca), 12/13 (infra),
14 (passivas).


## Portado (camadas 2 e 3) - 24/12
- evidencias.py: loja com hash SHA-256 + blobs + exportar_verificacao (verifier re-le evidencia, nao analise) + retencao.
- probes.py: verify_sqli (2 passadas, sem eco, filtered != injecto), verify_timing (delay real), batch_probe (eco e pagina instavel tratados).
- egresso.py: token bucket por host, concorrencia, backoff 429/503 com jitter.
- side_question.py: pergunta ao operador com suspensao; Report markdown/csv/json.
- cadeias.py: unlocked_chains computadas por regras fixas de achados confirmados.
- governanca.py: RoE materializada (plan/roe.json, authorization_reference obrigatoria), matriz de autorizacao especialista x acao, descoberta passiva CT (crt.sh) com filtro rigoroso.
- sandbox.py: sandbox com daemon HTTP (o agente nunca tem shell direto), workspace isolado, PATH restrito, comandos destrutivos negados, timeout duro.
- 25 ferramentas blackex_* no core de todas as plataformas.
- 50 testes dos enxertos passando (artex 8, decepticon 7, gate 5, evidencias+probes 11, egress+perguntas 8, sandbox 6, governanca 5).

## Restante (baixa prioridade)
- Neo4j/Skillogy (grafo de ataque + catalogo) - o sqlite cobre o fluxo completo.
- Worktrees/desktop do Decepticon (fora do escopo do fork CLI).
