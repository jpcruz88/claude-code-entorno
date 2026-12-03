# Menos procesos por llamada a herramienta y por statusline: diseño

Fecha: 2026-12-02. Estado: decisiones A y B1–B6 tomadas por el usuario en el chat;
el resto lo decide esta spec. Rama: `perf/menos-procesos`.

## Objetivo

En una laptop Windows con dos antivirus en tiempo real, cada proceso que se lanza
cuesta muchísimo: la statusline original, con 34 procesos, tardaba 46 s por
ejecución; una versión de 7 procesos tarda 16 s (en Linux, 0,2 s). Claude Code
lanza procesos en cada llamada a herramienta (hooks de settings) y en cada
actualización de la statusline. El objetivo es **lanzar menos procesos sin perder
ninguna función**: mismas decisiones de los guardias, mismos mensajes, mismo
`limites.json`, misma línea de estado.

## Alcance

En el repo:

- **A.** Statusline mínima. El mod `tablero` escribe `~/.claude/jev/limites.json`
  dentro del proceso de Claude; la statusline deja de escribirlo cuando el tablero
  está activo y, en ese caso, tampoco llama a git.
- **B2.** `jev-reintento` pasa de hook de settings a un mod nuevo,
  `mods/jev-reintento`, con el mismo comportamiento y sin procesos en los éxitos.
- **B3.** Los guardias `guard-kill.py`, `guard-fable.py` y `guard-rm.py` corren
  en un solo proceso: `claude/hooks/guardias.py`.
- **B5.** `memoria-maestra.py` pone `timeout=` a cada llamada a git de `inicio` y
  `fin`.
- **B6.** El tablero sondea git cada 30 s en vez de cada 10 s.
- **Migración** de instalaciones existentes: el instalador retira las entradas
  viejas de `settings.json` e instala el mod nuevo.

Fuera del repo, como pasos manuales con respaldo de `settings.json` (al final):

- **B1.** Quitar las entradas de Orca.
- **B4.** Quitar `Bash` del matcher del hook `hook-augment` de codebase-memory-mcp.

## Fuera de alcance

- Unir `guard-subagentes.py` con los guardias (decide modelo con Jev y devuelve
  `updatedInput`; es otra pieza).
- Mover a mods los hooks de `SessionStart`, `UserPromptSubmit` y `Stop`
  (`memoria-maestra`, `caveman-activo`, `hilo`, `jev-sesion`, `al-dia`,
  `aviso-modelo`): corren una vez por sesión o por mensaje, no por herramienta.
- Cambiar el formato de `limites.json`, de `linea/<session_id>.json` o de
  `decisiones.jsonl`.
- Los hooks de otros programas (`sdd_superpowers.py`, `herdr-agent-state.ps1`).

## Diseño por pieza

### A. `limites.json` lo escribe el tablero; statusline mínima

**Tablero.** Un módulo puro nuevo, `mods/tablero/hooks/limites-escritura.ts`,
porta la mezcla que hoy hace el jq de `guardar_uso` en `claude/statusline.sh`:

- Entrada: el texto previo de `limites.json` (o nada), la lista
  `rateLimits: {kind, percentUsed, resetsAt?}[]` del motor y el ahora en segundos.
- Solo cuentan `kind` `five_hour` y `seven_day` (se ignora `spend_limit`). Una
  ventana vale si `percentUsed` es número y `resetsAt` se puede leer como fecha
  ISO; `reinicio` = `floor(Date.parse(resetsAt) / 1000)`.
- `mezcla(actual, nueva)`, igual que hoy: sin nueva → nada; actual ausente o
  roto → nueva; `nueva.reinicio − actual.reinicio > 60` → nueva;
  `actual.reinicio − nueva.reinicio > 60` → actual; si no (mismo reinicio ±60 s)
  → `{usado: max, reinicio: max}`.
- Salida: `{"actualizado": <ahora s>, "five_hour": {...}, "seven_day": {...}}`,
  sin las ventanas nulas; nada si no queda ninguna. Previo roto o que no es un
  objeto se ignora.

`register.tsx` la llama:

- en `session.measure`, cuando `e.changed` incluye `rateLimits` o pasaron 60 s
  desde la última escritura de esta sesión (así `actualizado` no envejece; el
  guardián da por viejo un dato de más de 6 h);
- en `session.start`, con `$.session.usage().rateLimits` si los hay.

Escritura atómica: `$.fs.write` a `~/.claude/jev/.limites.<session_id>.tmp` y
`$.fs.rename` a `limites.json` (`$.fs.write` sola no es atómica frente a un
lector). Las escrituras de una sesión van en fila (una promesa encadenada, como
`colaConversaciones`). Cualquier fallo se ignora: nunca rompe el panel ni la
medición. La carpeta personal sale de `HOME` o `USERPROFILE` (función `casa`
existente). Lectores sin cambios: `guard-subagentes.py`/`jev_limites.py` y el
propio tablero (`releerJev`).

**Statusline.** Parte de la versión optimizada y ya probada (equivalencia byte a
byte en 6 casos): lee stdin con `read`, un solo jq bajo `/usr/bin/timeout -k 1 5`
(solo si existe ese archivo), sin `cat`, `tr` ni `mktemp`, `mkdir`/`chmod` solo si
falta la carpeta, una sola llamada a git (`status --porcelain=v2 --branch`) y
borra los temporales `.limites.*`/`.linea.*` más viejos que su destino. Sobre esa
versión cambia una cosa: **`limites.json` solo se escribe si el tablero no está
activo** (`enabledPlugins["tablero@claude-code-entorno"] == true` en
`~/.claude/settings.json`, leído por el mismo jq).

| Modo | Qué hace | Programas que lanza el script |
|---|---|---|
| Con tablero | escribe `linea/<id>.json`; no imprime; sin git | `timeout`, `jq`, `mv` |
| Sin tablero | escribe `limites.json` y `linea/<id>.json`; imprime la línea completa, con rama y `*` | `timeout`, `jq`, `mv`, `mv`, `git` |

Decisiones propias:

- **Sin tablero, la statusline sigue escribiendo `limites.json`.** Si dejara de
  hacerlo, una instalación con `--sin-mods` se quedaría sin tope de Jev. Con el
  tablero, lo escribe solo el tablero.
- **`linea/<id>.json` se escribe siempre** (un `mv`). Así el tablero recibe nombre,
  thinking, cache y PR también cuando se carga con `--plugin-dir` o desde ajustes
  de proyecto, donde la statusline no lo ve en `enabledPlugins`. Si el tablero
  cargado así también escribe `limites.json`, las dos escrituras usan la misma
  mezcla: no se pisan datos.
- **Rama sin tablero:** se conserva la única llamada a git. Leer `.git/HEAD` con
  builtins daría la rama, pero no el `*` de cambios sin guardar; la salida no
  cambia. Con el tablero, la statusline sale antes de llegar a git.

### B2. Mod `jev-reintento`

Vive en `mods/jev-reintento/` (versión 0.1.0) y se publica en
`.claude-plugin/marketplace.json`. Usa los eventos clásicos que el motor da a los
mods, `classic.PostToolUseFailure` y `classic.PostToolUse`, que reciben la misma
entrada que el hook de settings (`session_id`, `tool_name`, `error`,
`is_interrupt`) y aceptan `additionalContext` en la respuesta. Así el
comportamiento se porta sin reinterpretarlo.

> Nota (implementación): el mod usa `tool.call` en lugar de `classic.*`, porque en
> cuentas de organización el plugin de seguridad se salta los hooks `classic.*` de
> los mods de usuario. El comportamiento es el mismo; donde abajo dice
> `classic.PostToolUse` y `classic.PostToolUseFailure`, léase el resultado de
> `tool.call` (éxito o `isError`).

- **Éxito** (`classic.PostToolUse`): si la cuenta de esa sesión es de la misma
  herramienta, la pone en 0. Sin procesos, sin archivos.
- **Fallo** (`classic.PostToolUseFailure`): con `is_interrupt === true` no hace
  nada. Si no, normaliza el error (porte en TS de `normalizar_error`: quita rutas
  de Windows y Unix, marcas de tiempo, horas y números; colapsa espacios; corta a
  200) y cuenta los fallos seguidos con la misma herramienta y el mismo error
  normalizado, por `session_id` (`sin-sesion` si falta).
- **Segundo fallo idéntico** (cuenta = 2): consulta a Jev **lanzando un
  proceso**, `jev-reintento.py --consultar`, con
  `{session_id, tool_name, error}` por stdin. Si responde con una nota, el mod la
  devuelve como `additionalContext` (concatenada a la que ya traiga `next`).

**Por qué un proceso y no `$.http.fetch`:** la llamada a Jev exige leer la clave
(`OPENROUTER_API_KEY` o `~/.claude/jev/clave` solo con permisos 600), mezclar
`~/.claude/jev/config.json`, respetar `JEV_URL` solo hacia este equipo, aplicar el
tope de tiempo y anotar en `decisiones.jsonl` bajo el mismo bloqueo que
`guard-subagentes.py`. Todo eso ya está probado en `jev_cliente.py`.
Reescribirlo en TS duplicaría la gestión de la clave y el registro, y `$.fs` no
tiene «append» ni el bloqueo, así que se perderían líneas de otros procesos.
El proceso solo se lanza en el segundo fallo idéntico, que es raro. Además, lo que
sale hacia Jev lo sigue normalizando el código de Python, que ya tiene pruebas de
privacidad.

`jev-reintento.py` gana un modo `--consultar`. Reusa `consultar_jev`, el registro
y `nota_para_claude` sin tocar el conteo en `estado.json`. Imprime
`{"hookSpecificOutput": {"hookEventName": "PostToolUseFailure", "additionalContext": "<nota>"}}`
o nada. El modo hook de siempre se queda tal cual (sus pruebas siguen valiendo).

**Intérprete:** el mod prueba en orden `["python3"]`, `["py", "-3"]` y
`["python"]` con `$.process.run(argv.concat([script, "--consultar"]), {stdin, timeoutMs: 10_000})`.
Si uno no arranca (rechazo) o sale con código distinto de 0 sin stdout (el alias
de la Microsoft Store), pasa al siguiente. El primero que sale con 0 queda
memorizado para la sesión. El script es `<casa>/.claude/hooks/jev-reintento.py`;
si no existe, el mod calla.

**Diferencias conscientes con el hook:**

- La cuenta vive en memoria del módulo, por sesión: no sobrevive a cerrar y
  reanudar la sesión (el hook la guardaba en `estado.json`). Un fallo antes de
  reanudar y otro después ya no suman 2.
- `estado.json` deja de escribirse (nadie más lo lee). `decisiones.jsonl` se sigue
  escribiendo igual, desde el proceso de `--consultar`.
- Con `--sin-mods` no hay reintento (la base de settings ya no trae el hook).

### B3. Un solo proceso para los guardias: `guardias.py`

`claude/hooks/guardias.py` es el único punto de entrada en `PreToolUse`, con matcher
`Agent|Task|Workflow|Bash|PowerShell|Write|Edit|NotebookEdit` (la unión de los tres)
y `timeout` 15 (antes eran 10 cada uno, en paralelo; ahora corren uno tras otro).
Lee stdin una vez y, según `tool_name`:

| Guardia | Herramientas |
|---|---|
| `guard-kill.py` | Bash, PowerShell |
| `guard-rm.py` | Bash |
| `guard-fable.py` | todas las del matcher |

Para dar **exactamente** la misma salida, `guardias.py` no reimplementa nada:
carga cada script como módulo (`importlib`, desde su propia carpeta, así
`guard-fable.hay_guardian_de_topes()` sigue mirando a su lado) y llama a su
`main()` con `sys.stdin` sustituido por los mismos bytes y `sys.stdout` capturado,
atrapando `SystemExit` (`deny()` sale con `sys.exit(0)`). Un guardia que falla no
afecta a los demás.

- Si nadie imprime nada, `guardias.py` no imprime nada (permite).
- Si imprime uno solo, `guardias.py` imprime esa misma salida, byte a byte.
- Si deniegan varios (raro: un comando que mata por nombre y además fija Fable),
  imprime un solo `deny` cuyo `permissionDecisionReason` une los motivos con una
  línea en blanco, en el orden kill, rm, fable. La decisión es la misma que hoy; el
  texto junta los mensajes que hoy saldrían por separado.

Los tres scripts siguen siendo ejecutables por sí solos: sus pruebas
(`test_guard_kill.py`, `test_guard_fable.py`, `test_guard_rm.py`) no cambian.

**Invocación en Windows:** `~/.claude/hooks/guardias.py`, sin intérprete delante,
igual que hoy `guard-kill.py`. El instalador le antepone el `--python-hooks` que
detecta (`py -3` o la ruta de `python.exe`). Bit de ejecución en git (`100755`),
como pide `test_hooks_ejecutables.py`.

### B5. `memoria-maestra.py` con tope de tiempo

- `git(cwd, *args, timeout=TIEMPO_LOCAL)` pasa `timeout` a `subprocess.run` y,
  ante `subprocess.TimeoutExpired`, devuelve un `CompletedProcess` con
  `returncode` 124 y salida vacía. Los llamadores ya tratan `returncode != 0` como
  fallo, así que no cambian.
- `TIEMPO_LOCAL = 5` s; `TIEMPO_RED = 15` s para `pull`, `push` y `fetch`.
- El `commit` de `_commit_y_subir` (hoy un `subprocess.run` aparte) pasa por el
  mismo camino con `TIEMPO_LOCAL`.
- `modo_configurar` (`gh`), que no es un hook, queda fuera.

Sin tope, Claude Code mata el hook a los 20 s (`inicio`) o 60 s (`fin`), pero el
`git` hijo se queda colgado y vivo.

### B6. Tablero: git cada 30 s

La vuelta de fuentes sigue cada 10 s (Sesiones, Conversaciones y el CI dependen
de ella), pero `leerGit` solo corre cuando `n % 3 === 0`: al arrancar y después
cada 30 s. Se actualizan el texto de `extras` en `plugin.json`, el comentario de
`register.tsx` y el README del tablero («cada 30 s»).

## Conteo de procesos

Cada comando de hook cuesta al menos un proceso (el programa) y, según cómo lo
lance Claude Code en Windows, uno más por el shell. `py -3` y los alias de
WindowsApps suman un lanzador. La tabla cuenta **comandos de hook** por llamada en
la instalación real de la laptop: la base del repo (con `guard-rm.py`, que la base
ya trae) más las entradas ajenas de Orca y codebase-memory-mcp.

| Herramienta | Antes: PreToolUse | Antes: Post/Failure | Antes | Después |
|---|---|---|---|---|
| Bash | Orca, cbm, guard-kill, guard-fable, guard-rm | Orca, jev-reintento | 7 | 1 (`guardias`) |
| PowerShell | Orca, guard-kill, guard-fable | Orca, jev-reintento | 5 | 1 (`guardias`) |
| Write / Edit / NotebookEdit | Orca, guard-fable | Orca, jev-reintento | 4 | 1 (`guardias`) |
| Read | Orca | Orca, jev-reintento, cbm | 4 | 1 (cbm en Post) |
| Grep / Glob | Orca, cbm | Orca, jev-reintento | 4 | 1 (cbm) |
| Agent / Task / Workflow | Orca, guard-subagentes, guard-fable | Orca, jev-reintento | 5 | 2 (`guard-subagentes`, `guardias`) |
| Otras (MCP, WebFetch, TodoWrite…) | Orca | Orca, jev-reintento | 3 | 0 |

Más:

- **Segundo fallo idéntico:** +1 proceso de Python, solo entonces (antes, el hook
  corría en cada fallo y en cada éxito).
- **Orca** también corre en `SessionStart`, `UserPromptSubmit`, `Stop`,
  `StopFailure`, `SubagentStart/Stop`, `PermissionRequest`, `PostCompact`,
  `SessionEnd` y `TeammateIdle`: al quitarla se ahorra un proceso en cada uno.
- `Skill` conserva `sdd_superpowers.py`, que no es de este repo.

**Statusline por actualización** (programas que lanza el script, más el `bash` que
lo corre): 34 en la original, 7 en la versión de prueba (medidos). Después, 3 con
tablero (`timeout`, `jq`, `mv`) y 5 sin tablero (`timeout`, `jq`, `mv`, `mv`,
`git`). `rm` solo si quedaron temporales de una ejecución cancelada.

**Tablero:** `git diff` + `git rev-list` pasan de 12 a 4 procesos por minuto.
`gh pr checks` sigue como mucho una vez por minuto y solo con PR.

## Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| Con el tablero activo pero sin cargar (error del módulo), nadie escribe `limites.json` y Jev se queda sin tope. | El guardián ya trata «sin dato» como sin tope (máximo `high`): falla abierto, como hoy sin statusline. La prueba de punta a punta comprueba que `actualizado` avanza con el tablero. |
| Dos sesiones mezclan `limites.json` a la vez y una pisa a la otra. | Pasa igual que hoy con la statusline. La mezcla conserva la ventana más nueva y el mayor uso; la siguiente medición lo corrige. |
| `guardias.py` difiere en algo de los tres scripts. | Prueba de equivalencia: para una batería de entradas sacada de las pruebas de los tres, la salida de `guardias.py` es igual a la de correr cada script (filtrado por su matcher). |
| Varios guardias deniegan y Claude Code hoy mostraba los motivos de otra forma. | Se mantiene `deny` y se incluyen todos los motivos. Caso raro y documentado. |
| Si se retiran los hooks viejos pero falla la instalación del mod, no hay reintento durante un rato. | El instalador marca el fallo en su resumen; correrlo de nuevo es seguro. |
| El alias `python3` de la Microsoft Store abre la tienda o falla. | El mod lo detecta (código distinto de 0 sin salida) y prueba `py -3` y `python`. |
| Una actualización de codebase-memory-mcp vuelve a poner `Bash` en su matcher. | Paso de comprobación en B4. El instalador del repo solo lo corre si falta el programa. |
| `exportar.sh --aplicar` desde una máquina aún no migrada devuelve las entradas viejas a la base. | `filtros.json` deja de permitir `guard-kill.py`, `guard-fable.py`, `guard-rm.py` y `jev-reintento.py` y permite `guardias.py`. |

## Migración de instalaciones existentes

`fusionar_settings.py` hoy **solo agrega**: un hook que se quita de la base se
queda en el `settings.json` del usuario. Sin migración, las instalaciones
existentes tendrían a la vez `guardias.py` y los tres guardias (más procesos que
antes) y el hook de `jev-reintento` junto al mod (Jev consultado dos veces). Por
eso:

1. `fusionar_settings.py` gana `HOOKS_RETIRADOS = {"guard-kill.py", "guard-fable.py", "guard-rm.py", "jev-reintento.py"}`.
   Antes de agregar, quita del destino cada hook `command` cuya `clave_hook`
   (nombre del script dentro de `~/.claude/`) esté en la lista. Quita también los
   grupos y eventos que queden vacíos y anota cada retiro en `cambios` («retira
   hook PreToolUse [Bash|PowerShell]: …»). El respaldo `settings.json.bak-<fecha>`
   ya se hace antes de escribir. Los hooks ajenos (Orca, cbm, los de la persona)
   no se tocan: su clave no es un script de `~/.claude/hooks` con esos nombres.
2. Los archivos `.py` se quedan en `~/.claude/hooks`: `guardias.py` los carga y el
   mod usa `jev-reintento.py --consultar`.
3. El mod nuevo entra en `marketplace.json`; el paso de mods del instalador ya
   instala todo lo que lista (y `update` lo instalado).
4. «Al día» corre el instalador cuando `main` cambia, así que la migración llega
   sola a las máquinas que lo tengan activo.

## Verificación de punta a punta

1. Suite del repo: `python3 -m unittest discover -s pruebas` en verde, y
   `claude plugin test mods/tablero` y `claude plugin test mods/jev-reintento` en
   verde.
2. **Statusline en la laptop:** con `HOME` temporal y un `settings.json` con el
   tablero activo, medir 10 ejecuciones con `pruebas/datos/statusline-ejemplo.json`
   y comparar con los 16 s de la versión de 7 procesos.
3. **Tablero con `--plugin-dir`** (lo corre el agente, AGENTS.md): anotar
   `actualizado` de `~/.claude/jev/limites.json`, correr
   `claude --plugin-dir mods/tablero -p "responde OK"` (en `-p` no corre la
   statusline: cualquier escritura viene del mod) y comprobar que `actualizado`
   avanzó y que `jev_limites.leer_limites` lo acepta.
4. **jev-reintento con `--plugin-dir`:** una sesión `-p` que corre dos veces el
   mismo comando Bash fallido. `decisiones.jsonl` gana una línea `tipo:
   "reintento"` (con `motivo: "sin respuesta"` si no hay clave de OpenRouter). Con
   `claude --debug`, ningún proceso de Python en los éxitos.
5. **Guardias:** `pruebas/datos/hook-taskkill.json` por stdin a
   `~/.claude/hooks/guardias.py` imprime `"permissionDecision": "deny"`.
6. **Instalador** con `HOME` temporal y un `settings.json` con los hooks viejos y una
   entrada ajena: quedan `guardias.py` y la entrada ajena, y desaparecen los cuatro
   retirados. En la laptop, después de fusionar, `/hooks` lo confirma.
7. Pasos de `mods-version` para cada mod: versión nueva, CHANGELOG,
   `claude plugin update`, `diff -rq` con la caché.

## Orden de entrega

Una rama (`perf/menos-procesos`), un commit por pieza, en este orden, para que
nunca falte quien escribe `limites.json`:

1. Statusline: respaldo del jq de WinGet (los cambios sin commit de hoy).
2. Statusline optimizada (1 jq, sin cat/tr/mktemp, 1 git, limpia temporales).
3. Tablero escribe `limites.json` (1.9.0).
4. Tablero: git cada 30 s (1.9.1).
5. Statusline: `limites.json` solo sin tablero.
6. `guardias.py`.
7. Base con `guardias.py`, retiro de hooks en `fusionar_settings.py`, filtros y
   documentación.
8. `jev-reintento.py --consultar`.
9. Mod `jev-reintento` 0.1.0.
10. Base sin `jev-reintento` y retiro del hook.
11. `memoria-maestra.py` con `timeout=`.
12. Documentación, CHANGELOG y verificación de punta a punta.

## Pasos manuales finales (fuera del repo)

No los hace el instalador ni van en el repo. Se hacen en la laptop después de
fusionar la rama y correr el instalador. Antes de tocar nada, copia de
`~/.claude/settings.json` a `settings.json.bak-manual-<fecha>`. Después,
comprobar que el JSON sigue siendo válido y revisar `/hooks` en una sesión nueva.

- **B1. Orca:** el usuario no la usa. Quitar cada hook cuyo comando sea
  `~/.orca/agent-hooks/claude-hook.cmd`, en todos los eventos, y los grupos que
  queden vacíos. Esas entradas no vienen del repo.
- **B4. codebase-memory-mcp:** el hook `hook-augment` de `PreToolUse` con matcher
  `Grep|Glob|Bash` lo escribe el instalador oficial de codebase-memory-mcp, no este
  repo. `instalar.ps1`/`instalar.sh` solo lo corren si el programa falta, y
  `fusionar_settings.py` no lo toca (su clave es el comando completo, no un script
  de `~/.claude/hooks`). Cambiar ese matcher a `Grep|Glob`. Se pierde el aumento de
  los `grep` hechos por Bash, que es lo que el usuario eligió. Volver a mirarlo
  después de cada actualización de codebase-memory-mcp.

La regla 6 de AGENTS.md («No edites `~/.claude/settings.json` a mano») es para el
agente que instala. Estos dos pasos son una decisión explícita del usuario y se
hacen con respaldo.
