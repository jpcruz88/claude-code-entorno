# Menos procesos: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que Claude Code lance menos procesos en cada llamada a herramienta y en cada actualización de la statusline, sin perder ninguna función.

**Architecture:**
- El uso de la cuenta (`limites.json`) lo escribe el mod `tablero` dentro del proceso de Claude. La statusline queda con un jq bajo `timeout` y, con el tablero activo, sin git.
- Los tres guardias de `PreToolUse` corren en un solo proceso (`guardias.py`), que llama al `main()` de cada uno y junta su salida.
- `jev-reintento` pasa a un mod con eventos `classic.*`. Solo lanza Python en el segundo fallo idéntico, para la consulta a Jev.
- `fusionar_settings.py` aprende a retirar hooks viejos de las instalaciones existentes.

**Tech Stack:** bash + jq (statusline), Python 3 con `unittest` (hooks, instalador), TypeScript de mods de Claude Code (`claude plugin test`).

**Spec:** `docs/superpowers/specs/2026-12-02-menos-procesos-design.md`

## Global Constraints

- Repo público: nada de rutas personales, correos, claves ni nombres de clientes en código, pruebas, mensajes ni documentos.
- Rama `perf/menos-procesos`. Un commit por tarea, en el orden de este plan.
- Commits en Conventional Commits en español, terminados solo en `Co-Authored-By: Claude <modelo real> <noreply@anthropic.com>`. Nunca `--no-verify`.
- Antes de cada commit: `find . -name '._*' -not -path './.git/*' -delete`.
- Pruebas de Python: `python3 -m unittest discover -s pruebas` (en Windows, `py -3` si no hay `python3`). Mods: `claude plugin test mods/<nombre>`.
- Los instaladores se prueban solo con `HOME` en una carpeta temporal.
- `instalar.ps1` conserva BOM y CRLF (no se toca en este plan).
- Formatos que no cambian: `limites.json` = `{"actualizado": <epoch s>, "five_hour": {"usado": n, "reinicio": <epoch s>}, "seven_day": {...}}`; `linea/<session_id>.json`; `decisiones.jsonl`.
- Mezcla de ventanas: mismo reinicio ±60 s → `{usado: max, reinicio: max}`; reinicio nuevo posterior en más de 60 s → gana el nuevo; anterior en más de 60 s → se conserva el actual.
- Pasos de `mods-version` en cada mod que cambie: prueba primero, suite del mod en verde, versión nueva en `mods/<nombre>/.claude-plugin/plugin.json` y en `.claude-plugin/marketplace.json`, entrada arriba del `CHANGELOG.md` del mod.
- No correr `./exportar.sh --aplicar` en esta rama: regenera `settings.base.json` desde la máquina, que aún no está migrada, y desharía las Tareas 7 y 10. El hook de pre-commit ya revisa privacidad y secretos.

## Review Focus

- **Rama sin tablero en un repo con HEAD separado o sin repo:** la línea sale igual que hoy (sin rama o sin `*`). La prueba va en la Tarea 2 (`test_rama_git` existente, más `test_head_separado_sin_rama`).
- **`resetsAt` ausente o con texto que no es fecha:** esa ventana no se escribe y la otra sí. La prueba va en la Tarea 3.
- **Entrada de `PreToolUse` rota o sin `tool_input`:** `guardias.py` no imprime nada y sale con 0. La prueba va en la Tarea 6.
- **`settings.json` con hooks ajenos en el mismo grupo que un guardia viejo:** se retira solo el guardia y el hook ajeno se queda. La prueba va en la Tarea 7.
- **Sin ningún intérprete de Python que arranque:** el mod de reintento calla y no rompe el resultado de la herramienta. La prueba va en la Tarea 9.

---

### Task 1: Statusline: jq de WinGet fuera del PATH (cambios ya hechos)

**Files:**
- Modify: `claude/statusline.sh` (ya modificado, sin commit)
- Test: `pruebas/test_statusline.py` (ya modificado: `buscar_bash`, `entorno_sin_jq`, `test_jq_de_winget_fuera_del_path`)

- [ ] **Step 1: Corre las pruebas.** `python3 -m unittest pruebas.test_statusline -v`. Esperado: OK (en Windows, con el bash de Git for Windows).
- [ ] **Step 2: Commit** con `fix(statusline): usar el jq de WinGet si aún no está en el PATH`.

### Task 2: Statusline optimizada

**Files:**
- Modify: `claude/statusline.sh`
- Test: `pruebas/test_statusline.py`

**Interfaces:**
- Produces: la misma salida y los mismos archivos que hoy. Variable `tablero` (`"1"` o vacío) calculada por el jq, que la Tarea 5 usa.

- [ ] **Step 1: Escribe las pruebas que fallan**, en una clase nueva `ProgramasLanzados`. Un `bin` temporal antepuesto al `PATH` tiene envoltorios `#!/bin/sh` para `jq`, `git`, `mv`, `cat`, `tr` y `mktemp`: cada uno anota su nombre en `$HOME/llamadas.txt` y hace `exec` del programa real (ruta absoluta sacada con `shutil.which` antes de cambiar el `PATH`).
  - `test_sin_tablero_un_jq_y_un_git`: con el ejemplo y `cwd` en un repo git temporal, `llamadas.txt` tiene `jq` 1 vez, `git` 1 vez y ninguna de `cat`, `tr` ni `mktemp`.
  - `test_con_tablero_sin_git`: con `enabledPlugins["tablero@claude-code-entorno"] = true`, `jq` 1 vez y `git` 0 veces.
  - `test_borra_temporales_huerfanos`: con `jev/limites.json` existente y un `jev/.limites.1.2` con mtime anterior, tras correr ya no existe `.limites.1.2`.
  - `test_head_separado_sin_rama`: en un repo con `git checkout --detach`, la salida no contiene `⎇`.
- [ ] **Step 2: Corre y confirma que fallan.** `python3 -m unittest pruebas.test_statusline.ProgramasLanzados -v`. Esperado: FAIL en las cuentas de `jq`, `cat`, `tr`, `mktemp` y `git`, y en el temporal huérfano.
- [ ] **Step 3: Implementa en `claude/statusline.sh`** la versión optimizada ya probada fuera del repo (equivalencia byte a byte en 6 casos):
  - stdin con `IFS= read -r -d '' entrada || true`;
  - `JQ` en variable (el jq de WinGet si falta en el `PATH`) y `vigilante=(/usr/bin/timeout -k 1 5)` solo si ese archivo es ejecutable;
  - un solo jq con `--rawfile previo` (`limites.json` o `/dev/null`) y `--rawfile ajustes` (`settings.json` o `/dev/null`). Ese jq devuelve, además de los campos de pantalla, `limites_json`, `sesion_id`, `linea_json` y `tablero`;
  - `\r` quitados con `${datos//$'\r'/}`;
  - `escribir_atomico carpeta destino prefijo contenido`: `mkdir -p` + `chmod 700` solo si falta la carpeta, borra `prefijo.*` más viejos que el destino (`-ot`), temporal `prefijo.$$.$RANDOM` y `mv -f`;
  - `color_pct` deja el color en `$cp`, sin subshell;
  - rama con un solo `git status --porcelain=v2 --branch`: `# branch.head` da la rama, `(detached)` es sin rama, y cualquier línea que no empiece por `#` marca `*`.
- [ ] **Step 4: Corre `python3 -m unittest pruebas.test_statusline -v`.** Esperado: OK, incluidas las clases `GuardaUso`, `Statusline` y `LineaParaTablero`, sin cambios.
- [ ] **Step 5: Commit** con `perf(statusline): un solo jq bajo timeout y una sola llamada a git`.

### Task 3: Tablero escribe `limites.json`

**Files:**
- Create: `mods/tablero/hooks/limites-escritura.ts`
- Create: `mods/tablero/tests/limites-escritura.test.ts`
- Create: `mods/tablero/tests/limites-registro.test.ts`
- Modify: `mods/tablero/hooks/register.tsx` (`session.start` cerca de la línea 815 y `session.measure` cerca de la 985)
- Modify: `mods/tablero/.claude-plugin/plugin.json` (1.8.1 → 1.9.0), `.claude-plugin/marketplace.json`, `mods/tablero/CHANGELOG.md`

**Interfaces:**
- Produces:
  ```ts
  export type CupoMotor = { kind: string; percentUsed: number; resetsAt?: string }
  /** JSON de limites.json mezclado con el previo, o null si no hay ventanas válidas. */
  export const mezclarLimites = (previo: string | null, cupos: readonly CupoMotor[], ahoraS: number): string | null
  ```

- [ ] **Step 1: Escribe las pruebas puras que fallan** en `limites-escritura.test.ts` (los mismos casos que `GuardaUso` en `pruebas/test_statusline.py`). Con `R = 1_900_000_000` y `iso = (s) => new Date(s * 1000).toISOString()`:
  - sin previo, `[{kind:'five_hour',percentUsed:23.5,resetsAt:iso(R)},{kind:'seven_day',percentUsed:41.2,resetsAt:iso(R+86400)}]` → `{actualizado: ahora, five_hour:{usado:23.5,reinicio:R}, seven_day:{usado:41.2,reinicio:R+86400}}`;
  - previo `five_hour {usado:50, reinicio:R}` y nuevo 30 con `R+40` → `{usado:50, reinicio:R+40}`;
  - nuevo con `R+3600` → gana el nuevo; nuevo con `R-3600` → se conserva el previo;
  - previo `"{roto"` → se escribe el nuevo;
  - `seven_day` sin `resetsAt` → solo `five_hour`; `resetsAt: "mañana"` → esa ventana fuera;
  - solo `spend_limit` o lista vacía → `null`;
  - `resetsAt` con offset `"2030-03-17T12:00:00-06:00"` → `reinicio` = `Date.UTC(2030,2,17,18)/1000`.
- [ ] **Step 2: Escribe la prueba de registro que falla** en `limites-registro.test.ts`. Con `on('env.get')` que devuelve `/h` para `HOME`, `on('fs.read')` que rechaza, y `on('fs.write')` y `on('fs.rename')` que anotan rutas y contenido, llama a `$.session.measure({context:{window:200_000}, rateLimits:[five_hour 19 %], changed:['rateLimits']})`. Espera:
  - una escritura en `/h/.claude/jev/.limites.<id>.tmp` y un `rename` a `/h/.claude/jev/limites.json`, con `five_hour.usado === 19`;
  - una segunda medición con `changed:['context']` antes de 60 s no escribe;
  - con `fs.write` que lanza, `$.session.measure` resuelve igual.
- [ ] **Step 3: Corre y confirma que fallan.** `claude plugin test mods/tablero`. Esperado: FAIL en los dos archivos nuevos (no existe el módulo, no hay escritura).
- [ ] **Step 4: Implementa `mezclarLimites`** en `limites-escritura.ts`, según la mezcla de Global Constraints. `reinicio = Math.floor(Date.parse(resetsAt) / 1000)` y fuera si no es finito.
- [ ] **Step 5: Conecta en `register.tsx`** una función `escribirLimites($, cupos, forzar)`:
  - va en fila con una promesa encadenada (como `colaConversaciones`);
  - recuerda la hora de la última escritura en el módulo y escribe si `forzar` o si pasaron 60 s;
  - lee el previo con `$.fs.read(...).catch(() => null)`, hace `$.fs.write` al temporal y `$.fs.rename`, todo dentro de `.catch(() => undefined)`.

  Se llama con `void` en `session.measure` (`forzar = e.changed.includes('rateLimits')`) y en `session.start` con `u.rateLimits` (`forzar = true`).
- [ ] **Step 6: Corre `claude plugin test mods/tablero`.** Esperado: todo en verde.
- [ ] **Step 7: Versión y CHANGELOG.** 1.9.0 en `plugin.json` y en `marketplace.json`. Entrada «1.9.0: el tablero escribe `~/.claude/jev/limites.json` con el uso de la cuenta, con la misma mezcla que la statusline».
- [ ] **Step 8: Commit** con `feat(tablero): escribir limites.json desde el motor`.

### Task 4: Tablero: git cada 30 s

**Files:**
- Modify: `mods/tablero/hooks/register.tsx` (línea 153, el comentario, y `vueltaSegura`, cerca de la 765)
- Modify: `mods/tablero/.claude-plugin/plugin.json` (texto de `extras`: «git (lanza git cada 30 s)»; versión 1.9.1), `.claude-plugin/marketplace.json`, `mods/tablero/README.md` (línea 35), `mods/tablero/CHANGELOG.md`
- Test: `mods/tablero/tests/unificado.test.tsx`

- [ ] **Step 1: Escribe la prueba que falla**, `test('git se mira al arrancar y cada 30 s')`. Usa el `motor` existente con un contador de `argv[0]==='git' && argv[1]==='diff'`. Tras `preparar` y `reloj.advance(50_000)`, espera que el contador valga 2 (vueltas 0 y 3).
- [ ] **Step 2: Corre y confirma que falla.** `claude plugin test mods/tablero`. Esperado: FAIL, el contador vale 6 o más.
- [ ] **Step 3: Implementa.** En `vueltaSegura`: `if (cfg.extras.has('git') && n % 3 === 0) tareas.push(leerGit($))`. El reloj sigue en 10 s.
- [ ] **Step 4: Corre `claude plugin test mods/tablero`.** Esperado: todo en verde.
- [ ] **Step 5: Versión 1.9.1 y CHANGELOG** («git cada 30 s en vez de cada 10 s: 4 procesos por minuto en vez de 12»).
- [ ] **Step 6: Commit** con `perf(tablero): sondear git cada 30 s`.

### Task 5: Statusline: `limites.json` solo sin tablero

**Files:**
- Modify: `claude/statusline.sh` (el bloque que llama a `escribir_atomico` para `limites.json`)
- Test: `pruebas/test_statusline.py`

- [ ] **Step 1: Cambia y añade pruebas** en `LineaParaTablero`:
  - `test_silencio_con_tablero`: ahora `assertFalse((home/".claude/jev/limites.json").exists())`, y la línea sigue existiendo.
  - `test_sin_tablero_escribe_limites`: con `con_tablero(False)` y `rate_limits`, `limites.json` existe y `linea/abc.json` también.
  - `test_con_tablero_un_jq_y_un_mv`, en `ProgramasLanzados`: con el tablero, `llamadas.txt` tiene exactamente `jq` y `mv`, una vez cada uno.
- [ ] **Step 2: Corre y confirma que fallan.** `python3 -m unittest pruebas.test_statusline -v`. Esperado: FAIL en `test_silencio_con_tablero` y en la cuenta de `mv` (2).
- [ ] **Step 3: Implementa.** Escribe `limites.json` solo si `[ -z "$tablero" ]`.
- [ ] **Step 4: Corre `python3 -m unittest pruebas.test_statusline -v`.** Esperado: OK.
- [ ] **Step 5: Mide en la laptop.** Con `HOME` temporal y tablero activo: `time (for i in 1 2 3 4 5 6 7 8 9 10; do bash claude/statusline.sh < pruebas/datos/statusline-ejemplo.json >/dev/null; done)`. Anota el tiempo por ejecución en el mensaje del commit (la referencia es 16 s con 7 procesos).
- [ ] **Step 6: Commit** con `perf(statusline): con el tablero no escribe limites.json ni llama a git`.

### Task 6: `guardias.py`, un solo proceso para los tres guardias

**Files:**
- Create: `claude/hooks/guardias.py` (modo git `100755`: `git update-index --chmod=+x claude/hooks/guardias.py`)
- Test: `pruebas/test_guardias.py`

**Interfaces:**
- Produces: `guardias.py` lee el evento `PreToolUse` por stdin e imprime cero o un JSON `hookSpecificOutput`. Expone `revisar(crudo: bytes) -> str` (lo que imprimiría, `""` si nada) para las pruebas.

- [ ] **Step 1: Escribe las pruebas que fallan** en `pruebas/test_guardias.py`. `correr(script, evento)` lanza `sys.executable script` con el evento por stdin y devuelve stdout.
  - `test_equivalencia`: para cada `(tool_name, tool_input)` de la batería, la salida de `guardias.py` es igual a la de cada guardia por separado, filtrando por su matcher (kill: Bash/PowerShell; rm: Bash; fable: todas). Si solo uno imprime, se compara byte a byte. Batería:
    - Bash: `taskkill /IM node.exe /F`, `pkill -f cat`, `kill 999999`, `ls`, `cd sub && rm -f build/*`, `claude --model fable -p x`;
    - PowerShell: `Stop-Process -Name node`, `Get-Process`;
    - Write: un `settings.json` con `"model": "claude-fable-5-1"`;
    - Edit: el de `test_edit_que_solo_cambia_el_nombre_del_modelo_se_bloquea`;
    - Agent: `model: "haiku"`;
    - Workflow: un script con `model: 'fable'`.
  - `test_dos_bloqueos_un_deny`: Bash `pkill -f node; claude --model fable` → un JSON, `permissionDecision == "deny"`, y su motivo contiene el motivo de `guard-kill.py` y el de `guard-fable.py`, en ese orden, separados por `"\n\n"`.
  - `test_entrada_rota_no_bloquea`: `"esto no es json"`, `""` y `{"tool_name":"Bash"}` → salida vacía y código 0.
  - `test_ejemplo_de_agents_md`: `pruebas/datos/hook-taskkill.json` → `deny`.
- [ ] **Step 2: Corre y confirma que fallan.** `python3 -m unittest pruebas.test_guardias -v`. Esperado: FAIL (no existe `guardias.py`).
- [ ] **Step 3: Implementa `guardias.py`.**
  - Constante `GUARDIAS = [("guard-kill.py", {"Bash","PowerShell"}), ("guard-rm.py", {"Bash"}), ("guard-fable.py", None)]` (`None` = todas).
  - Cada script se carga con `importlib.util.spec_from_file_location` desde la carpeta de `guardias.py`, con nombre de módulo propio.
  - Su `main()` corre con `sys.stdin = io.TextIOWrapper(io.BytesIO(crudo), encoding="utf-8")` y `sys.stdout` en un `io.StringIO`, y se restauran después.
  - `SystemExit` se atrapa; cualquier otra excepción de un guardia lo salta.
  - Combinar: una sola salida se pasa tal cual; varias `deny` se unen en un JSON con los motivos unidos por `"\n\n"`.
  - `sys.dont_write_bytecode = True`, como `guard-rm.py`.
- [ ] **Step 4: Corre `python3 -m unittest pruebas.test_guardias pruebas.test_guard_kill pruebas.test_guard_fable pruebas.test_guard_rm -v`.** Esperado: OK.
- [ ] **Step 5: Commit** con `perf(hooks): un solo proceso para guard-kill, guard-rm y guard-fable`.

### Task 7: Base con `guardias.py` y retiro de los guardias viejos

**Files:**
- Modify: `claude/settings.base.json` (PreToolUse)
- Modify: `herramientas/fusionar_settings.py` (`HOOKS_RETIRADOS`, función nueva `_retirar_hooks`, llamada en `fusionar`)
- Modify: `herramientas/filtros.json` (`hooks_permitidos`)
- Modify: `pruebas/test_fusionar_settings.py`, `pruebas/test_config_completa.py`, `pruebas/test_instalar.py:154-155,194`
- Modify: `AGENTS.md` (Windows, pasos 3, 4 y 6; Mac, paso 5), `claude/rules/matar-procesos.md`, `claude/rules/nunca-fable.md`, `herramientas/plantillas/matar-procesos-windows.md`, y `README.md` y `docs/GUIA-DE-USO.md` donde nombren `guard-kill.py` como hook de settings

**Interfaces:**
- Produces: `HOOKS_RETIRADOS: set[str]` en `fusionar_settings.py` (la Tarea 10 le añade `jev-reintento.py`); `_retirar_hooks(destino_hooks: dict, cambios: list) -> None`.

- [ ] **Step 1: Escribe las pruebas que fallan** en `test_fusionar_settings.py`. Añade `"guardias.py"` a `TODOS`.
  - `test_base_usa_guardias`: la base preparada tiene en PreToolUse `("Agent|Task|Workflow|Bash|PowerShell|Write|Edit|NotebookEdit", "python3 ~/.claude/hooks/guardias.py")` con `python_hooks="python3"`, y ninguna clave `guard-kill.py`, `guard-fable.py` ni `guard-rm.py`.
  - `test_retira_guardias_viejos_y_conserva_ajenos`: el destino tiene en un mismo grupo `Bash|PowerShell` `guard-kill.py` y un hook ajeno `~/.orca/x.cmd`, y además `guard-fable.py` y `guard-rm.py` en sus grupos. El resultado no tiene ninguno de los tres, conserva `~/.orca/x.cmd`, tiene `guardias.py`, y `cambios` incluye tres líneas que empiezan por `retira hook PreToolUse`.
  - `test_retirar_es_idempotente`: aplicar dos veces → la segunda imprime «ya estaba al día».
  - `test_grupo_vacio_se_borra`: un grupo que solo tenía `guard-rm.py` desaparece.
  - Las pruebas existentes que usan `guard-kill.py` como ejemplo de fusión (líneas 51 y 79-96) pasan a usar `guardias.py`, con la misma intención (base adaptada; hook ya instalado para Bash al que solo le falta PowerShell).

  En `test_config_completa.py`, `test_hook_fable_en_el_repo_registrado_y_exportado` pasa a comprobar `guardias.py` en la base y en `hooks_permitidos`, y que `guard-fable.py` ya no está en `hooks_permitidos`. En `test_instalar.py`, `guard-kill.py` → `guardias.py` en el comando, y el archivo `guard-kill.py` sigue copiado.
- [ ] **Step 2: Corre y confirma que fallan.** `python3 -m unittest pruebas.test_fusionar_settings pruebas.test_config_completa -v`. Esperado: FAIL.
- [ ] **Step 3: Implementa.**
  - Base: la entrada `{"type":"command","command":"~/.claude/hooks/guardias.py","timeout":15}` con el matcher de la unión sustituye a las de `guard-kill.py`, `guard-fable.py` y `guard-rm.py`.
  - `_retirar_hooks` recorre cada evento y grupo del destino y quita los hooks `command` con `clave_hook(...) in HOOKS_RETIRADOS`. Anota `"retira hook %s [%s]: %s" % (evento, matcher or "todos", comando)`, borra los grupos sin hooks y los eventos sin grupos. `fusionar` la llama antes de `_fusionar_hooks`.
  - `filtros.json`: quita `guard-kill.py`, `guard-rm.py` y `guard-fable.py` y añade `"guardias.py": {"matcher": "Agent|Task|Workflow|Bash|PowerShell|Write|Edit|NotebookEdit"}`.
  - Docs:
    - AGENTS.md verifica con `Select-String … 'guardias.py'` / `grep -E '"statusLine"|guardias.py'` y pasa el ejemplo a `guardias.py`; `/hooks` muestra `guardias.py`.
    - Las reglas dicen «`guard-kill.py` (lo corre `guardias.py` en PreToolUse)» y lo mismo para `guard-fable.py`.
- [ ] **Step 4: Corre `python3 -m unittest discover -s pruebas`.** Esperado: OK.
- [ ] **Step 5: Comprueba el instalador con `HOME` temporal.** `python3 herramientas/instalar_comun.py --plataforma unix --sin-codebase-memory --sin-skills --sin-mods --sin-herdr --sin-terminal --sin-opencode --sin-opencode-config --sin-nvim` con `HOME` en una carpeta con un `settings.json` que tiene los tres guardias y una entrada ajena. Esperado: las líneas `retira hook` y `guardias.py` en el `settings.json` resultante.
- [ ] **Step 6: Commit** con `perf(settings): guardias.py en lugar de tres hooks y retiro de los viejos`.

### Task 8: `jev-reintento.py --consultar`

**Files:**
- Modify: `claude/hooks/jev-reintento.py` (sacar de `evaluar` la parte posterior a `cuenta == 2` a `consultar_y_registrar`; modo `--consultar` en `main`)
- Test: `pruebas/test_jev_reintento.py`

**Interfaces:**
- Produces: `python3 jev-reintento.py --consultar` lee `{"session_id": str, "tool_name": str, "error": str}` y imprime `{"hookSpecificOutput": {"hookEventName": "PostToolUseFailure", "additionalContext": <nota>}}` o nada. Sale siempre con 0. `consultar_y_registrar(home, sesion, herramienta, error_normal, evento) -> str | None`.

- [ ] **Step 1: Escribe las pruebas que fallan**, en una clase `Consultar` con el `ServidorJev` falso existente:
  - `test_consultar_da_la_nota_sin_contar`: con respuesta `parar_y_preguntar` 0,88, una sola llamada `--consultar` hace una petición, imprime la nota (`"Jev (p=0.88): parar y preguntar al usuario. Mismo error dos veces en Bash."`) y no crea `estado.json`.
  - `test_consultar_normaliza_lo_que_sale`: el encargo enviado no contiene `RUTA_SECRETA` ni `NUMERO_LARGO`.
  - `test_consultar_registra_en_decisiones`: `decisiones.jsonl` gana una línea `tipo: "reintento"` sin el error crudo.
  - `test_consultar_sin_jev_calla`: sin servidor → stdout vacío, código 0, línea con `motivo: "sin respuesta"`.
  - `test_consultar_entrada_rota_calla`: stdin `"x"` → vacío, código 0.
- [ ] **Step 2: Corre y confirma que fallan.** `python3 -m unittest pruebas.test_jev_reintento -v`. Esperado: FAIL en `Consultar`.
- [ ] **Step 3: Implementa.** `evaluar` llama a `consultar_y_registrar` con el mismo resultado de hoy. `main` mira `"--consultar" in sys.argv[1:]`, normaliza `error` y llama con `evento="PostToolUseFailure"`.
- [ ] **Step 4: Corre `python3 -m unittest pruebas.test_jev_reintento -v`.** Esperado: OK, también las pruebas viejas.
- [ ] **Step 5: Commit** con `feat(jev): modo --consultar en jev-reintento para el mod`.

### Task 9: Mod `jev-reintento` 0.1.0

**Files:**
- Create: `mods/jev-reintento/.claude-plugin/plugin.json` (`name: "jev-reintento"`, `version: "0.1.0"`, descripción «Si una herramienta falla dos veces seguidas con el mismo error, pregunta a Jev si reintentar, cambiar de enfoque o parar»)
- Create: `mods/jev-reintento/hooks/hooks.json` (`{ "modules": ["./register.ts"] }`), `mods/jev-reintento/tsconfig.json` (como el de `guard-kill-visible`), `mods/jev-reintento/README.md`, `mods/jev-reintento/CHANGELOG.md`
- Create: `mods/jev-reintento/hooks/cuenta.ts`, `mods/jev-reintento/hooks/cuenta.test.ts`
- Create: `mods/jev-reintento/hooks/register.ts`, `mods/jev-reintento/hooks/register.test.ts`
- Modify: `.claude-plugin/marketplace.json` (entrada nueva, orden alfabético)

**Interfaces:**
- Consumes: `jev-reintento.py --consultar` (Tarea 8).
- Produces:
  ```ts
  export const normalizarError = (texto: string): string
  export type Cuentas = Map<string, { herramienta: string; error: string; cuenta: number }>
  export const registrarFallo = (c: Cuentas, sesion: string, herramienta: string, errorNormal: string): number
  export const reiniciar = (c: Cuentas, sesion: string, herramienta: string): void
  ```

- [ ] **Step 1: Escribe las pruebas puras que fallan** en `cuenta.test.ts`:
  - `normalizarError` reproduce los casos de `Normalizar` en `pruebas/test_jev_reintento.py`: quita `C:\x\y.txt`, `/opt/secreto/archivo.txt`, `2026-12-02T10:00:00Z`, `10:00:01` y `9876543210`; colapsa espacios; corta a 200.
  - `registrarFallo`: misma herramienta y error → 1, 2, 3; otro error → 1; otra sesión → independiente.
  - `reiniciar`: con la misma herramienta pone 0; con otra no toca nada.
- [ ] **Step 2: Escribe las pruebas de registro que fallan** en `register.test.ts`:
  - `on('env.get')` da `/h` a `HOME`; `on('fs.stat')` dice que el script existe; `on('process.run')` anota el argv y responde `{exitCode:0, stdout:'{"hookSpecificOutput":{"hookEventName":"PostToolUseFailure","additionalContext":"Jev (p=0.88): parar y preguntar al usuario. Mismo error dos veces en Bash."}}', stderr:''}`.
  - `test('el segundo fallo igual consulta a Jev y devuelve la nota')`: dos `$.classic.PostToolUseFailure({session_id:'s', tool_name:'Bash', tool_input:{command:'ls /a/b'}, tool_use_id:'t1', error:'No existe /a/b 12'})` (el kit de pruebas expone `$.classic.<Evento>`; el éxito es `$.classic.PostToolUse`). La primera respuesta no trae `additionalContext`; la segunda trae la nota. `process.run` se llamó 1 vez, con argv que acaba en `/h/.claude/hooks/jev-reintento.py`, `--consultar` y stdin con `tool_name: "Bash"`.
  - `test('un éxito no lanza procesos y reinicia la cuenta')`: fallo, `PostToolUse` de Bash, fallo → 0 llamadas a `process.run`.
  - `test('una interrupción no cuenta')`: con `is_interrupt: true` dos veces → 0 llamadas.
  - `test('si python3 no arranca prueba py -3')`: el primer `process.run` lanza y el segundo responde. Se pide `['py','-3',…]` y sale la nota.
  - `test('sin intérprete calla')`: todos lanzan → sin `additionalContext`, sin error.
- [ ] **Step 3: Corre y confirma que fallan.** `claude plugin test mods/jev-reintento`. Esperado: FAIL (no existen los módulos).
- [ ] **Step 4: Implementa `cuenta.ts`.** Mismos patrones que el Python: `RUTA_WINDOWS = /\b[A-Za-z]:\\[^\s'"`<>|]*/g`, `RUTA_UNIX = /(?<![\w.])\/[^\s'"`<>|]*/g`, marca de tiempo, hora y `\d+`, en ese orden, sustituidos por espacio.
- [ ] **Step 5: Implementa `register.ts`.**
  - `classic.PostToolUse`: `reiniciar` y `return next(e)`.
  - `classic.PostToolUseFailure`: `const r = await next(e)`. Si `is_interrupt` o la cuenta ≠ 2, `return r`. Si no, `consultar($, e)` y, con nota, `return { ...r, additionalContext: r.additionalContext ? r.additionalContext + '\n' + nota : nota }`.
  - `consultar`:
    - casa con `HOME`/`USERPROFILE`; el script existe (`$.fs.stat`);
    - intérpretes `[['python3'], ['py','-3'], ['python']]`, con el que funcionó memorizado en el módulo;
    - `$.process.run([...interp, script, '--consultar'], { stdin, timeoutMs: 10_000 })`;
    - un rechazo, o un código ≠ 0 sin stdout, pasa al siguiente;
    - la nota sale de `JSON.parse(stdout).hookSpecificOutput.additionalContext`;
    - todo dentro de `try`: un fallo devuelve `null`.
  - Los dos hooks llevan `.catch(($, e, next) => next(e))`.
- [ ] **Step 6: Corre `claude plugin test mods/jev-reintento`.** Esperado: todo en verde. Corre también `python3 -m unittest pruebas.test_mods -v`. Esperado: OK (`test_lista_cada_carpeta_de_mods` y la versión del marketplace igual a la del plugin).
- [ ] **Step 7: CHANGELOG del mod** con `## 0.1.0`: «Sustituye al hook `jev-reintento.py` de settings. Mismo comportamiento; sin procesos en los éxitos. La cuenta vive en memoria de la sesión».
- [ ] **Step 8: Commit** con `feat(jev-reintento): mod que consulta a Jev al repetirse un fallo`.

### Task 10: Base sin el hook `jev-reintento` y retiro en instalaciones existentes

**Files:**
- Modify: `claude/settings.base.json` (quita `PostToolUse` y `PostToolUseFailure`)
- Modify: `herramientas/fusionar_settings.py` (`HOOKS_RETIRADOS` += `"jev-reintento.py"`)
- Modify: `herramientas/filtros.json` (quita `jev-reintento.py`)
- Modify: `pruebas/test_config_completa.py`, `pruebas/test_fusionar_settings.py`, `pruebas/test_mods_retirados.py`

- [ ] **Step 1: Escribe las pruebas que fallan.**
  - `test_config_completa.py`: `test_reintento_en_fallos_y_en_exitos` pasa a `test_reintento_es_un_mod`. La base no tiene `PostToolUse` ni `PostToolUseFailure`, existe `mods/jev-reintento/.claude-plugin/plugin.json`, y `jev-reintento.py` y `jev_cliente.py` siguen en `claude/hooks`. `jev-reintento.py` ya no está en `hooks_permitidos`.
  - `test_fusionar_settings.py`, `test_retira_jev_reintento`: un destino con el hook en `PostToolUse` y `PostToolUseFailure` (`*`) junto a un hook ajeno en `PostToolUseFailure` → quedan solo el ajeno y su evento; `PostToolUse` desaparece si queda vacío.
  - `test_mods_retirados.py`, `test_instala_el_mod_de_reintento`: con el `claude` falso, `llamadas-claude.txt` contiene `plugin install jev-reintento@claude-code-entorno --scope user`.
- [ ] **Step 2: Corre y confirma que fallan.** `python3 -m unittest pruebas.test_config_completa pruebas.test_fusionar_settings pruebas.test_mods_retirados -v`. Esperado: FAIL en las tres nuevas (en Windows, `test_mods_retirados` se omite: córrela en Mac/Linux o en el CI).
- [ ] **Step 3: Implementa** los cambios de base, `HOOKS_RETIRADOS` y filtros.
- [ ] **Step 4: Corre `python3 -m unittest discover -s pruebas`.** Esperado: OK.
- [ ] **Step 5: Commit** con `perf(settings): jev-reintento pasa a mod y se retira el hook`.

### Task 11: `memoria-maestra.py` con tope de tiempo

**Files:**
- Modify: `claude/hooks/memoria-maestra.py` (`git` en la línea 85 y el commit de `_commit_y_subir`, líneas 137-139)
- Test: `pruebas/test_memoria_maestra.py`

**Interfaces:**
- Produces: `git(cwd, *args, timeout=TIEMPO_LOCAL) -> subprocess.CompletedProcess`; `TIEMPO_LOCAL = 5`, `TIEMPO_RED = 15`.

- [ ] **Step 1: Escribe las pruebas que fallan:**
  - `test_git_con_tiempo_agotado_falla_sin_lanzar`: con `subprocess.run` del módulo sustituido por uno que lanza `subprocess.TimeoutExpired(cmd, 5)`, `git(tmp, "status")` devuelve `returncode == 124` y `stdout == ""`.
  - `test_toda_llamada_de_los_hooks_lleva_timeout`: con `ast`, cada llamada a `subprocess.run` fuera de `modo_configurar` tiene la palabra clave `timeout`.
  - `test_pull_y_push_usan_tiempo_de_red`: con un `subprocess.run` espía y el remoto falso existente, `sincronizar(clon)` llama a `pull` y `push` con `timeout=15` y al resto con `timeout=5`.
- [ ] **Step 2: Corre y confirma que fallan.** `python3 -m unittest pruebas.test_memoria_maestra -v`. Esperado: FAIL en las tres.
- [ ] **Step 3: Implementa.** `git` pasa `timeout` y atrapa `TimeoutExpired`. Las llamadas `pull`, `push` y `fetch` pasan `timeout=TIEMPO_RED`. El commit usa `git(clon, *_identidad(clon), "commit", …)`; `_identidad` ya devuelve las opciones `-c` que van antes del subcomando.
- [ ] **Step 4: Corre `python3 -m unittest discover -s pruebas`.** Esperado: OK.
- [ ] **Step 5: Commit** con `fix(memoria): tope de tiempo a cada git de inicio y fin`.

### Task 12: Documentación, CHANGELOG y verificación de punta a punta

**Files:**
- Modify: `CHANGELOG.md` (raíz, «Sin publicar»), `AGENTS.md` (el número de mods y la lista si nombra los hooks), `README.md` (sección de hooks y mods)

- [ ] **Step 1: CHANGELOG raíz.** Una entrada por pieza: statusline mínima, `guardias.py`, mod `jev-reintento`, tablero 1.9.0/1.9.1, memoria con tope de tiempo, y la migración automática de `settings.json` (con respaldo).
- [ ] **Step 2: Suite completa.** `python3 -m unittest discover -s pruebas`, `claude plugin test mods/tablero` y `claude plugin test mods/jev-reintento`. Esperado: todo en verde; muestra la salida real.
- [ ] **Step 3: Tablero con `--plugin-dir`.**
  - Anota `actualizado` de `~/.claude/jev/limites.json`.
  - Corre `claude --plugin-dir mods/tablero -p "responde OK"`.
  - Comprueba que `actualizado` avanzó y que `python3 -c "import sys; sys.path.insert(0,'claude/hooks'); import jev_limites, time, os; print(jev_limites.leer_limites(os.path.expanduser('~'), time.time()))"` no imprime `None`.
- [ ] **Step 4: jev-reintento con `--plugin-dir`.** `claude --plugin-dir mods/jev-reintento --debug -p "Corre dos veces seguidas el comando Bash: ls /no/existe/xyz"`. Esperado: una línea nueva `tipo: "reintento"` al final de `~/.claude/jev/decisiones.jsonl`, y en el log de depuración ningún `process.run` en los éxitos. Mientras el hook viejo siga en el `settings.json` real habrá dos líneas: es esperado hasta correr el instalador.
- [ ] **Step 5: Instalar y actualizar los mods** (pasos 6 y 7 de `mods-version`), después de fusionar la rama a `main` y correr el instalador:
  - `claude plugin update tablero@claude-code-entorno` y `claude plugin install jev-reintento@claude-code-entorno --scope user`;
  - `diff -rq ~/.claude/plugins/cache/claude-code-entorno/<mod>/<versión> mods/<mod>` sin diferencias (salvo `.gitignore` y `node_modules`);
  - en `settings.json`, `guardias.py` sí y los cuatro hooks retirados no.
- [ ] **Step 6: Guardias instalados.** `py -3 ~/.claude/hooks/guardias.py < pruebas/datos/hook-taskkill.json` imprime `"permissionDecision": "deny"`.
- [ ] **Step 7: Commit** con `docs: menos procesos por herramienta y por statusline`. Fusiona la rama según `git.md` (CI en verde). Dile al usuario que reinicie Claude una vez y que mire `/hooks` y la línea de estado.

### Task 13 (manual, fuera del repo): Orca y codebase-memory sin Bash

No se comitea nada. Después de la Tarea 12, en la laptop:

- [ ] **Step 1: Respaldo.** `cp ~/.claude/settings.json ~/.claude/settings.json.bak-manual-$(date +%Y%m%d-%H%M%S)`.
- [ ] **Step 2: B1.** Quita cada hook cuyo comando acabe en `/.orca/agent-hooks/claude-hook.cmd`, en todos los eventos, y los grupos y eventos vacíos.
- [ ] **Step 3: B4.** En `PreToolUse`, el grupo del hook `codebase-memory-mcp` con `args: ["hook-augment"]` pasa de `Grep|Glob|Bash` a `Grep|Glob`.
- [ ] **Step 4: Comprueba.** `python3 -m json.tool ~/.claude/settings.json >/dev/null` sale con 0. En una sesión nueva, `/hooks` no muestra Orca, y en `PreToolUse` de Bash solo queda `guardias.py`.
