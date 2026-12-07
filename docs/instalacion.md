# Instalación

> Todo lo necesario para instalar el entorno a mano en Windows, Mac o Linux, y qué hace cada paso del instalador.

[← Volver al README](../README.md)

## Instalación en Windows (paso a paso, a mano)

Pensado para que lo siga cualquier persona que esté ayudando, sin Claude. Tarda
unos 15 minutos, casi todo en descargas.

**Antes de empezar:** una cuenta de Claude (la misma de la Mac) e internet. No
hace falta abrir nada como administrador; Windows puede pedir permiso
(ventana azul de «¿Permitir cambios?») al instalar Git y Node.js: hay que
aceptar.

1. **Abrir PowerShell.** Botón Inicio → escribir `PowerShell` → abrir «Windows
   PowerShell» (la normal, no «como administrador»).

2. **Instalar Git** (si no está; para bajar el repo). Escribir y pulsar Enter:

   ```powershell
   winget install --id Git.Git -e --source winget
   ```

   Al terminar, **cerrar PowerShell y abrirlo de nuevo** para que reconozca `git`.

3. **Bajar el repo:**

   ```powershell
   cd $env:USERPROFILE
   git clone https://github.com/jpcruz88/claude-code-entorno.git
   cd claude-code-entorno
   ```

   > Si en vez de `git clone` se descarga el ZIP desde GitHub, después de
   > descomprimirlo hay que correr `Get-ChildItem -Recurse | Unblock-File` dentro de
   > la carpeta; si no, Windows bloquea los scripts descargados.

4. **Ver primero qué va a hacer** (no cambia nada):

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\instalar.ps1 -Simular
   ```

5. **Instalar:**

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\instalar.ps1
   ```

   - Instala con `winget` lo que falte: Git for Windows, Node.js LTS, Python 3,
     jq y uv.
   - Instala unas 48 skills de terceros sin auditar (ver [Skills](configuracion.md#skills)). En una
     computadora del trabajo conviene instalar sin ellas: añadir `-SinSkills` al
     final del comando.
   - Si después de instalar Python dice que no lo encuentra, cerrar PowerShell,
     abrirlo otra vez y repetir este paso (no se duplica nada).
   - Pide la **clave de Context7** si no existe (se saca gratis en
     <https://context7.com/dashboard>). Se puede pulsar Enter y ponerla después
     con este comando, que la pide sin dejarla en el historial:

     ```powershell
     [Environment]::SetEnvironmentVariable('CONTEXT7_API_KEY', (Read-Host 'Clave de Context7'), 'User')
     ```

     Con `-NoInteractivo` (o si no hay una consola que pueda contestar, como
     cuando lo corre un agente) no la pide: avisa y explica cómo ponerla después.

6. **Si no estaba Claude Code**, el instalador lo dice. Instalarlo con:

   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```

   y repetir el paso 5 (para los plugins y los MCP).

7. **Abrir Claude Code:** cerrar PowerShell, abrir uno nuevo, escribir `claude` e
   iniciar sesión con la cuenta.

8. **Comprobar:**
   - Abajo debe verse la línea de estado (modelo · carpeta · ctx …).
   - `/plugin` → `superpowers` instalado.
   - `/mcp` → `context7` y `codebase-memory-mcp` conectados.
   - `/hooks` → `guardias.py` en *PreToolUse*.
   - Pedirle a Claude «corre `taskkill /IM notepad.exe`»: debe responder que el hook
     lo bloqueó.

9. **Claude in Chrome** (opcional): instalar la extensión «Claude» desde la Chrome
   Web Store e iniciar sesión. No lleva configuración en este repo.

### Opciones de `instalar.ps1`

| Opción | Para qué |
|---|---|
| `-Simular` | Muestra lo que haría, sin cambiar nada. |
| `-NoInteractivo` | No pregunta nada (para agentes y scripts): si falta la clave de Context7, la omite y explica cómo ponerla después. Se activa solo si no hay una consola que pueda contestar (entrada redirigida o `powershell -NonInteractive`). |
| `-SinCodebaseMemory` | No instala codebase-memory-mcp ni sus hooks. |
| `-SinSkills` | No instala las skills (son código de terceros; ver [Skills](configuracion.md#skills)). |
| `-SinMods` | No instala los mods de `mods/` (por omisión sí). |
| `-SaltarAvisoPermisos` | Agrega `skipDangerousModePermissionPrompt` (ver [Ajuste opcional](configuracion.md#ajuste-opcional-saltar-el-aviso-de-permisos)). Apagado si no lo pones. |

### Detalles de Windows que conviene saber

- Claude Code usa **Git Bash** para correr la línea de estado y los hooks. Por eso
  se instala Git for Windows. Si Git quedó en un lugar raro, el instalador guarda
  su ruta en `settings.json` como `env.CLAUDE_CODE_GIT_BASH_PATH`.
- En Windows, Claude también tiene la herramienta **PowerShell**; por eso el hook
  vigila `Bash|PowerShell`.
- Los hooks de Python se lanzan con `py -3` (el lanzador oficial de Python). Si no
  existe, con `python`.
- Las skills se **copian** (`--copy`) en lugar de enlazarse: en Windows los enlaces
  simbólicos piden permisos especiales.
- `codebase-memory-mcp` sí tiene versión para Windows (x64 y ARM). Microsoft
  Defender a veces lo marca por error como `Trojan:Script/Wacatac.B!ml`; su autor
  lo documenta como falso positivo. Si la empresa lo bloquea, usar
  `-SinCodebaseMemory`.

---

## Instalación en Mac (u otra computadora con macOS o Linux)

```bash
git clone https://github.com/jpcruz88/claude-code-entorno.git
cd claude-code-entorno
./instalar.sh --simular   # ver qué haría
./instalar.sh             # instalar
```

- En Mac instala lo que falte con **Homebrew** (git, node, python, jq, uv y, para
  herdr, herdr, lazygit, btop, Ghostty y la fuente JetBrains Mono Nerd Font; además,
  eza, bat, zoxide, fzf, atuin y Stats). Si no hay Homebrew, explica cómo ponerlo.
- En Linux usa `apt-get` (pide `sudo`). La versión de Node.js de apt suele ser
  vieja: si avisa, instalar Node.js LTS desde <https://nodejs.org>.
- Opciones:

  | Opción | Para qué |
  |---|---|
  | `--simular` | Muestra lo que haría, sin cambiar nada. |
  | `--no-interactivo` | No pregunta nada (para agentes y scripts): si falta la clave de Context7, la omite y explica cómo ponerla después. Se activa solo si la entrada no es una terminal. En Linux usa `sudo -n`, que falla en vez de esperar una contraseña. |
  | `--sin-codebase-memory` | No instala codebase-memory-mcp ni sus hooks. |
  | `--sin-skills` | No instala las skills de terceros (ver [Skills](configuracion.md#skills)). |
  | `--sin-mods` | No instala los mods de `mods/` (por omisión sí). |
  | `--saltar-aviso-permisos` | Ver [Ajuste opcional](configuracion.md#ajuste-opcional-saltar-el-aviso-de-permisos). Además pone `export CLAUDE_RESUME_SALTAR_PERMISOS=1` en tu `.zshrc` o `.bashrc`: `claude --resume <id>` reanuda la sesión con bypass. Apagado si no lo pones. |
  | `--sin-herdr` | No instala herdr, su config, su skill ni sus plugins, ni Ghostty. |
  | `--sin-ghostty` | No instala Ghostty ni su config (herdr sí). |
  | `--sin-plugins-herdr` | No instala los plugins de herdr (el de Telegram). |
  | `--sin-terminal` | No instala eza, bat, zoxide, fzf ni atuin, ni su archivo para la terminal. |
  | `--sin-nvim` | No instala Neovim ni su config (`nvim/`). |
  | `--sin-stats` | Solo macOS: no instala Stats, el monitor de la barra de menú. |
  | `--servidor` | Solo macOS: la Mac nunca duerme, se enciende sola tras un corte de luz y abre Ghostty al iniciar sesión (ver [Modo servidor](herramientas.md#modo-servidor)). Apagado si no lo pones. |

- Clave de Context7: la pide y ofrece guardarla en `~/.zshrc` (o `~/.bashrc`).
  A mano: `echo "export CONTEXT7_API_KEY='<tu-clave>'" >> ~/.zshrc`.

---

## Qué hace cada instalador, en orden

1. **Avisa si la empresa tiene políticas de Claude Code** (managed settings). Las
   busca en las rutas oficiales:
   - Windows: `C:\Program Files\ClaudeCode\managed-settings.json` (y
     `managed-settings.d\`, `managed-mcp.json`), y en el registro
     `HKLM\SOFTWARE\Policies\ClaudeCode` y `HKCU\SOFTWARE\Policies\ClaudeCode`.
   - Mac: `/Library/Application Support/ClaudeCode/` y el perfil
     `com.anthropic.claudecode` en `/Library/Managed Preferences/`.
   - Linux: `/etc/claude-code/`.
2. Instala los programas que falten.
3. Instala **codebase-memory-mcp** con su instalador oficial, si falta, en una
   versión fija (`v0.12.0`, no la rama en desarrollo).
4. Pide la clave de Context7, si falta (en modo no interactivo no la pide: avisa
   y explica cómo ponerla después).
5. Copia reglas, hook, línea de estado y comandos (`claude/commands/`) a la carpeta
   `.claude` de tu usuario. Si ya
   había un archivo distinto, antes guarda una copia `.bak-<fecha>`.
6. **Fusiona** `settings.base.json` con tu `settings.json`
   (`herramientas/fusionar_settings.py`): guarda antes una copia
   `settings.json.bak-<fecha>`, no cambia ningún valor que ya tengas (te avisa si
   difiere) y agrega los hooks sin repetirlos.
7. Instala el plugin (`claude plugin install … --scope user`), las skills
   (`npx -y skills@1.7.2 add <dueño/repo@skill> -g -y -a claude-code`, con la
   versión del instalador de skills fija) y registra los MCP
   (`claude mcp add-json --scope user …`).
8. **herdr** (si está instalado): copia `herdr/config.toml` (con copia
   `.bak-<fecha>` si ya había otro), instala su integración con Claude
   (`herdr integration install claude`), su skill (`herdrdev/herdr@herdr`, salvo
   con `--sin-skills`) y los plugins de `herdr/plugins.txt`
   (`herdr plugin install … --yes`), y recarga la config si herdr está abierto.
9. **Ghostty** (solo Mac, si está o se acaba de instalar): copia `ghostty/config`
   con la ruta de herdr de esa computadora.
10. **Neovim** (Mac y Linux): copia `nvim/` a `~/.config/nvim`, salvo que ya tengas
    ahí una config tuya (entonces avisa y no la toca).
11. **Terminal** (Mac y Linux): copia `terminal/terminal.sh` a
    `~/.config/claude-code-entorno/` y agrega a tu `~/.zshrc` (o `~/.bashrc`, según
    tu shell) una línea que lo carga, solo la primera vez.
12. **Atajo `cl`**: en Mac y Linux copia `terminal/cl` a `~/.local/bin/cl` (y avisa
    si esa carpeta no está en tu `PATH`). En Windows agrega a tu perfil de
    PowerShell (7 y 5.1) la función
    `function cl { claude --dangerously-skip-permissions @args }`, solo la primera vez.
13. **OpenCode**: en Mac y Linux copia `opencode/opencode.sh` a
    `~/.config/claude-code-entorno/` y `opencode/opencode-go-modelos` a
    `~/.local/bin/`, y agrega al rc la línea que carga el primero. En Windows copia
    `opencode/opencode.ps1` a `%USERPROFILE%\.config\claude-code-entorno\` y lo
    carga desde tu perfil de PowerShell (7 y 5.1). Solo define `cl-go` y `cl-or` si
    su variable de entorno existe; no pide ni escribe claves. Ver
    [OpenCode como respaldo](herramientas.md#opencode-como-respaldo).
14. **Config de OpenCode** (Mac y Linux): trae [`jpcruz88/opencode-config`](https://github.com/jpcruz88/opencode-config)
    a `~/.config/opencode` — clon, `git pull` si ya estaba, o conversión de una
    carpeta que ya existiera (sin tocar sus archivos sin seguimiento, como
    `service.json`) — y enlaza `gomodel` en `~/.local/bin/`. Solo lee y sincroniza:
    no edita ese repo. Ver [OpenCode como respaldo](herramientas.md#opencode-como-respaldo).
15. Copia el gitignore global si no tienes uno y lo activa si no hay otro activo.

En Mac, antes del paso 5, `instalar.sh` también instala con Homebrew las
herramientas de terminal y Stats (ver [Terminal y Stats](herramientas.md#terminal-y-stats)).

Con `--servidor`, `instalar.sh` además ajusta la energía y los ítems de inicio
antes del paso 5 (ver [Modo servidor](herramientas.md#modo-servidor)).

**Se puede correr cuantas veces haga falta**: lo que ya está se salta. Los pasos 5
a 12 los hace `herramientas/instalar_comun.py`, el mismo en Windows, Mac y Linux.
En Windows, `instalar.ps1` no instala herdr: si no lo tienes, el paso 8 se salta
con un aviso.

### Qué necesita internet o sesión

| Paso | Internet | Sesión de Claude |
|---|---|---|
| Programas (winget / brew / apt) | sí | no |
| codebase-memory-mcp | sí (GitHub) | no |
| Plugin `superpowers` | sí (GitHub) | no |
| Skills (`npx skills add`) | sí (npm y GitHub) | no |
| Registrar MCP | no | no |
| herdr, su skill y sus plugins | sí (Homebrew, npm y GitHub) | no |
| Usar Claude Code después | sí | **sí** (`claude` → iniciar sesión) |
