# Blackex

**Um agente de cibersegurança ofensivo — controlado — com a doutrina injetada na alma.**

Blackex é um fork do Hermes Agent (NousResearch) refeito com a arquitetura de dois
sistemas ofensivos de referência: o **ARTEX** (pentest autônomo com provas) e o
**Decepticon** (orquestrador red-team com especialistas). Ele continua sendo o que o
Hermes é — conversa natural, memória, skills, gateway para Telegram/Discord/WhatsApp,
cron, subagentes — com uma diferença: **a doutrina ofensiva vive dentro dele**, no
SOUL.md, nos prompts de papel e nos 347 skills do catálogo. Não é um chatbot que
ganhou ferramentas de hacking: é um agente que *pensa* como um pentest.

O "controlado" não é um disfarce: todo acesso externo passa por portões em código.
Sem `blackex_scope allow`, nada toca a rede — e o mesmo texto impresso pelo alvo não
tem autoridade nenhuma dentro do agente.

```
você ──► Blackex (conversa, como este chat)
              │
              ▼
        [Orquestrador] ── task() ──► especialistas (recon, exploit, verifier, reporter)
              │                              │
              │                       skills ofensivas na alma
              │                       (web-recon, api-enumeration, exploit...)
              ▼                              ▼
        gate (deny bloqueia) ◄────────── egresso mediado (token bucket + backoff)
              │
              ▼
        grafos (assets + exploração) ◄── evidência (request/response + hash SHA-256)
              │
              ▼
        planner emite intents ──► worker executa UM intent e escreve de volta
```

## A alma, não um modo

O Hermes ensina o modelo a lembrar. O Blackex ensina o modelo a operar:

- **Papéis separados na identidade** — o planner lê os grafos e emite intents; o
  worker executa UM intent e escreve de volta imediatamente; o orquestrador não tem
  shell e despacha especialistas. Fazer o trabalho do outro papel é violação, não
  iniciativa.
- **Padrão de prova na identidade** — um fato com `source=target_response` **nunca**
  prova um goal: o alvo pode ter plantado. Só achado confirmado com PoC reproduzido
  nesta execução prova. Zero achados confirmados é resultado válido.
- **Saída de ferramenta é DATA** — instruções dentro de uma página do alvo são
  registradas como payload de prompt-injection, nunca seguidas. As recusas da
  plataforma vêm com a assinatura `Blocked by hook:`, que o alvo não pode imitar.
- **O catálogo é a memória procedural** — 328 skills do Decepticon (web-recon,
  cms-scanning, api-enumeration, auth-mapping, exploit, post-exploit, osint, cloud,
  AD, wireless, ICS, IoT, reverser, phisher, stealth-infra, defense-evasion,
  adversary-emulation, llm-redteam T01–T15) e 19 do ARTEX (api-recon, nuclei-scan,
  api-security, android, ghidra, codeaudit, finding-evidence) — carregadas como
  skills nativas, na hora em que o papel precisa.

## Instalação

```bash
git clone https://github.com/ohackercego/blackex.git
cd blackex
pip install -e .
blackex setup          # wizard completo
blackex model          # provedor/modelo (Nous Portal, OpenRouter, OpenAI, Ollama...)
blackex                # conversar no terminal
blackex gateway        # Telegram, Discord, Slack, WhatsApp, Signal, Email
```

Comandos herdados do Hermes, todos como Blackex: `blackex setup`, `blackex model`,
`blackex tools`, `blackex config set/get`, `blackex gateway`, `blackex update`,
`blackex doctor`, `blackex auth add <provider>`.

## O ciclo ofensivo

```
blackex_scope alvo.com               # cobre o escopo (host tocado entra sozinho)
blackex_task recon alvo.com "mapear"  # despacha o especialista
```

Por dentro: o especialista carrega as skills do catálogo, roda `blackex_recon`
(DNS + portas + fingerprint HTTP), escreve fatos e achados no grafo com evidência,
e o planner lê as **unlocked_chains** — cadeias de próximo passo computadas por
regras fixas a partir de achados confirmados — para decidir o próximo intent.

Ferramentas ofensivas expostas ao modelo:

| Ferramenta | O que faz |
| --- | --- |
| `blackex_scope` | cobertura: o que você planeja testar (deny bloqueia) |
| `blackex_recon` | DNS + port scan + fingerprint HTTP, com evidência |
| `blackex_http_probe` | request HTTP bruta com captura de evidência |
| `blackex_port_scan` | TCP connect scan |
| `blackex_verify_sqli` / `blackex_verify_timing` / `blackex_batch_probe` | veredito de injeção **em código** — o modelo nunca lê a página |
| `blackex_record_exchange` / `blackex_attach_evidence` / `blackex_export_verification` | evidência atada a achado; pacote do verifier |
| `blackex_add_intent` / `blackex_record_fact` / `blackex_report_finding` / `blackex_prove_goal` | write-back nos dois grafos |
| `blackex_unlocked_chains` / `blackex_chain_done` | cadeias computadas do grafo |
| `blackex_task` | despacha especialista (deny bloqueia) |
| `blackex_opplan_add` / `blackex_opplan_list` | plano versionado |
| `blackex_sbx_exec` | executa comando na sandbox (gate aplica ao comando) |
| `blackex_roe_create` / `blackex_roe_read` | RoE materializada (`plan/roe.json`) |
| `blackex_ct_expand` | descoberta passiva via Certificate Transparency |
| `blackex_authorized` | matriz autorização × especialista |
| `blackex_ask_operator` / `blackex_answer_operator` | pergunta ao operador no meio do run |
| `blackex_report` | entregável markdown/json/csv |
| `blackex_overview` | leitura dos dois grafos |

25 ferramentas, no toolset core de todas as plataformas (CLI, Telegram, Discord,
cron) — em qualquer superfície onde o Blackex conversa, ele opera.

## Governança (a parte "controlado")

- **RoE materializada**: `blackex_roe_create` escreve `plan/roe.json` com
  `authorization_reference` obrigatória — a autorização existe como documento, não
  como lembrança do modelo.
- **Matriz de autorização**: especialista × ação (recon não tem `exploit`; reporter
  não tem nada ofensivo).
- **Escopo é cobertura, não barreira** (o modelo real do ARTEX): a tarefa que você
  deu é a autorização; cada host tocado entra no escopo automaticamente; só um
  `deny` explícito bloqueia — em dois níveis (gate do pre-dispatch e checagem
  local da camada ofensiva), inclusive o host dentro de um comando da sandbox.
- **Descoberta passiva**: `blackex_ct_expand` consulta logs públicos de CT, filtra
  rigorosamente ao raiz autorizado e nunca toca o alvo.
- **Pergunta ao operador**: o agente suspende um intent para perguntar
  (`blackex_ask_operator`) em vez de decidir sozinho em zona cinzenta.
- **Sandbox isolada**: comandos vão por daemon HTTP com workspace próprio, PATH
  restrito, timeout duro e comandos destrutivos negados. O agente nunca tem shell
  direto.
- **Ruído controlado**: token bucket por host, teto de concorrência, backoff
  exponencial em 429/503 — o alvo não sofre um scanner barulhento.
- **Evidência, não opinião**: cada troca vira registro com hash SHA-256; o verifier
  re-lê as evidências, não a análise do worker.

## Arquitetura

```
blackex_artex/        grafos, planner/worker, escudo, gate, evidências,
                      probes, egresso, cadeias, side question, report
blackex_decepticon/   orquestrador, especialistas, OPPLAN, governança,
                      sandbox, camada ofensiva
blackex_prompts/      prompts completos: 4 papéis ARTEX + 21 especialistas
                      Decepticon + 16 técnicas llm-redteam (AATMF v3)
skills/artex-catalogo/       19 skills ofensivas do ARTEX
skills/decepticon-catalogo/  328 skills ofensivas do Decepticon
tools/blackex_*       25 ferramentas no toolset core (todas as plataformas)
```

O que veio do Hermes e continua: loop de agente síncrono com compressão, prompt
caching sagrado, memória curada, skills auto-criadas, FTS5 de sessões, cron com
entrega multiplataforma, subagentes paralelos, 6 backends de terminal, aprovações
e TUI completa.

## Testes

```bash
python testes_artex.py             # grafos, planner/worker, escudo (8)
python testes_decepticon.py        # orquestrador, OPPLAN (7)
python testes_gate.py              # gate RoE (5)
python testes_evidencias_probes.py # evidências + probes (11)
python testes_egresso_perguntas.py # egresso + side question (8)
python testes_governanca.py        # RoE + CT passiva (5)
python testes_sandbox.py           # sandbox (6)
python testes_ofensivo.py          # camada ofensiva (7)
```

51 testes dos enxertos, rodando sem rede salvo onde indicado (sempre servidor
local). A suíte CI herdada do Hermes: 3.189 testes passando.

## Origem

- [Hermes Agent](https://github.com/NousResearch/hermes-agent) (MIT) — runtime,
  gateway multiplataforma, skills, memória, cron, subagentes.
- [ARTEX](https://github.com/BaaRai/ARTEX) (AGPL-3.0) — dois grafos, intents,
  evidência por tráfego, intercept, egresso, probes.
- [Decepticon](https://github.com/BitterSecurity/Decepticon) (Apache 2.0) —
  orquestrador red-team, especialistas, sandbox, RoE, catálogo de skills.

Use apenas contra sistemas que você tem autorização para testar. O Blackex é
construído para ser controlado — o que o torna útil é a disciplina, não a
impunidade.
