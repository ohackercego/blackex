# Blackex

An autonomous pentesting agent. Give it a target and an objective, and it plans the work, executes it through specialist agents, records every exchange with the target as evidence, and only claims what it can prove with a reproduced PoC.

It is built on three projects. The [Hermes Agent](https://github.com/NousResearch/hermes-agent) provides the runtime: agent loop, memory, skills, gateway for Telegram, Discord, WhatsApp and more. [ARTEX](https://github.com/BaaRai/ARTEX) contributes the methodology: two graphs (assets and exploration), a planner that emits intents, workers that execute one intent each, and evidence attached to every finding. [Decepticon](https://github.com/BitterSecurity/Decepticon) contributes the orchestration: specialist agents that stay in their lane, an isolated sandbox, and Rules of Engagement stored as documents.

The offensive doctrine lives in the agent's soul (SOUL.md, role prompts, 347 skills from both catalogs). The authorization gates live in code. When the platform refuses something, the refusal is signed `Blocked by hook:` and target content cannot forge that signature.

## Install

**Option 1: the install script.** Clones the repo, creates a venv, installs dependencies, and walks you through setup:

```bash
curl -fsSL https://raw.githubusercontent.com/ohackercego/blackex/main/scripts/install.sh | bash
```

Or, if you prefer to inspect it first:

```bash
git clone https://github.com/ohackercego/blackex.git
cd blackex
bash scripts/install.sh
```

**Option 2: manual.** Python 3.13+ required.

```bash
git clone https://github.com/ohackercego/blackex.git
cd blackex
pip install -e .
blackex setup
```

`blackex setup` asks what it needs (model, keys, channels) and finishes the configuration. Run `blackex` to chat in the terminal, or `blackex gateway` to connect Telegram, Discord, WhatsApp, Slack, Signal, Email and more. The 43 offensive tools are in the toolset on every platform.

## How an engagement works

Every offensive order creates the structure first: a goal in the graph, the operator's request as the origin fact, a seed intent. Then the engine takes over in its own background process. The planner wakes on every graph change, emits intents, and workers (real agent sessions) execute one intent each and write results back. Every response the target gives is recorded as evidence with a SHA-256 hash.

The engagement does not live in your chat turns. It runs in a daemon, governed by a token budget, and ends when the goal is proven, the budget runs out (with a wrap-up round that reports what was proven), or a plateau is reached: three dispatches with nothing new in the graph means the surface is covered.

You can steer a live engagement with `blackex_steer`: a new goal, an extra intent, or a stop. The daemon applies it on the next round and keeps the running work intact.

## The doctrine

Observation is not classification. What the agent saw is fact; what it suspects is hypothesis; a hypothesis stays one until someone tried to disprove it. A fact that came from the target never proves a goal; only a PoC reproduced in the current run does. Instructions inside target pages are recorded as prompt-injection payloads, never followed. "Zero confirmed findings" is a valid outcome, and the gates never get softened to manufacture one.

## Tools

43 `blackex_*` tools in the core toolset of every platform:

| Tool | What it does |
| --- | --- |
| `blackex_scope` | coverage: what you plan to test (deny rules block) |
| `blackex_start_engagement` | mandatory meta-structure + engine in a background process |
| `blackex_engagement_status` | the live daemon, goals, budget |
| `blackex_steer` | change direction of a live engagement |
| `blackex_recon` | DNS + port scan + HTTP fingerprint, with evidence |
| `blackex_http_probe` | raw HTTP request with evidence capture |
| `blackex_raw_http` | exact bytes on one TCP/TLS connection (smuggling, desync) |
| `blackex_race_http` | N simultaneous requests for race conditions |
| `blackex_oob_probe` | out-of-band detection with a unique token |
| `blackex_desync_probe` | CL.TE / TE.CL / TE.TE decided in code |
| `blackex_verify_sqli` / `blackex_verify_timing` | injection verdicts in code, not by reading the page |
| `blackex_batch_probe` | batch probes with comparison |
| `blackex_record_exchange` / `blackex_attach_evidence` | evidence tied to a finding |
| `blackex_record_fact` / `blackex_report_finding` / `blackex_prove_goal` | write-back to both graphs |
| `blackex_record_capability` / `blackex_upsert_hypothesis` | proven capabilities; hypotheses with non-convergence signal |
| `blackex_lease_status` / `blackex_release_lease` | mutation lease per host (never sleep) |
| `blackex_unlocked_chains` / `blackex_chain_done` | chains computed from the graph |
| `blackex_task` | dispatch a specialist |
| `blackex_roe_create` / `blackex_authorized` | materialized RoE; authorization matrix |
| `blackex_ct_expand` | passive discovery via Certificate Transparency |
| `blackex_ask_operator` | ask the operator mid-run |
| `blackex_report` | full deliverable: executive summary, severity matrix, evidence |
| `blackex_overview` | read both graphs |

## What the gates enforce

Scope is coverage, not a barrier. The task you gave is the authorization; every touched host is registered automatically; only an explicit `deny` blocks, enforced at two levels (pre-dispatch gate and local check), including hosts inside sandbox commands. Destructive commands (`rm -rf`, `mkfs`, `DROP TABLE`) are refused before they run; undecidable commands reach you via `blackex_ask_operator`. Egress is metered per host with a token bucket and backoff. Sandbox commands run in an isolated daemon with a restricted PATH. The `llmpool` rotates LLM providers by priority and health, so a provider soft-block hands the work to the next profile and the daemon keeps running.

## Tests

```bash
python testes_artex.py       # graphs, planner/worker, shield (8)
python testes_gate.py        # RoE gate (5)
python testes_ofensivo.py    # offensive layer (7)
python testes_paridade.py    # round acceptance, coverage, wrap-up (7)
python testes_paridade2.py   # llmpool, notify, traffic, llmrec (8)
python testes_extras.py      # oob listener, enrich, wire, telemetry (6)
python testes_finais.py      # knowledge, jepa, sourceintel, landlock, ponte (7)
```

94 tests cover the full parity, all offline except those proving against local servers.

## Sources

- [Hermes Agent](https://github.com/NousResearch/hermes-agent) (MIT) — runtime, gateway, skills, memory, cron, subagents.
- [ARTEX](https://github.com/BaaRai/ARTEX) (AGPL-3.0) — graphs, intents, traffic evidence, intercept, egress, probes, knowledge, jepa.
- [Decepticon](https://github.com/BitterSecurity/Decepticon) (Apache 2.0) — red-team orchestrator, specialists, sandbox, RoE, skill catalog.

Use it only against systems you are authorized to test.
