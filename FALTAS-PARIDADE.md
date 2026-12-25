# Faltas de paridade ARTEX → Blackex (auditoria de pacotes, 25/12)

## O que falta portar (por impacto)

### 1. llmpool — rotação de provedores com política de saúde (o mais valioso)
O ARTEX mantém uma **cadeia de perfis LLM** com failover: quando um provedor
recusa ou falha, o pool marca a saúde do perfil (soft trip em recusa não derruba
um perfil saudável — llmpool/health.go:200) e cai para o próximo da prioridade.
**Isto resolve o problema do Vyce** (soft-block transitório devolvendo 400/503 por
dezenas de minutos): o Blackex com o pool trocaria de provedor sozinho.
Portar: pool.go + health.go → `blackex_artex/llmpool.py` com perfis do config
(nvidia nemotron, unrestricted deepseek, vyce) e a política de saúde
(softTrip/fail/hardFail + cooldown).

### 2. traffic — proxy de gravação MITM (grava TUDO que os workers falam)
O ARTEX grava o tráfego inteiro da sessão num proxy (traffic/), com replay,
gaps de acesso (access_gaps.go: rotas cujo acesso o tráfego gravado não explica)
e archive. O Blackex grava evidência só das chamadas explícitas (bx_trocas).
Portar: `blackex_artex/trafico.py` — proxy HTTP de gravação que os workers
usam como proxy (HTTP_PROXY), alimentando bx_trocas automaticamente + o
detector de access gaps.

### 3. notify — notificações outbound (canais)
O ARTEX notifica por email/telegram/slack/webhook/dingtalk com máscara de PII
e guardas SSRF. O Blackex tem o gateway (Telegram etc.) mas o **engajamento
em fundo não notifica** o operador quando termina/acha algo confirmado.
Portar: `blackex_artex/notify.py` — no fim do daemon (wrap-up/goal provado),
entrega o relatório pelo gateway (o cron já entrega multiplataforma).

### 4. llmrec — captura do fio cru (usage + wire)
O ARTEX grava o usage por perfil e o fio cru (llmrec/) para auditoria.
O Blackex não registra custo/token por rodada no grafo. Portar: registrar no
ledger (orcamento.py já tem a estrutura) o usage real por rodada.

### 5. report — o formato do entregável
O ARTEX tem report/ (markdown/json/csv com a estrutura do pentest). O Blackex
tem blackex_report básico. Portar: a estrutura completa do relatório
(sumário executivo, matriz de achados com severidade, evidências anexadas,
plano de remediação).

### 6. guard — a fiação de hooks
O ARTEX embute o intercept como hooks no runner (guard/). O Blackex tem o gate
no pre-dispatch + checagem local — falta o wiring no sandbox runner igual.

## O que já está paritário (verificado nesta auditoria)
- Dois grafos + planner/worker + intents + not_before + steering ✓
- Budget por tokens (UNLIMITED) + wrap-up + platô ✓
- Egresso mediado + intercept por dano + gate fail-closed ✓
- Evidência por tráfego + probes em código + CT passiva ✓
- Sandbox required sem fallback + mutation leases ✓
- Skills (ARTEX 19 + Decepticon 328 carregáveis) ✓
- Engine de fundo (daemon + workers LLM reais) ✓
