# Blackex vs ARTEX — comparação e plano de paridade

Comparado arquivo por arquivo (server/engine.go, agent/budget.go, agent/planner.go,
agent/worker.go do ARTEX vs blackex_artex/* e a camada de chat do Blackex).
Subagente de prova: 200 turnos, "obtenha acesso total de admin", alvo autorizado.

## A diferença estrutural dos turnos (por que o nosso "acaba cedo")

- **ARTEX**: engajamento é um **processo de fundo** no server. `Engine.Run` cria o
  planner loop + N workers em goroutines (engine.go:1232). Não existe teto de
  turnos — o ciclo é **event-driven**: o planner acorda a cada mudança no grafo
  (canal notify + debounce), workers executam intents, o write-back acorda o
  planner de novo. O que limita é o **orçamento de tokens/dinheiro**
  (`ARTEX_TASK_BUDGET_{TOKENS,TURNS,COST}` — budget.go:236; default 0 = **UNLIMITED**).
  A tarefa só termina quando o goal é provado (ou o orçamento token/custo acaba).
- **Blackex (chat)**: o engajamento roda **dentro da conversa** — cada resposta do
  modelo é 1 turno e `--max-turns` limita a conversa inteira. O modelo também pode
  decidir parar (doutrina: "zero achados é resultado válido"). Resultado: 26-40
  tool calls e fim, quando o ARTEX faria o mesmo trabalho em um run de fundo
  contínuo governado por tokens.

## O que falta (plano de paridade, em ordem de impacto)

1. **Engajamento fora do chat (o maior gap).** O `blackex_start_engagement` liga o
   engine, mas as ações dos workers são locais. Portar o modelo real: cada intent
   despacha um **subagente worker** (com o prompt de papel + 43 ferramentas) em
   segundo plano; o chat só despacha e acompanha (`blackex_engagement_status`,
   `blackex_report`). O worker de fundo não gasta turno do chat.
2. **Budget por tokens, não por turnos.** Portar `BudgetsFromEnv`:
   `BLACKEX_TASK_BUDGET_{TOKENS,TURNS,COST}` (default UNLIMITED tokens) +
   `ARTEX_INTENT_BUDGET_*` por intent. O wrap-up forçado do ARTEX
   (BudgetMarginPercent=5, wrapup ≤ 4 turnos) entra no ledger.
3. **Planner com "round acceptance" obrigatória.** Regra do planner ARTEX: goal
   aberto + nenhum trabalho pronto ⇒ **é obrigado a despachar trabalho útil**
   (0 intents só com motivo legítimo, "fewer is safer" não é motivo). A doutrina
   do Blackex deixa o modelo decidir parar — portar a regra: goal aberto e
   superfície não testada ⇒ despachar.
4. **Coverage ledger/frontier.** O ARTEX mantém o denominador da cobertura
   (assets descobertos × testados). O planner consulta "o que ainda não testei"
   e despacha o próximo intent. Falta no Blackex (o grafo tem assets, mas o
   planner não calcula o frontier).
5. **Wrap-up protocol.** Quando o budget acaba, o ARTEX força um round de
   encerramento que resume tudo provado (PlannerBudgetWrapup, budget.go:674).
   O Blackex termina abruptamente.
6. **Intents agendados (`not_before`).** Esperar janela de tempo = intent com
   not_before (RFC3339) em vez de worker dormindo (planner.go: "Never encode
   waiting as worker sleep").
7. **Steering.** O operador muda o rumo da tarefa viva (`steer_work` do ARTEX) —
   o Blackex tem despacho mas não steering de tarefa em curso.

## Já em paridade (verificado)

- Dois grafos (assets + exploração) com evidência por tráfego — igual.
- Planner/worker separados, write-back imediato — igual.
- Intercept por dano (argv + denylist + ask) — igual (portado do intercept/).
- Egresso mediado (token bucket + backoff) — igual.
- Mutation leases (nunca sleep) — igual.
- Sandbox obrigatória pausando sem fallback — igual (Engine.Run:1232).
- Probes de injeção decididos em código (verify_sqli/timing/batch) — igual.
- CT passiva, report, side question — igual.
