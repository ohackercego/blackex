# Blackex CLI Reference

Live sources when anything looks stale: `blackex --help`, `blackex <command> --help`,
https://blackexagent.com/docs/reference/cli-commands

### Global Flags

```
blackex [flags] [command]        (no subcommand = interactive chat)

  --version, -V             Show version
  -z, --oneshot PROMPT      One-shot: print ONLY the final response (for scripts/pipes)
  -m MODEL  --provider P    Model/provider override for this invocation
  -t, --toolsets LIST       Comma-separated toolsets for this invocation
  --resume, -r SESSION      Resume session by ID or title
  --continue, -c [NAME]     Resume by name, or most recent session
  --worktree, -w            Isolated git worktree mode (parallel agents)
  --skills, -s SKILL        Preload skills (comma-separate or repeat)
  --profile, -p NAME        Use a named profile
  --yolo                    Skip dangerous command approval
  --tui / --cli             Force the Ink TUI / classic REPL
  --ignore-rules            Skip AGENTS.md/SOUL.md/memory/skill injection
  --safe-mode               Disable ALL customizations (troubleshooting)
  --pass-session-id         Include session ID in system prompt
```

### Chat

```
blackex chat [flags]
  -q, --query TEXT          Single query, non-interactive
  --image PATH              Attach a local image to a single query
  -Q, --quiet               Suppress banner, spinner, tool previews
  --checkpoints             Enable filesystem checkpoints (/rollback)
  --max-turns N             Cap tool-calling iterations
  --source TAG              Session source tag (default: cli)
```
(plus the global flags above)

### Configuration

```
blackex setup [section]      Wizard (model|tts|terminal|gateway|tools|agent)
blackex model                Interactive model/provider picker
blackex fallback [add|remove|list]  Fallback provider chain
blackex config [show|edit|get|set|unset|path|env-path|check|migrate]
blackex login / logout       OAuth sign-in / clear stored auth
blackex doctor [--fix]       Check dependencies and config
blackex status [--full]      Component summary (--full: every section)
```

### Tools & Skills

```
blackex tools [list|enable NAME|disable NAME]   Per-platform toolsets (curses UI with no args)

blackex skills list|browse|search QUERY|inspect ID
blackex skills install ID    Hub identifier OR a direct https://…/SKILL.md URL
blackex skills config        Enable/disable skills per platform
blackex skills check|update|uninstall|publish PATH
blackex skills tap add REPO  Add a GitHub repo as a skill source
blackex bundles              Skill bundles (one /<name> alias loads several skills)
```

### MCP Servers

```
blackex mcp add NAME (--url or --command) | remove | list | test NAME
blackex mcp add NAME --url URL --auth oauth   Remote server with OAuth sign-in
blackex mcp configure NAME             Toggle tool selection
blackex mcp-serve                      Run Blackex as an MCP server (mcp-serve plugin)
```
Details (transport, tool discovery): `references/native-mcp.md`.

### Gateway (Messaging Platforms)

```
blackex gateway run|install|start|stop|restart|status|setup
```

20+ platforms: Telegram, Discord, Slack, WhatsApp (Baileys + Business Cloud API), iMessage (Photon — `blackex photon setup`), Signal, Email, SMS, Matrix, Mattermost, Teams, LINE, SimpleX, ntfy, Google Chat, Home Assistant, DingTalk, Feishu, WeCom, Weixin, API Server, Webhooks. Open WebUI connects via the API Server adapter. Most adapters ship under `plugins/platforms/`.
Docs: https://blackexagent.com/docs/user-guide/messaging/

### Sessions

```
blackex sessions list|browse|rename ID TITLE|delete ID|export OUT|prune|stats
```

### Cron / Webhooks

```
blackex cron list|create SCHED|edit ID|pause|resume|run ID|remove|status
    Schedules: '30m', 'every 2h', '0 9 * * *', ISO timestamp
blackex webhook subscribe NAME|list|remove NAME|test NAME
```
Webhook payloads/routes: `references/webhooks.md`.

### Profiles

```
blackex profile list|create NAME (--clone|--clone-all|--clone-from)|use|show|delete
blackex profile rename A B | alias NAME | export NAME | import FILE
blackex profile migrate-identity A B   Retry a completed rename's session/routing identity migration
```

### Credentials & Pools

```
blackex auth                 Interactive credential manager
blackex auth add [PROVIDER]  Add OAuth or API-key credential (nous, openai-codex, qwen-oauth, …)
blackex auth list|remove P IDX|reset PROVIDER|status
```
Multiple credentials per provider form a pool that rotates automatically and skips exhausted keys.

### Other

```
blackex desktop / gui        Native desktop app
blackex dashboard            Web admin panel + embedded chat (--stop / --status)
blackex proxy                OpenAI-compatible local proxy backed by an OAuth provider
blackex portal               Quick setup / sign in via Nous Portal
blackex kanban <verb>        Multi-agent work-queue board
blackex project              Named multi-folder workspaces (see references/projects-and-folders.md)
blackex skin list|use|set    Switch/tweak skins (see references/themes.md)
blackex pets <verb>          Pet mascots (see references/petdex.md)
blackex memory setup|status|off|reset   Memory provider
blackex secrets bitwarden|onepassword   External secret stores
blackex moa                  Mixture-of-Agents slots
blackex hooks / security / backup / import / checkpoints / console
blackex logs [-f] [errors]   View agent/error logs
blackex send                 One-off message through a gateway platform
blackex pairing / plugins / insights / journey / computer-use
blackex acp                  ACP server (IDE integration)
blackex completion bash|zsh|fish
blackex update / uninstall
```

Plugin- and provider-supplied subcommands (e.g. `blackex photon setup`) only appear once their plugin is installed/active. Importing from OpenClaw, Claude Code, Codex CLI or Cursor (`blackex import-agent <agent>`, plus the older `blackex claw migrate|cleanup`) comes from the `agent-importers` plugin; a fresh `blackex setup` that finds one of those agents offers to install it.

### Where to Find Things

| Looking for... | Location |
|---|---|
| Config options | `blackex config edit` · [Configuration docs](https://blackexagent.com/docs/user-guide/configuration) |
| Tools / toolsets | `blackex tools list` · [Tools reference](https://blackexagent.com/docs/reference/tools-reference) |
| Skills catalog | `blackex skills browse` · [Skills catalog](https://blackexagent.com/docs/reference/skills-catalog) |
| Provider setup | `blackex model` · [Providers guide](https://blackexagent.com/docs/integrations/providers) |
| Env variables | `blackex config env-path` · [Env vars reference](https://blackexagent.com/docs/reference/environment-variables) |
| Gateway logs | `~/.blackex/logs/gateway.log` (or `blackex logs`) |
| Sessions | `blackex sessions browse` (reads state.db) |
