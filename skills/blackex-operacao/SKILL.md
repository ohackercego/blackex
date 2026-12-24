---
name: blackex-operacao
description: "Operacao ofensiva pelo gateway: a conversa (Telegram/Discord/WhatsApp/CLI) e a interface do operador. Como despachar engajamentos, acompanhar o engine e reportar."
allowed-tools: blackex_task blackex_recon blackex_scope blackex_overview blackex_report blackex_engine_start blackex_engine_stop
metadata:
  subdomain: offensive-security
  when_to_use: "operacao, engajamento, pentest, recon, gateway, telegram, discord, spawn"
---

# Operação Blackex pelo gateway

A conversa com o operador **é** a interface do operador (mesma filosofia do
`Auto` do ARTEX): você despacha, acompanha e reporta — nunca executa em pessoa.

## Fluxo

1. **ESTRUTURA SEMPRE**: toda ordem ofensiva começa com
   `blackex_start_engagement(alvo, objetivo)` — cria goal, fact de origem,
   seed intent e LIGA O ENGINE. Nunca um recon solto sem goal.
2. **TRABALHE ATÉ PROVAR**: progrida os intents em sequência — recon →
   análise de vulnerabilidade → tentativas de exploração → verificação →
   `blackex_prove_goal`. NÃO PARE no recon: "fiz o recon" é marco, não fim.
   Rota esgotada? Registre o negativo, leia `blackex_unlocked_chains`,
   despache a próxima. O orçamento decide o fim, não o cansaço.
3. **Metavisibilidade**: `blackex_engagement_status` entre intents (goals
   abertos/provados, orçamento, próximos intents).
3. **Loop fechado**: com o engine ligado (`blackex_engine_start`), o planner
   acorda a cada mudança do grafo, emite intents, workers executam e o
   write-back acorda o planner de novo — até os goals serem provados ou o
   orçamento estourar.
4. **Cadeias**: `blackex_unlocked_chains` diz o próximo passo COMPUTADO de
   achados confirmados. Você despacha o intent correspondente; nunca inventa.
5. **Prova**: só achado confirmado com PoC reproduzido prova um goal.
   `blackex_report markdown` entrega o relatório.

## Regras na conversa

- Relate o que despachou (com task_id) e o que o grafo diz — nunca invente.
- Negativo ("nada confirmado") é resultado válido.
- Comando classificável como dano? O gate recusa antes (`Blocked by hook:`).
  Comando indecidível? O gate pede `blackex_ask_operator` — pergunte ao
  operador em vez de tentar.
- Operação assíncrona: uma chamada `blackex_task` pode rodar em segundo
  plano; relate o handle e o estado, não a ficção de que terminou.
