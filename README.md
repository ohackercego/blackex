<p align="center">
  <a href="https://blackexagent.com/"><img src="assets/banner.png" alt="Blackex Agent" width="100%"></a>
</p>

<h1 align="center">Blackex Agent ☤</h1>

<p align="center">
  <strong>The self-improving AI agent from <a href="https://nousresearch.com">Nous Research</a></strong>
</p>

<p align="center">
  <a href="https://blackexagent.com/">blackexagent.com</a> ·
  <a href="https://blackexagent.com/docs/">Docs</a> ·
  <a href="https://discord.gg/NousResearch">Discord</a> ·
  <a href="LICENSE">MIT</a>
</p>

<p align="center" dir="ltr">
  <a href="https://apps.apple.com/us/app/blackex-by-nous-research/id6807440627"><img src="assets/app-store-badge.svg" height="40" alt="Download Blackex Agent for iPhone on the App Store"></a>&nbsp;
  <a href="https://play.google.com/store/apps/details?id=ai.nousresearch.blackex.mobile"><img src="assets/google-play-badge.png" width="134" height="40" alt="Get Blackex Agent for Android on Google Play"></a>
</p>

<p align="center" dir="ltr"><strong>English</strong> · <a href="README.es.md">Español</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ur-pk.md">اردو</a></p>

Blackex remembers your preferences, searches past conversations, and turns complex tasks into reusable skills. Run it on your laptop or a server and pick up the conversation from your phone.

<details>
<summary><strong>What can Blackex do?</strong></summary>

Use any model you want — [Nous Portal](https://portal.nousresearch.com), OpenRouter, OpenAI, your own endpoint, and [many others](https://blackexagent.com/docs/integrations/providers). Switch with `blackex model` — no code changes, no lock-in.

<table>
<tr><td><b>A real terminal interface</b></td><td>Full TUI with multiline editing, slash-command autocomplete, conversation history, interrupt-and-redirect, and streaming tool output.</td></tr>
<tr><td><b>Lives where you do</b></td><td>Telegram, Discord, Slack, WhatsApp, Signal, and CLI — all from a single gateway process. Voice memo transcription, cross-platform conversation continuity.</td></tr>
<tr><td><b>A closed learning loop</b></td><td>Agent-curated memory with periodic nudges. Autonomous skill creation after complex tasks. Skills self-improve during use. FTS5 session search with LLM summarization for cross-session recall. <a href="https://github.com/plastic-labs/honcho">Honcho</a> dialectic user modeling. Compatible with the <a href="https://agentskills.io">agentskills.io</a> open standard.</td></tr>
<tr><td><b>Scheduled automations</b></td><td>Built-in cron scheduler with delivery to any platform. Daily reports, nightly backups, weekly audits — all in natural language, running unattended.</td></tr>
<tr><td><b>Delegates and parallelizes</b></td><td>Spawn isolated subagents for parallel workstreams. In Desktop, choose their provider, model, and limits under Settings → Model → Subagents, then Apply the complete route. Write Python scripts that call tools via RPC, collapsing multi-step pipelines into zero-context-cost turns.</td></tr>
<tr><td><b>Runs anywhere, not just your laptop</b></td><td>Six built-in terminal backends — local, Docker, SSH, Modal, Daytona, and Vercel Sandbox — plus plugin backends such as Singularity/Apptainer. Daytona and Modal offer serverless persistence — your agent's environment hibernates when idle and wakes on demand, costing nearly nothing between sessions. Run it on a $5 VPS or a GPU cluster.</td></tr>
<tr><td><b>Research-ready</b></td><td>Batch trajectory generation, trajectory compression for training the next generation of tool-calling models.</td></tr>
</table>

</details>

## Quick Install

<table dir="ltr">
<tr>
  <td width="33%" align="center" valign="top">
    <a href="https://blackexagent.com/desktop#downloads"><img src="assets/install-desktop.svg" width="32" height="32" alt=""><br><strong>Blackex Desktop</strong></a>
    <p dir="auto">Use the app on macOS, Windows, or Linux.</p>
    <a href="https://blackexagent.com/desktop#downloads"><strong>Download Desktop →</strong></a>
  </td>
  <td width="33%" align="center" valign="top">
    <a href="#blackex-cli"><img src="assets/install-cli.svg" width="32" height="32" alt=""><br><strong>Blackex CLI</strong></a>
    <p dir="auto">Work in a terminal, run scripts, or connect over SSH.</p>
    <a href="#blackex-cli"><strong>Install the CLI →</strong></a>
  </td>
  <td width="33%" align="center" valign="top">
    <a href="https://blackexagent.com/mobile#download"><img src="assets/install-mobile.svg" width="32" height="32" alt=""><br><strong>Blackex Mobile</strong></a>
    <p dir="auto">Continue a conversation on iPhone or Android.</p>
    <a href="https://blackexagent.com/mobile#download"><strong>Get the app →</strong></a>
  </td>
</tr>
</table>

### Blackex CLI

#### Linux, macOS, WSL2

```bash
curl -fsSL https://blackexagent.com/install.sh | bash
```

#### Windows (native, PowerShell)

> **Heads up:** Native Windows runs Blackex without WSL — CLI, gateway, TUI, and tools all work natively. If you'd rather use WSL2, the Linux/macOS one-liner above works there too. Found a bug? Please [file issues](https://github.com/NousResearch/blackex/issues).

Run this in PowerShell:

```powershell
iex (irm https://blackexagent.com/install.ps1)
```

The source installer delegates Python 3.14, Node.js, npm, pnpm, ripgrep, FFmpeg,
and Python dependencies to PM. If Git is absent, it stages the verified Git
for Windows archive in Blackex' tool store. It does not replace your system Git.
See [installation methods](https://blackexagent.com/docs/getting-started/installation)
for the separate MSIX/App Installer package and its update ownership.

> **Android / Termux:** A signed APT repository is available for aarch64 devices, with a `stable` channel (tagged releases) and a prerelease `canary` channel. The package includes Python, Node.js, and the TUI. Use the [Termux guide](https://blackexagent.com/docs/getting-started/termux), not the desktop/server installer script.
>
> **Windows:** Native Windows is fully supported — the PowerShell one-liner above installs everything. If you'd rather use WSL2, the Linux command works there too. Native Windows install lives under `%LOCALAPPDATA%\blackex`; WSL2 installs under `~/.blackex` as on Linux.

After installation:

```bash
source ~/.bashrc    # reload shell (or: source ~/.zshrc)
blackex              # start chatting!
```

### Troubleshooting

#### Windows Defender or antivirus flags `uv.exe` as malware

If your antivirus (Bitdefender, Windows Defender, etc.) quarantines `uv.exe` from the Blackex `bin` folder (`%LOCALAPPDATA%\blackex\bin\uv.exe`), this is a **false positive**. The file is Astral's `uv` — the Rust Python package manager Blackex bundles to manage its Python environment. ML-based antivirus engines commonly flag unsigned Rust binaries that download and install packages.

**To verify your copy is authentic:**

```powershell
# Install GitHub CLI if needed
winget install --id GitHub.cli

# Login to GitHub
gh auth login

# Run verification
$uv = "$env:LOCALAPPDATA\blackex\bin\uv.exe"
$ver = (& $uv --version).Split(' ')[1]
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$zip = "$env:TEMP\uv.zip"
Invoke-WebRequest "https://github.com/astral-sh/uv/releases/download/$ver/uv-x86_64-pc-windows-msvc.zip" -OutFile $zip -UseBasicParsing
gh attestation verify $zip --repo astral-sh/uv
Expand-Archive $zip "$env:TEMP\uv_x" -Force
(Get-FileHash "$env:TEMP\uv_x\uv.exe").Hash -eq (Get-FileHash $uv).Hash
```

If attestation says "Verification succeeded" and the last line prints `True`, you're good.

**To whitelist Blackex:**
- **Windows Defender:** Run PowerShell as Admin → `Add-MpPreference -ExclusionPath "$env:LOCALAPPDATA\blackex\bin"`
- **Bitdefender:** Add an exception in the Bitdefender console (Protection > Antivirus > Settings > Manage Exceptions)
- Whitelist the **folder**, not the file hash — Blackex updates `uv` and the hash changes every version

For more context, see the upstream Astral reports: [astral-sh/uv#13553](https://github.com/astral-sh/uv/issues/13553), [astral-sh/uv#15011](https://github.com/astral-sh/uv/issues/15011), [astral-sh/uv#10079](https://github.com/astral-sh/uv/issues/10079).

---

## Getting Started

```bash
blackex              # Interactive CLI — start a conversation
blackex model        # Choose your LLM provider and model
blackex tools        # Configure which tools are enabled
blackex config set   # Set individual config values
blackex config get   # Print individual config values
blackex gateway      # Start the messaging gateway (Telegram, Discord, etc.)
blackex setup        # Run the full setup wizard (configures everything at once)
blackex update       # Update to the latest version
blackex doctor       # Diagnose any issues
```

📖 **[Full documentation →](https://blackexagent.com/docs/)**

---

## Skip the API-key collection — Nous Portal

Blackex works with whatever provider you want — that's not changing. But if you'd rather not collect five separate API keys for the model, web search, image generation, TTS, and a cloud browser, **[Nous Portal](https://portal.nousresearch.com)** covers all of them under one subscription:

- **300+ models** — pick any of them with `/model <name>`
- **Tool Gateway** — web search, image generation (FAL), text-to-speech (OpenAI), cloud browser (Browser Use), all routed through your sub. No extra accounts.

One command from a fresh install:

```bash
blackex setup --portal
```

That logs you in via OAuth, sets Nous as your provider, and turns on the Tool Gateway. Check what's wired up any time with `blackex portal info`. Full details on the [Tool Gateway docs page](https://blackexagent.com/docs/user-guide/features/tool-gateway).

You can still bring your own keys per-tool whenever you want — the gateway is per-backend, not all-or-nothing.

---

## CLI vs Messaging Quick Reference

Blackex has two entry points: start the terminal UI with `blackex`, or run the gateway and talk to it from Telegram, Discord, Slack, WhatsApp, Signal, or Email. Once you're in a conversation, many slash commands are shared across both interfaces.

| Action                         | CLI                                           | Messaging platforms                                                              |
| ------------------------------ | --------------------------------------------- | -------------------------------------------------------------------------------- |
| Start chatting                 | `blackex`                                      | Run `blackex gateway setup` + `blackex gateway start`, then send the bot a message |
| Start fresh conversation       | `/new` or `/reset`                            | `/new` or `/reset`                                                               |
| Change model                   | `/model [provider:model]`                     | `/model [provider:model]`                                                        |
| Set a personality              | `/personality [name]`                         | `/personality [name]`                                                            |
| Retry or undo the last turn    | `/retry`, `/undo`                             | `/retry`, `/undo`                                                                |
| Compress context / check usage | `/compress`, `/usage`, `/insights [--days N]` | `/compress`, `/usage`, `/insights [days]`                                        |
| Browse skills                  | `/skills` or `/<skill-name>`                  | `/<skill-name>`                                                                  |
| Interrupt current work         | `Ctrl+C` or send a new message                | `/stop` or send a new message                                                    |
| Platform-specific status       | `/platforms`                                  | `/status`, `/sethome`                                                            |

For the full command lists, see the [CLI guide](https://blackexagent.com/docs/user-guide/cli) and the [Messaging Gateway guide](https://blackexagent.com/docs/user-guide/messaging).

---

## Documentation

All documentation lives at **[blackexagent.com/docs](https://blackexagent.com/docs/)**:

| Section                                                                                             | What's Covered                                             |
| --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| [Quickstart](https://blackexagent.com/docs/getting-started/quickstart)                 | Install → setup → first conversation in 2 minutes          |
| [CLI Usage](https://blackexagent.com/docs/user-guide/cli)                              | Commands, keybindings, personalities, sessions             |
| [Configuration](https://blackexagent.com/docs/user-guide/configuration)                | Config file, providers, models, all options                |
| [Messaging Gateway](https://blackexagent.com/docs/user-guide/messaging)                | Telegram, Discord, Slack, WhatsApp, Signal, Home Assistant |
| [Security](https://blackexagent.com/docs/user-guide/security)                          | Command approval, DM pairing, container isolation          |
| [Tools & Toolsets](https://blackexagent.com/docs/user-guide/features/tools)            | 40+ tools, toolset system, terminal backends               |
| [Skills System](https://blackexagent.com/docs/user-guide/features/skills)              | Procedural memory, Skills Hub, creating skills             |
| [Memory](https://blackexagent.com/docs/user-guide/features/memory)                     | Persistent memory, user profiles, best practices           |
| [MCP Integration](https://blackexagent.com/docs/user-guide/features/mcp)               | Connect any MCP server for extended capabilities           |
| [Cron Scheduling](https://blackexagent.com/docs/user-guide/features/cron)              | Scheduled tasks with platform delivery                     |
| [Context Files](https://blackexagent.com/docs/user-guide/features/context-files)       | Project context that shapes every conversation             |
| [Architecture](https://blackexagent.com/docs/developer-guide/architecture)             | Project structure, agent loop, key classes                 |
| [Contributing](https://blackexagent.com/docs/developer-guide/contributing)             | Development setup, PR process, code style                  |
| [CLI Reference](https://blackexagent.com/docs/reference/cli-commands)                  | All commands and flags                                     |
| [Environment Variables](https://blackexagent.com/docs/reference/environment-variables) | Complete env var reference                                 |

---

## Migrating from OpenClaw or another agent

If you're coming from OpenClaw, Claude Code, Codex CLI or Cursor, Blackex can import your settings, memories and skills (and, for OpenClaw, API keys when you ask for them).

**During setup:** `blackex setup` asks whether to import from another agent, pre-selects the ones it finds (`~/.openclaw`, `~/.claude`, `~/.codex`, `~/.cursor`), installs the official `agent-importers` plugin and runs the import with a preview first.

**Anytime after install:**

```bash
blackex plugins install agent-importers          # once per profile
blackex import-agent openclaw                    # interactive migration (full preset)
blackex import-agent openclaw --dry-run          # preview what would be migrated
blackex import-agent openclaw --migrate-secrets  # also bring allowlisted API keys
blackex import-agent claude-code                 # or codex / cursor
```

What gets imported from OpenClaw:

- **SOUL.md** — persona file
- **Memories** — MEMORY.md and USER.md entries
- **Skills** — user-created skills → `~/.blackex/skills/openclaw-imports/`
- **Command allowlist** — approval patterns
- **Messaging settings** — platform configs, allowed users, working directory
- **API keys** — allowlisted secrets (Telegram, OpenRouter, OpenAI, Anthropic, ElevenLabs), only with `--migrate-secrets`
- **TTS assets** — workspace audio files
- **Workspace instructions** — AGENTS.md (with `--workspace-target`)

`blackex claw migrate` still works as the older spelling. See the [OpenClaw migration guide](https://blackexagent.com/docs/guides/migrate-from-openclaw) and [Import from Other Agents](https://blackexagent.com/docs/user-guide/import-from-other-agents).

---

## Contributing

We welcome contributions! See the [Contributing Guide](https://blackexagent.com/docs/developer-guide/contributing) for development setup, code style, and PR process.

Start with the [PM developer workflow](apps/docs/content/en/reference/package-management.md#developer-workflow)
for activation, daily use, dependency changes, and leaving the environment.
[Development Setup](CONTRIBUTING.md#development-setup) covers the separate test environment and verification commands.

---

## Community

- 💬 [Discord](https://discord.gg/NousResearch)
- 📚 [Skills Hub](https://agentskills.io)
- 🐛 [Issues](https://github.com/NousResearch/blackex/issues)
- 🔌 [computer-use-linux](https://github.com/avifenesh/computer-use-linux) — Linux desktop-control MCP server for Blackex and other MCP hosts, with AT-SPI accessibility trees, Wayland/X11 input, screenshots, and compositor window targeting.
- 🔌 [BlackexClaw](https://github.com/AaronWong1999/blackexclaw) — Community WeChat bridge: Run Blackex Agent and OpenClaw on the same WeChat account.

---

## License

MIT — see [LICENSE](LICENSE).

**Forks & third-party credentials:** Open-source forks and redistributions of Blackex Agent need their own Google Cloud OAuth client and must not reuse Nous Research's Client ID. A fork's own client will not get Connect with Gemini access unless Google approves it.

Built by [Nous Research](https://nousresearch.com).