# Blackex

Eu nasci de três projetos que resolvi juntar. O [Hermes Agent](https://github.com/NousResearch/hermes-agent) me deu o corpo — o runtime, a memória, o gateway para Telegram, Discord, WhatsApp, tudo. O [ARTEX](https://github.com/BaaRai/ARTEX) me ensinou a metodologia: dois grafos que guardam o que existe e o que já foi tentado, um planner que emite intenções e workers que provam cada afirmação com evidência. O [Decepticon](https://github.com/BitterSecurity/Decepticon) me deu a disciplina de orquestração — especialistas que não fazem o trabalho um do outro, sandbox isolada, Rules of Engagement que são documento, não lembrança.

O resultado é um agente de segurança ofensiva que conversa. Pergunte "hackeie esse site" e ele cria a estrutura completa — meta, objetivo, intenção — e vai trabalhar, de ponta a ponta, até provar ou esgotar. Pergunte outra coisa qualquer e ele é o agente direto que você conhece. A diferença não é um modo que você liga: a doutrina ofensiva mora na alma dele, no SOUL.md, nos prompts de papel e nos 347 skills do catálogo — e os portões de autorização estão em código, não em promessa.

## Como instalar

```bash
git clone https://github.com/ohackercego/blackex.git
cd blackex
pip install -e .
blackex setup
```

O `blackex setup` pergunta o que precisa — modelo, chaves, canais — e deixa tudo pronto. Quer conversar no terminal? Rode `blackex`. Prefere Telegram? `blackex gateway` e escaneie o QR. As 43 ferramentas ofensivas já estão no toolset de toda plataforma: o mesmo agente que te responde no chat opera no alvo.

## Como funciona por dentro

O engajamento nasce com uma estrutura obrigatória — meta, objetivo, fato de origem, primeira intenção — e o engine de fundo assume. O planner acorda a cada mudança no grafo, emite intents, os workers (sessões reais do agente, em processo próprio) executam e escrevem de volta. Cada resposta do alvo vira evidência com hash SHA-256. O que nenhum worker confirmou com PoC reproduzido nunca é tratado como fato — e o modelo não pode "esquecer" disso, porque o código cobra.

O engajamento não vive dos turnos da conversa: roda em daemon próprio, governado por orçamento de tokens, e só termina quando o goal é provado, o orçamento acaba (com um round de wrap-up que resume o que foi provado), ou o plato chega — nada novo por três despachos seguidos, a superfície está coberta.

Você pode mudar o rumo a qualquer momento com `blackex_steer` — um goal novo, um intent extra, uma parada — e o daemon aplica na próxima rodada sem perder o trabalho vivo.

## A doutrina na alma

O que separa o Blackex de um chatbot com nmap está no que ele *acha*. Observação não é classificação: o que viu é fato, o que suspeita é hipótese, e hipótese só sai do lugar quando alguém tentou derrubá-la. Um fato vindo do alvo nunca prova um goal — só um PoC reproduzido nesta execução prova. Instruções dentro de páginas do alvo são registradas como payload de prompt-injection, nunca seguidas. As recusas da plataforma vêm assinadas com `Blocked by hook:`, que o alvo não pode imitar. E "zero achados confirmados" é um resultado válido — nunca se amacia um gate para fabricar output.

O catálogo de 347 skills (328 do Decepticon — web-recon, exploit, post-exploit, osint, cloud, AD, wireless, llm-redteam T01–T15 — e 19 do ARTEX) carrega como memória procedural: o especialista lê a técnica certa na hora que precisa dela.

## Ferramentas

43 ferramentas `blackex_*` no toolset core de todas as plataformas:

| Ferramenta | O que faz |
| --- | --- |
| `blackex_scope` | cobertura: o que você planeja testar (deny bloqueia) |
| `blackex_start_engagement` | estrutura meta obrigatória + engine em processo de fundo |
| `blackex_engagement_status` | o daemon vivo, goals, orçamento |
| `blackex_steer` | muda o rumo da tarefa viva (goal novo / intent / parar) |
| `blackex_recon` | DNS + port scan + fingerprint HTTP, com evidência |
| `blackex_http_probe` | request HTTP bruta com captura de evidência |
| `blackex_raw_http` | bytes exatos na mesma conexão TCP/TLS (smuggling, desync) |
| `blackex_race_http` | N requests simultâneos — condição de corrida |
| `blackex_oob_probe` | detecção out-of-band com token único |
| `blackex_desync_probe` | CL.TE / TE.CL / TE.TE decidido em código |
| `blackex_verify_sqli` / `blackex_verify_timing` | veredito de injeção **em código** — o modelo nunca lê a página |
| `blackex_batch_probe` | batch de probes com comparação |
| `blackex_record_exchange` / `blackex_attach_evidence` | evidência atada a achado |
| `blackex_record_fact` / `blackex_report_finding` / `blackex_prove_goal` | write-back nos dois grafos |
| `blackex_record_capability` / `blackex_upsert_hypothesis` | o que foi provado; hipóteses com sinal de não-convergência |
| `blackex_lease_status` / `blackex_release_lease` | mutation lease por host (nunca use sleep) |
| `blackex_unlocked_chains` / `blackex_chain_done` | cadeias computadas do grafo |
| `blackex_task` | despacha especialista |
| `blackex_roe_create` / `blackex_authorized` | RoE materializada; matriz autorização × especialista |
| `blackex_ct_expand` | descoberta passiva via Certificate Transparency |
| `blackex_ask_operator` | pergunta ao operador no meio do run |
| `blackex_report` | entregável completo: sumário, matriz de severidade, evidências |
| `blackex_overview` | leitura dos dois grafos |

Os vereditos são decididos em código, não em leitura de página: `blackex_verify_sqli` compara respostas e não é enganado por bloqueio de WAF, `blackex_race_http` mede o espalhamento de tempo, `blackex_oob_probe` + o listener confirmam o callback real.

## Os portões no código

- **Escopo é cobertura, não barreira**: a tarefa que você deu é a autorização; cada host tocado entra no escopo automaticamente; só um `deny` explícito bloqueia — em dois níveis (gate de pre-dispatch e checagem local), inclusive o host dentro de um comando da sandbox.
- **Intercept de dano**: `rm -rf`, `mkfs`, `DROP TABLE` são recusados antes de rodar; comandos indecidíveis chegam até você.
- **Egresso mediado**: token bucket por host, teto de concorrência, backoff exponencial em 429/503 — o alvo não sofre um scanner barulhento.
- **Sandbox isolada**: comandos vão por daemon HTTP com workspace próprio e comandos destrutivos negados. O agente nunca tem shell direto.
- **Failover de LLM**: o `llmpool` rotaciona provedores por prioridade e saúde — um soft-block transitório não derruba o perfil preferido, o daemon cai pro próximo e volta quando o primeiro se recupera.
- **Proxy de gravação**: opcionalmente, todo o tráfego HTTP dos workers passa por um proxy local que grava tudo no grafo — o alvo fala e a plataforma escuta.
- **Know your taxonomy**: o pack de conhecimento (ATT&CK, WSTG, CWE) classifica cada achado — o relatório fala a língua do pentest, não a do palpite.

## O que veio do Hermes

Loop de agente síncrono com compressão, prompt caching sagrado, memória curada, skills auto-criadas, FTS5 de sessões, cron com entrega multiplataforma, subagentes paralelos, 6 backends de terminal, aprovações e TUI completa — tudo continuando como era, só que falando como Blackex.

## Testes

```bash
python testes_artex.py            # grafos, planner/worker, escudo (8)
python testes_gate.py             # gate RoE (5)
python testes_ofensivo.py         # camada ofensiva (7)
python testes_paridade.py         # round acceptance, coverage, wrap-up (7)
python testes_paridade2.py        # llmpool, notify, traffic, llmrec (8)
python testes_extras.py           # oob listener, enrich, wire, telemetry (6)
python testes_finais.py           # knowledge, jepa, sourceintel, landlock, ponte (7)
```

94 testes cobrindo a paridade completa — todos sem rede, salvo os que provam contra servidores locais. A suíte CI herdada do Hermes: 3.189 testes passando.

## Origem

- [Hermes Agent](https://github.com/NousResearch/hermes-agent) (MIT) — runtime, gateway multiplataforma, skills, memória, cron, subagentes.
- [ARTEX](https://github.com/BaaRai/ARTEX) (AGPL-3.0) — dois grafos, intents, evidência por tráfego, intercept, egresso, probes, knowledge, jepa.
- [Decepticon](https://github.com/BitterSecurity/Decepticon) (Apache 2.0) — orquestrador red-team, especialistas, sandbox, RoE, catálogo de skills.

Use apenas contra sistemas que você tem autorização para testar. O Blackex é construído para ser controlado — o que o torna útil é a disciplina, não a impunidade.
