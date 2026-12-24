# Configuración

> Ajustes, memoria, modelo, hooks, línea de estado, mods, MCP, skills y qué hacer si la empresa bloquea algo.

[← Volver al README](../README.md)

## Los ajustes, uno por uno (`settings.base.json`)

| Clave | Valor | Qué hace |
|---|---|---|
| `model` | `opus` | Modelo con el que arranca una máquina nueva. Ver [Modelo de la sesión](#modelo-de-la-sesión). |
| `modelSettings` | `claude-opus-5-5` → `effortLevel: xhigh` | Esfuerzo de razonamiento alto para ese modelo. |
| `statusLine` | `~/.claude/statusline.sh` | Línea de estado de abajo (en Windows: `bash ~/.claude/statusline.sh`). |
| `hooks.PreToolUse` `Agent\|Task\|Workflow\|Bash\|PowerShell\|Write\|Edit\|NotebookEdit` | `guardias.py` | Un solo proceso que corre `guard-kill.py` (bloquea los comandos que matan procesos en masa), `guard-rm.py` y `guard-fable.py`. Al instalar se quitan de tu `settings.json` los registros viejos de esos tres. |
| `hooks.PreToolUse` `Grep\|Glob` | `cbm-code-discovery-gate` | Agrega contexto del mapa de código de codebase-memory-mcp. Nunca bloquea. |
| `hooks.SessionStart` | `cbm-session-reminder` | Al abrir, limpiar o compactar una sesión, recuerda a Claude usar codebase-memory-mcp. |
| `enabledPlugins` | `superpowers` | Activa el plugin. |
| `theme` | `dark` | Tema oscuro. |
| `tui` | `fullscreen` | Interfaz a pantalla completa. |
| `cleanupPeriodDays` | `3650` | Guarda el historial de sesiones 10 años (por omisión se borra a los 30 días). |
| `agentPushNotifEnabled` | `true` | Notificaciones cuando un agente termina o necesita algo. |

Los hooks de codebase-memory-mcp solo se agregan si está instalado (en Windows
también). Si su instalador ya los creó, no se duplican.

### Ajuste opcional: saltar el aviso de permisos

`skipDangerousModePermissionPrompt` **no viene activado**. Solo se agrega si lo
pides al instalar (`--saltar-aviso-permisos` en Mac/Linux, `-SaltarAvisoPermisos`
en Windows).

⚠️ **Riesgo:** quita la advertencia que Claude Code muestra antes de entrar al modo
que acepta todo sin pedir permiso (`--dangerously-skip-permissions`). En ese modo
Claude puede borrar, instalar o ejecutar cualquier cosa sin preguntarte; la
advertencia es la última oportunidad de pensarlo. Actívalo solo si usas ese modo a
menudo y entiendes lo que implica. Para quitarlo, borra la clave de
`~/.claude/settings.json`.

## Memoria persistente

Claude Code guarda memorias entre conversaciones en la carpeta de memoria de cada
proyecto (`~/.claude/projects/<proyecto>/memory/`). Su índice es `MEMORY.md`: una
línea por memoria, que se lee al empezar cada sesión. Cada memoria es un archivo
con frontmatter y un tipo (`user`, `feedback`, `project` o `reference`).

La regla `claude/rules/memoria.md` le indica a Claude cómo crear, leer y actualizar
esas memorias: formato, índice, qué no guardar y cómo verificar lo que recomienda.
Es la única parte que vive en el repo. **El contenido de la memoria no**: puede tener
datos privados, así que nunca va al repo público.

### Memoria maestra privada

Tu memoria se guarda en un repo **privado** tuyo, para llevarla a cualquier computadora.
Por omisión es `memoria-maestra` en tu cuenta de GitHub; también puede estar en Azure
DevOps, GitLab, Bitbucket o cualquier servidor git. El hook
`claude/hooks/memoria-maestra.py` lo maneja:

- **Al iniciar sesión** (`SessionStart`): si esta computadora no tiene memoria maestra,
  Claude te pregunta si quieres crearla. Si ya la tiene, trae los cambios del repo.
- **Al abrir y al compactar:** entrega a Claude el `handoff.md` del proyecto, siempre por
  debajo de los 10,000 caracteres que admite Claude Code. Si es más largo, van el principio
  y el final, y se le dice qué líneas faltan. Si al compactar lleva más de 12 horas sin
  tocarse, le pide actualizarlo antes de seguir. Lo viejo va en `handoff-historial.md`.
- **Al terminar cada turno** (`Stop`): deja la subida en segundo plano y no te hace esperar.
  La subida espera dos minutos para juntar los cambios de varios turnos en un solo commit.
  Si falla, lo intenta otra vez en el siguiente turno y te avisa.
- **Para crearla a mano:** `python3 ~/.claude/hooks/memoria-maestra.py configurar`
  (muestra el plan) y, si te gusta, con `--aplicar`. Pide `gh auth login` la primera vez.

#### Azure DevOps, GitLab u otro servidor

1. Crea un repo **privado** y vacío en tu servidor.
2. Comprueba que git ya puede entrar, por SSH o con el gestor de credenciales:
   `git ls-remote <URL>` no debe dar error.
3. Corre:

   ```bash
   python3 ~/.claude/hooks/memoria-maestra.py configurar --aplicar --confirmo-privado --remoto <URL>
   ```

La URL es la que muestra tu servidor en «Clonar», por HTTPS o por SSH. En Azure DevOps, por
ejemplo: `https://dev.azure.com/<organización>/<proyecto>/_git/<repo>`.

- Fuera de GitHub el hook no puede comprobar que el repo sea privado: lo confirmas tú con
  `--confirmo-privado`.
- No pongas contraseñas ni tokens en la URL: quedarían en texto plano y el hook la rechaza.
- El mismo comando sirve para **cambiar de servidor**: sube la memoria al repo nuevo y deja
  el anterior como estaba. Repítelo en tus otras computadoras.

La memoria de **cada proyecto** queda como un enlace a `~/memoria-maestra/memoria/<proyecto>`,
un clon del repo privado. El nombre del proyecto es la última carpeta de su ruta, en minúsculas
(`Mi Proyecto` → `mi-proyecto`). Al abrir un proyecto por primera vez, el hook lo enlaza solo. Si ya tenías memoria en la computadora, se respalda en una
carpeta `memory.bak-<fecha>` antes de enlazar, y lo que no esté en el repo se copia.

Nunca pongas en el repo público el contenido de la memoria: solo el hook y la regla.

## Modelo de la sesión

La sesión principal usa el modelo que tú eliges. Ya no hay Haiku fijo por omisión:
aquí pesa más no perder el hilo ni inventar datos que el gasto. Se fija en dos sitios:

| Dónde | Qué hace |
|---|---|
| `claude/settings.base.json` → `"model": "opus"` | Es el modelo con el que arranca Claude Code en una máquina nueva. Si tu `settings.json` ya tiene otro, el instalador conserva el tuyo. |
| `claude/rules/modelo.md` | Le indica a Claude qué modelo y esfuerzo pedir en los subagentes según el tamaño de la tarea, y que no cambie el modelo de la sesión por su cuenta. |

Para usar otro modelo, pídelo («usa sonnet para esto») o usa `/model`. Claude no
cambia el modelo de la sesión por su cuenta. En la sesión principal, Fable solo se usa
si tú lo eliges.

**Agentes y subagentes:** pueden usar `haiku`, `sonnet`, `opus` o `fable`, con
esfuerzo `low`, `medium`, `high` o `xhigh`. Claude pide según el tamaño de la tarea
y el tope de uso de la cuenta lo baja en cada lanzamiento si el crédito no alcanza:
`xhigh` y `fable` solo pasan con margen (si no, bajan a `high` y a `opus`, o más).
Nunca `max`. En un workflow, solo `haiku`, `sonnet` u `opus`. Lo revisa el hook
`claude/hooks/guard-subagentes.py` en las llamadas a Agent, Task y Workflow. Si
Jev está seguro (confianza de al menos 0,80), elige el modelo de cada
subagente; ver «Jev» en `docs/GUIA-DE-USO.md`. La configuración base fija esfuerzo medio como valor por defecto.

Para cambiar el modelo por defecto en todas tus computadoras, edita
`claude/settings.base.json`, haz commit y corre el instalador en cada una. En la
Mac principal, `exportar.sh` regenera ese archivo desde tu config viva
(`~/.claude/settings.json`), así que cambia primero el modelo ahí y luego exporta.

## Hook `guard-kill.py`

- Corre con `python` o `python3` (3.6 o más nuevo), sin nada extra.
- **macOS y Linux**: ante `pkill`, `killall`, `pgrep … | xargs kill`,
  `kill $(pgrep …)` o `ps … | grep … | xargs kill`, pregunta a `pgrep` qué
  procesos atraparía. Si incluye apps o procesos del sistema, una terminal, otra
  sesión de Claude o más de 10 procesos, lo bloquea. Bloquea siempre
  `kill -9 -1`, `kill -- -1` y `kill 0`.
- **Windows**: bloquea `taskkill /IM`, `taskkill /FI` (salvo `PID eq <n>`),
  `tskill <nombre>`, `Stop-Process -Name`, `Get-Process <nombre> | Stop-Process`,
  `(Get-Process x).Kill()` y `wmic process … delete`, también dentro de
  `powershell -Command`, `-EncodedCommand` o `cmd /c`.
- Por PID siempre deja pasar: `kill 1234`, `taskkill /PID 1234`,
  `Stop-Process -Id 1234`.
- Si el propio hook falla, deja pasar el comando (nunca frena el trabajo por un
  error suyo).

## Línea de estado

Ejemplo: `Opus · 📁 demo · ⎇ main* · eff xhigh · ctx 8% · cache 91% · $0.01 ·
+156 −23 · ⏱ 1h15m · sesión 24% ↻ 2h13m · semana 41% ↻ 3d4h (lun 14:28) · 🕐 10:26`

Funciona igual en Mac, Linux y Git Bash de Windows. Solo necesita `jq` (en
Windows: `winget install jqlang.jq`) y `git` para la rama. Todos los cálculos los
hace `jq`, así que no depende de `bc`, de `date -r` (que solo existe en Mac) ni
del idioma del sistema: los días salen en español siempre.

Además, el uso de la cuenta (ventana de 5 horas y semana, con su reinicio) se guarda
en `~/.claude/jev/limites.json`: con el tablero activo lo escribe el tablero (como mucho
una vez por minuto, o cuando cambia un cupo); sin él, la línea de estado. Jev lo usa para los topes de
modelo y esfuerzo de los subagentes; ver «Tope por uso de la cuenta» en
`docs/GUIA-DE-USO.md`.

## Mods

Ocho mods de Claude Code en `mods/`, cada uno con su plugin y sus pruebas. Se
instalan por defecto en todas las computadoras (`--sin-mods` / `-SinMods` para
omitirlos).

| Mod | Qué hace |
|---|---|
| `secret-guard` | Bloquea escribir secretos en archivos y comandos; pregunta antes de leer archivos sensibles. |
| `tdd-gate` | Pregunta una vez por sesión si se edita código de producción sin haber tocado antes una prueba. |
| `spec-gate` | Pregunta una vez por sesión si se edita código de producción sin una spec reciente. |
| `guard-kill-visible` | Avisa cuando un comando mata procesos por nombre. Solo avisa, no bloquea. |
| `ctx-budget` | Avisa al cruzar el 70 % y el 85 % del contexto, y le pide a Claude actualizar `handoff.md` antes de que se compacte. |
| `sound-notify` | Avisa al terminar un turno largo y cuando Claude espera un permiso. |
| `jev-reintento` | Si la misma herramienta falla dos veces seguidas con el mismo error, consulta a Jev (`jev-reintento.py --consultar`) y pasa su sugerencia a Claude como nota. Usa `tool.call`, así que no lanza procesos cuando la herramienta funciona. Sustituye al hook de `settings.json` del mismo nombre. |
| `tablero` | Panel en español con todo el estado de la sesión, sin duplicados: modelo, contexto, cache, costo y presupuesto, cupos, git y CI, planes (herramienta `mcp__tablero__plan_progress`), subagentes, Jev, Aduana, gasto, otras sesiones, permisos y modo caveman. Con él activo, la statusline no imprime nada. Derivado de Flightdeck (MIT). |

El repo es su propio marketplace: `.claude-plugin/marketplace.json` lista cada mod
con su carpeta. El instalador agrega el marketplace por la ruta de este repo y
después instala `<mod>@exoesqueleto`. Por eso, si mueves la carpeta del
repo, vuelve a correr el instalador; si falla, quita primero el marketplace con
`claude plugin marketplace remove exoesqueleto`.

Cada mod se prueba con `claude plugin test mods/<nombre>`; `exportar.sh` las corre
todas. Licencia MIT (ver `LICENSE`); `tablero` conserva el aviso de Flightdeck.

Para agregar un mod: crea `mods/<nombre>/` con `.claude-plugin/plugin.json` y sus
hooks, agrégalo a `.claude-plugin/marketplace.json` y corre sus pruebas.

## Servidores MCP

- **context7** (`mcp/context7.json`): servidor remoto
  `https://mcp.context7.com/mcp` con la cabecera `CONTEXT7_API_KEY:
  ${CONTEXT7_API_KEY}`. Claude Code reemplaza `${CONTEXT7_API_KEY}` por el valor
  de la variable de entorno al arrancar: **la variable debe existir antes de
  abrir Claude Code**.
- **codebase-memory-mcp** (`mcp/codebase-memory-mcp.json`): programa local. Se
  instala con [su instalador oficial](https://github.com/DeusData/codebase-memory-mcp)
  (`install.sh` en Mac/Linux, `install.ps1` en Windows) en la versión publicada
  **v0.12.0**: el instalador sale de esa etiqueta y el binario de
  `https://github.com/DeusData/codebase-memory-mcp/releases/download/v0.12.0`,
  verificado con el `checksums.txt` de esa misma release. El instalador además
  configura su MCP, sus hooks y su skill; si ya lo registró, este repo no lo
  repite. Para cambiar de versión se edita `CBM_VERSION` en `instalar.sh` y
  `$CbmVersion` en `instalar.ps1`.
- **Claude in Chrome**: no es un MCP que se configure aquí; basta instalar la
  extensión de Chrome e iniciar sesión.

## Skills

> ⚠️ **Las skills son código de terceros sin auditar.** Cada una es una carpeta
> de instrucciones (y a veces scripts) escrita por otra persona u organización.
> Claude las lee y puede seguir lo que digan, y sus dueños pueden cambiarlas en
> cualquier momento. Este repo no revisa su contenido: solo guarda de dónde salen.
> Si la computadora es del trabajo o no quieres ese riesgo, instala **sin skills**:
> `./instalar.sh --sin-skills` o `instalar.ps1 -SinSkills`. Puedes agregar después
> solo las que revises con `npx -y skills@1.7.2 add <dueño/repo@skill> -g -y -a claude-code`.

`skills/lista.json` tiene cada skill con su origen (`dueño/repo@skill`). Sale de
una **lista de permitidas** (`skills_permitidas` en `herramientas/filtros.json`):
solo esas se exportan. Si en la Mac principal usas una skill que no está en la
lista, `exportar.sh` avisa («nueva skill usada: …») y no la lleva hasta que la
agregues. Cada origen debe ser un repositorio **público** de GitHub con su nombre
actual (los renombrados se corrigen en `origenes_renombrados`). La versión del
instalador de skills está fija (`skills@1.7.2`) en `herramientas/instalar_comun.py`.

## Git: gitignore global

`git/gitignore_global` lista archivos del sistema (`.DS_Store`, `Thumbs.db`…),
de editores, secretos (`.env`), dependencias y cachés. El instalador lo copia a
`~/.gitignore_global` y lo activa con:

```bash
git config --global core.excludesfile ~/.gitignore_global
```

(solo si no tenías ya otro configurado; si lo tenías, no lo toca).

Los archivos `._algo` no están: los crea una Mac al escribir en discos que no
son de Mac (USB, exFAT) y en Windows no aparecen. Si trabajas en un disco así,
ponlos en el `.gitignore` de ese proyecto (como hace este repo).


## Si la empresa bloquea algo

Las políticas de la empresa (managed settings) **mandan** sobre este repo. El
instalador avisa si las encuentra y qué claves importantes traen:

| Si la política tiene… | Qué pasa | Qué hacer |
|---|---|---|
| `disableAllHooks` | No corre ningún hook **ni la línea de estado**. | Nada que hacer desde aquí; pedir excepción a TI si hace falta. |
| `allowManagedHooksOnly` | Solo corren los hooks de la empresa: `guardias.py` no. | Seguir la regla `matar-procesos.md` (Claude la lee igual). |
| `strictKnownMarketplaces` | Solo se instalan plugins de marketplaces aprobados. | Pedir a TI que aprueben `obra/superpowers-marketplace`, o vivir sin `superpowers`. |
| `allowedMcpServers` / `allowManagedMcpServersOnly` / `managed-mcp.json` | Solo cargan los MCP permitidos. | Pedir que permitan `https://mcp.context7.com/*`. Mientras, la regla `context7.md` usa el comando `npx ctx7`, que no necesita MCP. |
| `deniedMcpServers` | Esos MCP no cargan. | Igual que arriba. |
| `allowManagedPermissionRulesOnly` | Se ignoran los permisos propios. | Este repo no trae permisos; no afecta. |

Otros bloqueos comunes:

- **No deja correr scripts de PowerShell**: usar siempre
  `powershell -ExecutionPolicy Bypass -File .\instalar.ps1`. Si ni así (política
  de grupo), hacer los pasos a mano: copiar `claude\rules`, `claude\hooks` y
  `claude\statusline.sh` a `%USERPROFILE%\.claude\` y correr
  `py -3 herramientas\instalar_comun.py --plataforma windows --python-hooks "py -3"`.
- **No hay winget o está bloqueado**: instalar a mano Git for Windows, Node.js LTS,
  Python 3 y jq desde sus páginas, y volver a correr el instalador.
- **Proxy de la empresa** (fallan npm o GitHub): definir `HTTPS_PROXY` y
  `npm config set proxy …` con los datos que dé TI.
- **El antivirus borra codebase-memory-mcp**: instalar con `-SinCodebaseMemory`
  (o `--sin-codebase-memory`).

## Quitar la línea de estado

El instalador deja una línea de estado abajo del chat (`~/.claude/statusline.sh`). Desde el tablero 1.12 el panel
muestra lo mismo (cache, cupos, costo, PR y CI). En Windows de empresa cada actualización de la línea lanza unos
7 procesos; para no dejarla, instala con `--sin-statusline` (Mac) o `-SinStatusline` (Windows). Solo quita la línea
del repo: si ya tenías otra, se conserva. Sin ella, el nombre de la sesión renombrada y `thinking on/off` no salen
en el panel.
