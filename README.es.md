<p align="center">
  <a href="https://blackexagent.com/"><img src="assets/banner.png" alt="Blackex Agent" width="100%"></a>
</p>

<h1 align="center">Blackex Agent ☤</h1>

<p align="center">
  <strong>El agente de IA que aprende contigo, de <a href="https://nousresearch.com">Nous Research</a></strong>
</p>

<p align="center">
  <a href="https://blackexagent.com/">blackexagent.com</a> ·
  <a href="https://blackexagent.com/docs/">Documentación</a> ·
  <a href="https://discord.gg/NousResearch">Discord</a> ·
  <a href="LICENSE">MIT</a>
</p>

<p align="center" dir="ltr">
  <a href="https://apps.apple.com/us/app/blackex-by-nous-research/id6807440627"><img src="assets/app-store-badge.svg" height="40" alt="Descarga Blackex Agent para iPhone en el App Store"></a>&nbsp;
  <a href="https://play.google.com/store/apps/details?id=ai.nousresearch.blackex.mobile"><img src="assets/google-play-badge.png" width="134" height="40" alt="Descarga Blackex Agent para Android en Google Play"></a>
</p>

<p align="center" dir="ltr"><a href="README.md">English</a> · <strong>Español</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ur-pk.md">اردو</a></p>

Blackex recuerda tus preferencias, busca en conversaciones anteriores y convierte tareas complejas en habilidades reutilizables. Ejecútalo en tu equipo o en un servidor y continúa la conversación desde el móvil.

<details>
<summary><strong>¿Qué puede hacer Blackex?</strong></summary>

Usa cualquier modelo que quieras — [Nous Portal](https://portal.nousresearch.com), [OpenRouter](https://openrouter.ai) (más de 200 modelos), [NovitaAI](https://novita.ai), [NVIDIA NIM](https://build.nvidia.com) (Nemotron), [Xiaomi MiMo](https://platform.xiaomimimo.com), [z.ai/GLM](https://z.ai), [Kimi/Moonshot](https://platform.moonshot.ai), [MiniMax](https://www.minimax.io), [Hugging Face](https://huggingface.co), OpenAI, o tu propio endpoint. Cambia con `blackex model` — sin cambios de código, sin dependencias.

<table>
<tr><td><b>Una interfaz de terminal real</b></td><td>TUI completa con edición multilínea, autocompletado de comandos, historial de conversaciones, interrupción y redirección, y salida de herramientas en streaming.</td></tr>
<tr><td><b>Vive donde tú vives</b></td><td>Telegram, Discord, Slack, WhatsApp, Signal y CLI — todo desde un único proceso gateway. Transcripción de notas de voz, continuidad de conversación entre plataformas.</td></tr>
<tr><td><b>Un bucle de aprendizaje cerrado</b></td><td>Memoria curada por el agente con recordatorios periódicos. Creación autónoma de habilidades tras tareas complejas. Las habilidades mejoran solas durante el uso. Búsqueda FTS5 de sesiones con resumención por LLM para recuperación entre sesiones. Modelado de usuario dialéctico <a href="https://github.com/plastic-labs/honcho">Honcho</a>. Compatible con el estándar abierto de <a href="https://agentskills.io">agentskills.io</a>.</td></tr>
<tr><td><b>Automatizaciones programadas</b></td><td>Planificador cron integrado con entrega a cualquier plataforma. Informes diarios, copias de seguridad nocturnas, auditorías semanales — todo en lenguaje natural, ejecutándose de forma autónoma.</td></tr>
<tr><td><b>Delega y paraleliza</b></td><td>Lanza subagentes aislados para flujos de trabajo paralelos. Escribe scripts de Python que llaman a herramientas vía RPC, convirtiendo pipelines de múltiples pasos en turnos de coste cero de contexto.</td></tr>
<tr><td><b>Funciona en cualquier lugar, no solo en tu laptop</b></td><td>Seis backends de terminal — local, Docker, SSH, Singularity, Modal y Daytona. Daytona y Modal ofrecen persistencia sin servidor — el entorno de tu agente hiberna cuando está inactivo y se activa bajo demanda, costando casi nada entre sesiones. Ejecútalo en un VPS de $5 o un clúster de GPUs.</td></tr>
<tr><td><b>Listo para investigación</b></td><td>Generación de trayectorias en lote, compresión de trayectorias para entrenar la próxima generación de modelos de llamadas a herramientas.</td></tr>
</table>

</details>

## Instalación rápida

<table dir="ltr">
<tr>
  <td width="33%" align="center" valign="top">
    <a href="https://blackexagent.com/desktop#downloads"><img src="assets/install-desktop.svg" width="32" height="32" alt=""><br><strong>Blackex Desktop</strong></a>
    <p dir="auto">Usa la aplicación en macOS, Windows o Linux.</p>
    <a href="https://blackexagent.com/desktop#downloads"><strong>Descargar Desktop →</strong></a>
  </td>
  <td width="33%" align="center" valign="top">
    <a href="#blackex-cli"><img src="assets/install-cli.svg" width="32" height="32" alt=""><br><strong>Blackex CLI</strong></a>
    <p dir="auto">Trabaja en la terminal, ejecuta scripts o conéctate por SSH.</p>
    <a href="#blackex-cli"><strong>Instalar la CLI →</strong></a>
  </td>
  <td width="33%" align="center" valign="top">
    <a href="https://blackexagent.com/mobile#download"><img src="assets/install-mobile.svg" width="32" height="32" alt=""><br><strong>Blackex Mobile</strong></a>
    <p dir="auto">Continúa la conversación en iPhone o Android.</p>
    <a href="https://blackexagent.com/mobile#download"><strong>Descargar la app →</strong></a>
  </td>
</tr>
</table>

### Blackex CLI

#### Linux, macOS, WSL2

```bash
curl -fsSL https://blackexagent.com/install.sh | bash
```

#### Windows (nativo, PowerShell)

> **Nota:** En Windows nativo, Blackex funciona sin WSL — la CLI, el gateway, la TUI y las herramientas funcionan de forma nativa. Si prefieres usar WSL2, el comando de Linux/macOS de arriba también funciona allí. ¿Encontraste un error? Por favor [crea un issue](https://github.com/NousResearch/blackex/issues).

Ejecuta esto en PowerShell:

```powershell
iex (irm https://blackexagent.com/install.ps1)
```

El instalador de código fuente usa PM para Python 3.14, Node.js, npm, pnpm,
ripgrep, FFmpeg y las dependencias de Python. Si falta Git, descarga el archivo
verificado de Git for Windows en el almacén de Blackex, sin reemplazar el Git
del sistema. MSIX/App Installer es una distribución separada.

> **Android / Termux:** Hay un paquete APT en pruebas para dispositivos aarch64. Incluye Python, Node.js y la TUI. Sigue la [guía de Termux](https://blackexagent.com/docs/getting-started/termux), no el script de instalación para escritorio y servidor.
>
> **Windows:** Windows nativo es totalmente compatible — el comando de PowerShell de arriba instala todo. Si prefieres usar WSL2, el comando de Linux también funciona allí. La instalación nativa de Windows se encuentra en `%LOCALAPPDATA%\blackex`; WSL2 instala en `~/.blackex` como en Linux.

Después de la instalación:

```bash
source ~/.bashrc    # recargar shell (o: source ~/.zshrc)
blackex              # ¡empieza a chatear!
```

---

## Primeros pasos

```bash
blackex              # CLI interactiva — inicia una conversación
blackex model        # Elige tu proveedor y modelo LLM
blackex tools        # Configura qué herramientas están habilitadas
blackex config set   # Establece valores de configuración individuales
blackex gateway      # Inicia el gateway de mensajería (Telegram, Discord, etc.)
blackex setup        # Ejecuta el asistente de configuración completo
blackex claw migrate # Migra desde OpenClaw (si vienes de OpenClaw)
blackex update       # Actualiza a la última versión
blackex doctor       # Diagnostica cualquier problema
```

📖 **[Documentación completa →](https://blackexagent.com/docs/)**

---

## Evita la colección de claves API — Nous Portal

Blackex funciona con cualquier proveedor que quieras — eso no cambiará. Pero si prefieres no recopilar cinco claves API separadas para el modelo, búsqueda web, generación de imágenes, TTS y un navegador en la nube, **[Nous Portal](https://portal.nousresearch.com)** las cubre todas bajo una sola suscripción:

- **Más de 300 modelos** — elige cualquiera con `/model <nombre>`
- **Tool Gateway** — búsqueda web, generación de imágenes (FAL), texto a voz (OpenAI), navegador en la nube (Browser Use), todo enrutado a través de tu suscripción. Sin cuentas adicionales.

Un comando desde una instalación nueva:

```bash
blackex setup --portal
```

Esto te autentica vía OAuth, establece Nous como tu proveedor y activa el Tool Gateway. Comprueba qué está conectado en cualquier momento con `blackex portal info`. Detalles completos en la [página de documentación del Tool Gateway](https://blackexagent.com/docs/user-guide/features/tool-gateway).

Puedes seguir usando tus propias claves por herramienta cuando quieras — el gateway es por backend, no todo o nada.

---

## Referencia rápida: CLI vs Mensajería

Blackex tiene dos puntos de entrada: inicia la interfaz de terminal con `blackex`, o ejecuta el gateway y habla con él desde Telegram, Discord, Slack, WhatsApp, Signal o Email. Una vez en una conversación, muchos comandos de barra son compartidos entre ambas interfaces.

| Acción                              | CLI                                           | Plataformas de mensajería                                                         |
| ----------------------------------- | --------------------------------------------- | --------------------------------------------------------------------------------- |
| Empezar a chatear                   | `blackex`                                      | Ejecuta `blackex gateway setup` + `blackex gateway start`, luego envía un mensaje al bot |
| Nueva conversación                  | `/new` o `/reset`                             | `/new` o `/reset`                                                                 |
| Cambiar modelo                      | `/model [proveedor:modelo]`                   | `/model [proveedor:modelo]`                                                       |
| Establecer personalidad             | `/personality [nombre]`                       | `/personality [nombre]`                                                           |
| Reintentar o deshacer último turno  | `/retry`, `/undo`                             | `/retry`, `/undo`                                                                 |
| Comprimir contexto / ver uso        | `/compress`, `/usage`, `/insights [--days N]` | `/compress`, `/usage`, `/insights [days]`                                         |
| Explorar habilidades                | `/skills` o `/<nombre-habilidad>`             | `/<nombre-habilidad>`                                                             |
| Interrumpir trabajo actual          | `Ctrl+C` o enviar un nuevo mensaje            | `/stop` o enviar un nuevo mensaje                                                 |
| Estado específico de plataforma     | `/platforms`                                  | `/status`, `/sethome`                                                             |

Para las listas de comandos completas, consulta la [guía de CLI](https://blackexagent.com/docs/user-guide/cli) y la [guía del Gateway de Mensajería](https://blackexagent.com/docs/user-guide/messaging).

---

## Documentación

Toda la documentación está en **[blackexagent.com/docs](https://blackexagent.com/docs/)**:

| Sección                                                                                             | Contenido                                                    |
| --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| [Inicio rápido](https://blackexagent.com/docs/getting-started/quickstart)              | Instalar → configurar → primera conversación en 2 minutos   |
| [Uso de CLI](https://blackexagent.com/docs/user-guide/cli)                             | Comandos, atajos de teclado, personalidades, sesiones        |
| [Configuración](https://blackexagent.com/docs/user-guide/configuration)               | Archivo de configuración, proveedores, modelos, todas las opciones |
| [Gateway de Mensajería](https://blackexagent.com/docs/user-guide/messaging)           | Telegram, Discord, Slack, WhatsApp, Signal, Home Assistant   |
| [Seguridad](https://blackexagent.com/docs/user-guide/security)                        | Aprobación de comandos, emparejamiento por DM, aislamiento en contenedor |
| [Herramientas y Toolsets](https://blackexagent.com/docs/user-guide/features/tools)   | Más de 40 herramientas, sistema de toolsets, backends de terminal |
| [Sistema de Habilidades](https://blackexagent.com/docs/user-guide/features/skills)   | Memoria procedimental, Skills Hub, creación de habilidades   |
| [Memoria](https://blackexagent.com/docs/user-guide/features/memory)                   | Memoria persistente, perfiles de usuario, mejores prácticas  |
| [Integración MCP](https://blackexagent.com/docs/user-guide/features/mcp)              | Conecta cualquier servidor MCP para capacidades extendidas   |
| [Programación Cron](https://blackexagent.com/docs/user-guide/features/cron)           | Tareas programadas con entrega a plataforma                  |
| [Archivos de Contexto](https://blackexagent.com/docs/user-guide/features/context-files) | Contexto de proyecto que da forma a cada conversación      |
| [Arquitectura](https://blackexagent.com/docs/developer-guide/architecture)            | Estructura del proyecto, bucle del agente, clases principales |
| [Contribuir](https://blackexagent.com/docs/developer-guide/contributing)              | Configuración de desarrollo, proceso de PR, estilo de código |
| [Referencia de CLI](https://blackexagent.com/docs/reference/cli-commands)             | Todos los comandos y flags                                   |
| [Variables de Entorno](https://blackexagent.com/docs/reference/environment-variables) | Referencia completa de variables de entorno                  |

---

## Migración desde OpenClaw

Si vienes de OpenClaw, Blackex puede importar automáticamente tu configuración, memorias, habilidades y claves API.

**Durante la configuración inicial:** El asistente de configuración (`blackex setup`) detecta automáticamente `~/.openclaw` y ofrece migrar antes de que comience la configuración.

**En cualquier momento después de instalar:**

```bash
blackex plugins install agent-importers  # una vez: OpenClaw, Claude Code, Codex y Cursor
blackex claw migrate              # Migración interactiva (preset completo)
blackex claw migrate --dry-run    # Vista previa de qué se migraría
blackex claw migrate --preset user-data   # Migrar sin secretos
blackex claw migrate --overwrite  # Sobreescribir conflictos existentes
```

Qué se importa:

- **SOUL.md** — archivo de personalidad
- **Memorias** — entradas de MEMORY.md y USER.md
- **Habilidades** — habilidades creadas por el usuario → `~/.blackex/skills/openclaw-imports/`
- **Lista de comandos permitidos** — patrones de aprobación
- **Configuración de mensajería** — configuración de plataformas, usuarios permitidos, directorio de trabajo
- **Claves API** — secretos en lista de permitidos (Telegram, OpenRouter, OpenAI, Anthropic, ElevenLabs)
- **Assets de TTS** — archivos de audio del espacio de trabajo
- **Instrucciones del espacio de trabajo** — AGENTS.md (con `--workspace-target`)

Consulta `blackex claw migrate --help` para todas las opciones, o usa la habilidad `openclaw-migration` para una migración guiada interactiva por el agente con vistas previas de dry-run.

---

## Contribuir

¡Las contribuciones son bienvenidas! Consulta la [Guía de Contribución](CONTRIBUTING.es.md) para la configuración del desarrollo, el estilo de código y el proceso de PR.

La configuración de PM, el entorno de pruebas con Python 3.14 y los comandos
de verificación están en [Development Setup](CONTRIBUTING.md#development-setup).

---

## Comunidad

- 💬 [Discord](https://discord.gg/NousResearch)
- 📚 [Skills Hub](https://agentskills.io)
- 🐛 [Issues](https://github.com/NousResearch/blackex/issues)
- 🔌 [computer-use-linux](https://github.com/avifenesh/computer-use-linux) — Servidor MCP de control de escritorio Linux para Blackex y otros hosts MCP, con árboles de accesibilidad AT-SPI, entrada Wayland/X11, capturas de pantalla y targeting de ventanas del compositor.
- 🔌 [BlackexClaw](https://github.com/AaronWong1999/blackexclaw) — Puente WeChat comunitario: Ejecuta Blackex Agent y OpenClaw en la misma cuenta de WeChat.

---

## Licencia

MIT — ver [LICENSE](LICENSE).

Creado por [Nous Research](https://nousresearch.com).