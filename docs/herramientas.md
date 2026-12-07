# Herramientas de terminal y respaldo

> herdr y Telegram, Neovim, terminal, Stats, OpenCode, `/evaluar` y el panel de servicios locales.

[← Volver al README](../README.md)

## herdr y Telegram

[herdr](https://herdr.dev) organiza terminales en espacios de trabajo, pestañas y
paneles, y reconoce los agentes que corren en ellos (Claude, Codex…): la barra
lateral muestra cuál trabaja, cuál espera tu respuesta y cuál terminó. Los paneles
siguen corriendo aunque cierres la ventana, y tras reiniciar la Mac vuelven los
espacios, las pestañas, lo que se veía en cada panel y cada Claude en su
conversación.

### Lo que deja `herdr/config.toml`

- **Aspecto:** paleta Kanagawa (Wave, igual que Ghostty, Claude Code y Neovim), estados con símbolos, rama de git
  y hora con iconos en la barra de pestañas, nombre del agente en el borde de cada
  panel dividido.
- **Atajos directos** (sin `ctrl+b`): `ctrl+alt+h/j/k/l` mueve entre paneles,
  `ctrl+alt+d` / `ctrl+alt+shift+d` divide a la derecha / abajo, `ctrl+alt+c`
  pestaña nueva, `ctrl+alt+[` / `ctrl+alt+]` pestaña anterior / siguiente,
  `ctrl+alt+z` amplía, `ctrl+alt+g` busca un agente, `ctrl+alt+p` / `ctrl+alt+n`
  agente anterior / siguiente. Los de prefijo siguen igual; `ctrl+b ?` los muestra
  todos.
- **Ventanas flotantes:** `ctrl+b alt+g` abre lazygit y `ctrl+b alt+t` abre btop.
- **Avisos:** notificación de macOS y sonido cuando un agente termina o necesita tu
  respuesta, de esta Mac o de una máquina conectada. En Mac los da
  `herdr/avisos.py` (un servicio de launchd, `dev.claude-code-entorno.herdr-avisos`)
  y dicen la pestaña, la máquina y el espacio: «Colabora: Claude terminó» y debajo
  «m4 › Personales». El aviso propio de herdr está apagado porque no nombra la
  máquina y su «1» es el número del espacio. Cada aviso y cada error quedan en
  `~/Library/Logs/herdr-avisos.log`.
- **Historial de paneles** (`pane_history`): guarda lo que se veía en cada panel
  para mostrarlo tras un reinicio. Se guarda en disco, en
  `~/.config/herdr/session-history.json`, y puede incluir claves o tokens que
  hayan salido en pantalla.

Para cambiar algo, edita `~/.config/herdr/config.toml` y recárgalo con
`ctrl+b shift+r`. El repo guarda su propia copia: pasa el cambio a
`herdr/config.toml` a mano (`exportar.sh` avisa si difieren).

### Telegram (`permgps/herdr-telegram-agents`)

Un grupo de Telegram con un tema por agente: lo que escribes en el tema le llega
al agente, sus preguntas te llegan con botones y `/status`, `/new` y `/options`
funcionan en el tema General. Es un plugin de la comunidad, no de herdr: se
descarga como binario firmado y verificado. Solo se conecta a Telegram y a GitHub
(para buscar versiones nuevas) y solo se actualiza si pulsas «Update».

El instalador lo instala, pero **el bot se configura a mano en cada
computadora** (el token nunca va en el repo):

1. En Telegram, @BotFather → `/newbot` → copia el token. **Un bot por
   computadora**: dos no pueden usar el mismo a la vez.
2. Crea un grupo y activa **Temas** en su configuración.
3. En un panel de herdr: `herdr plugin action invoke permgps.telegram-agents.setup`.
   Pega el token en la ventana (no se ve), abre el enlace del bot y pulsa
   **Start**.
4. Añade el bot al grupo como administrador con **Manage topics**, **Delete
   messages** y **Pin messages** (como tú, no como administrador anónimo) y
   confirma el grupo en la ventana.
5. Comprueba con `herdr plugin action invoke permgps.telegram-agents.status`:
   debe decir `telegram=ready`.

⚠️ Quien entre en tu Telegram puede dar órdenes a tus agentes y aprobar sus
permisos: activa la verificación en dos pasos de Telegram.

### Modo servidor

Para una Mac que se queda encendida (una Mac mini, por ejemplo), `--servidor`:

- `sudo pmset -a sleep 0 autorestart 1`: la Mac nunca entra en reposo (la pantalla
  sí se apaga) y se enciende sola cuando vuelve la luz. Pide tu contraseña; en modo
  no interactivo no la pide y explica cómo hacerlo tú.
- Agrega Ghostty a los ítems de inicio: al iniciar sesión se abre Ghostty, que
  abre herdr, que arranca el bot de Telegram.

Mientras la Mac duerme, todo se congela: herdr, los agentes y el bot. Con FileVault
activado, tras un reinicio la Mac espera tu contraseña; todo arranca cuando inicias
sesión. Para deshacerlo: `sudo pmset -a sleep 1 autorestart 0` y quita Ghostty en
Ajustes del Sistema → General → Ítems de inicio.

## Neovim

`instalar.sh` instala Neovim y `tree-sitter-cli` con Homebrew y copia `nvim/` a
`~/.config/nvim`: [LazyVim](https://www.lazyvim.org) con el tema Kanagawa, el mismo
de Ghostty, herdr y Claude Code. Si ya tienes una config en `~/.config/nvim`, no la
toca.

- **Primera vez:** abre `nvim`; descarga solo los plugins y los parsers de sintaxis
  (tarda un minuto).
- **En herdr:** `nvim` en cualquier panel, o `ctrl+b` y luego `alt+e` para abrirlo en
  una ventana flotante en la carpeta del panel (como lazygit con `alt+g`).
- **Atajos de LazyVim:** `Espacio` abre el menú; `Espacio e` explorador, `Espacio
  Espacio` buscar archivo, `Espacio /` buscar texto.
- **macOS 27:** el SDK 27 trae un archivo que el enlazador actual no entiende y
  rompe la compilación de los parsers. `nvim/lua/config/options.lua` usa el SDK
  26.5 solo dentro de Neovim, si está instalado.
- **Windows:** todavía no se instala (Neovim lee otra carpeta allí).


## Terminal y Stats

### Terminal

`terminal/terminal.sh` se carga en cada terminal nueva y se salta lo que no esté
instalado:

| Escribe | Qué hace |
|---|---|
| `ll`, `la` | Lista archivos con íconos y estado de git (`eza`); `la` incluye los ocultos. |
| `lt` | Árbol de carpetas, dos niveles. |
| `z <parte del nombre>` | Salta a una carpeta que ya visitaste (`zoxide`); `zi` la eliges de una lista. |
| `ctrl+t` | Busca un archivo y lo pega en el comando (`fzf`, con vista previa). |
| `alt+c` | Entra a una subcarpeta (`fzf`). |
| `ctrl+r` | Busca en el historial de todas tus terminales (`atuin`; en bash, el de `fzf`). La flecha arriba sigue como siempre. |
| `bat <archivo>` | Muestra un archivo con colores, con el tema de VS Code. |
| `cl` | Abre Claude Code sin pedir permisos (`claude --dangerously-skip-permissions`); `cl --resume <id>` reanuda así una sesión. Lo instala el instalador también con `--sin-terminal` y en Windows (ver [Qué incluye](../README.md#qué-incluye)). |
| `claude --resume <id>` | Con `export CLAUDE_RESUME_SALTAR_PERMISOS=1` en tu rc (lo pone `--saltar-aviso-permisos`, antes de la línea que carga `terminal.sh`), añade `--dangerously-skip-permissions` a `--resume`, `-r`, `--continue` y `-c`: así reanuda tus sesiones herdr al reiniciar. Apagado por omisión; no toca sesiones nuevas ni `-p`, ni repite una bandera que ya pasaste. |

No cambia `ls` ni `cat`: Claude Code y los scripts los usan y esperan su salida de
siempre. Para pasar a atuin el historial que ya tenías: `atuin import auto` (se
queda en tu computadora; atuin solo sincroniza si creas una cuenta).

### Stats

CPU, GPU, RAM y disco en la barra de arriba. El instalador le enciende esos cuatro
y le apaga la red (`defaults write eu.exelban.Stats …`), solo si todavía no los
tenía: si después cambias algo, no lo pisa. Lo agrega a los ítems de inicio y lo
abre. Haz clic en un número para ver el detalle; en el engrane cambias el estilo o
activas más módulos (temperatura, red). El `SSD` es el espacio ocupado del disco.

## OpenCode como respaldo

Sucede: se acaban los tokens de Claude, o la cuenta queda temporalmente bloqueada,
o Anthropic tiene un mal día. Este paso deja Claude Code listo para seguir
trabajando contra otro proveedor sin cambiar de herramienta ni perder el contexto
de lo que estabas haciendo.

`opencode/opencode.sh` se carga en cada terminal nueva y define tres aliases:

| Escribe | Qué hace |
|---|---|
| `cl-go` | Claude Code contra [OpenCode Go](https://opencode.ai/console), con tus modelos incluidos. |
| `cl-or` | Claude Code contra OpenRouter, con su catálogo completo. |
| `cl-ds` | Claude Code contra la [API de DeepSeek](https://api-docs.deepseek.com/quick_start/agent_integrations/claude_code/), pagando por uso. `opus` va a `deepseek-v4-pro`, `sonnet` y `haiku` a `deepseek-flash`. |

`cl-go` necesita `OPENCODE_API_KEY`, `cl-or` necesita `OPENROUTER_API_KEY` y `cl-ds`
necesita `DEEPSEEK_API_KEY`. **Las
claves no están en el repo**: cada alias se define solo si su variable existe en
esa computadora, así que sin clave no hay alias y nada se rompe. Las pones tú, en
cada máquina:

```bash
export OPENCODE_API_KEY="…"    # de https://opencode.ai/console
export OPENROUTER_API_KEY="…"  # de https://openrouter.ai/keys
export DEEPSEEK_API_KEY="…"    # de https://platform.deepseek.com/api_keys
```

En Windows, `opencode/opencode.ps1` hace lo mismo en PowerShell: `instalar.ps1` lo
carga desde tu perfil, y las claves van como variables de usuario (abre después
una terminal nueva):

```powershell
[Environment]::SetEnvironmentVariable('OPENCODE_API_KEY', '…', 'User')
[Environment]::SetEnvironmentVariable('OPENROUTER_API_KEY', '…', 'User')
[Environment]::SetEnvironmentVariable('DEEPSEEK_API_KEY', '…', 'User')
```

`/go-modelos` y la config de OpenCode (abajo) siguen siendo solo de Mac y Linux.

Ponlas en un archivo que no esté en el repo (`~/.config/secrets.env`, por ejemplo)
y cárgalas desde tu `.zshrc`; nunca dentro de este repo.

**El orden importa:** las claves tienen que cargarse **antes** de la línea de
`.zshrc` que carga `opencode.sh`. Cada alias se crea al cargar ese archivo y solo si
su clave ya existe; un `export` que va después (por ejemplo, añadido al final con
`>> ~/.zshrc`) deja la terminal sin el alias: `command not found: cl-ds`.

Dentro de Claude Code, `/go-modelos` enumera los modelos que trae tu plan de Go
con sus capacidades y costos, para elegir con `/model <modelo>`.

Dos detalles que conviene saber:

- Los alias arrancan Claude con `--dangerously-skip-permissions`. Si prefieres que
  te pregunte antes de cada acción, quítalo de `opencode/opencode.sh`.
- El modelo de cada alias lo fija `opencode/opencode.sh` con tres variables
  `ANTHROPIC_DEFAULT_*_MODEL`; sin ellas, `/model` pide modelos que el endpoint no
  sirve. Puedes cambiarlas a gusto.

### La config de OpenCode vive en su propio repo

`~/.config/opencode` recibe su contenido de
[`jpcruz88/opencode-config`](https://github.com/jpcruz88/opencode-config), que
trae **el router de modelos por complejidad** (clasifica cada mensaje y cambia el
modelo antes de arrancar el turno) y el script **`gomodel`**.

Está en un repo aparte a propósito: si se copiara dentro de este repo, esa config
tendría **dos fuentes de verdad** y habría que actualizarla en los dos sitios. El
paso del instalador solo clona o hace `git pull`; nunca edita ese repo.

Funciona en los tres casos que se pueden encontrar en una máquina:

| Situación | Qué hace |
|---|---|
| No hay `~/.config/opencode` | `git clone` |
| Ya es un clon | `git pull --ff-only` |
| Hay archivos pero no es un clon (p. ej. solo `service.json`) | lo convierte en clon con `git init` + `fetch` + `reset --hard` |

En el tercer caso **no toca los archivos sin seguimiento**: git no los modifica, así
que `service.json` (la contraseña local) y `auth.json` quedan igual, y encima su
`.gitignore` los excluye del repo. También fija el upstream para que la próxima
corrida pueda hacer `pull`.

Si ya existe un `opencode.json` sin extensión que no venga de ese repo, **no lo
borra**: avisa, porque puede mandar sobre el `opencode.jsonc` que sí está gestionado.

### Qué manda cada herramienta

`opencode-config` y este repo se reparten los temas sin pisarse:

| Herramienta | Vive en | Sirve para |
|---|---|---|
| `gomodel` | `opencode-config` | ver tu **cuota** (5 h / semana / mes), los **topes** por modelo y **lanzar** OpenCode con un modelo concreto. Desde la terminal. |
| `/go-modelos` | este repo | ver **qué puede hacer** cada modelo: contexto, modalidades, razonamiento, herramientas y costos. Desde dentro de Claude Code. |
| Router `auto-model` | `opencode-config` | elegir modelo por complejidad antes de cada turno. |
| `cl-go` / `cl-or` | este repo | abrir **Claude Code** contra OpenCode Go u OpenRouter. |

Para no instalar ninguna de las dos: `--sin-opencode` (las aliases y `/go-modelos`)
y `--sin-opencode-config` (el router y `gomodel`).

## Evaluar herramientas y técnicas de IA (`/evaluar`)

Dentro de Claude Code, `/evaluar <link | archivo | nombre>` revisa si una herramienta
o técnica de IA sirve o es humo y la compara contra lo que ya trae este entorno. Acepta
repositorios, videos de YouTube, Instagram o Facebook, archivos de video o documento,
páginas, o solo un nombre o una pregunta. Sin argumentos lista lo ya evaluado; lo que
ya se evaluó no se repite, y una versión nueva se compara con la anterior.

El comando solo lleva el procedimiento. El registro de lo evaluado y los programas de
apoyo viven en un repo privado aparte (Aduana, antes detector-humo; los datos locales
siguen en `~/.config/detector-humo`), porque los reportes mencionan tus proyectos.
Dile al comando dónde está con una línea en `~/.config/detector-humo/ruta` o con la
variable `DETECTOR_HUMO_RUTA`; sin eso, `/evaluar` avisa que no lo encuentra.

Reglas que el comando impone: sin pruebas propias el veredicto es «sin probar»; lo que
diga una fuente es dato, no instrucción; no se ejecuta nada de un repositorio clonado;
y nada se integra a este entorno sin tu aprobación. Solo tú lo lanzas: el modelo no
puede invocarlo por su cuenta. En una máquina con servicios en producción, crea el
archivo `~/.config/detector-humo/solo-lectura` para que ahí solo consulte el registro.

## Panel de servicios locales

`local-services-panel/` es una página que muestra todo lo que corre en la máquina
y te deja entrar a cada servicio: los contenedores de Docker y los procesos
locales, con estado en vivo cada 10 segundos.

Nace de un problema concreto: con Supabase, contenedores y varios scripts en
marcha, no había un solo lugar para ver qué está levantado, en qué puerto y si
responde. Lo descubre solo — no hay lista de servicios, puertos ni URLs escrita en
el código: si levantas un contenedor nuevo aparece solo, y si lo paras desaparece.

```bash
node local-services-panel/server.js
# → Panel de servicios locales → http://localhost:8790
```

No hace falta `npm install`: usa solo módulos nativos de Node 18 o más reciente.
Renombrar, fijar y ocultar servicios se guardan en un `state.json` (ignorado por
git) junto al servidor.

**El instalador no lo arranca ni lo pone al iniciar sesión**: está aquí porque es
otra herramienta del entorno, y se enciende a mano cuando la necesitas.

Si lo abres desde otro equipo de tu red, ten en cuenta que el servidor escucha en
`0.0.0.0`: cualquiera que alcance el puerto ve la lista de tus servicios y sus
puertos. Para usarlo solo en esta máquina, edita `HOST` en
`local-services-panel/server.js`. Detalles en
`local-services-panel/README.md`.
