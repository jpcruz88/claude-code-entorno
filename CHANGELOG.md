# Cambios

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las
versiones, [SemVer](https://semver.org/lang/es/). La versión actual está en `VERSION`;
cada una se publica sola en [Releases](https://github.com/jpcruz88/claude-code-entorno/releases).
Las entradas anteriores a la 1.0.0 van por fecha. Los mods tienen su propia versión y su
propio changelog en `mods/<nombre>/`.

## 2.1.0 — 2026-12-23

- **Aviso de sesión cargada (tablero 1.13.0):** desde la quinta compactación, el tablero dice que conviene abrir una sesión nueva y si el handoff está al día para hacerlo sin perder el hilo.

## 2.0.2 — 2026-12-23

- **El handoff llega siempre a Claude:** Claude Code recorta a una vista previa de 2,000 caracteres lo que pase de 10,000, y un `handoff.md` largo se perdía al abrir y en cada compactación. Ahora el hook entrega el principio y el final dentro del límite, y dice qué líneas faltan.
- **El handoff se mantiene al día en sesiones largas:** al compactar, si lleva más de 12 horas sin tocarse, no existe o no cabe, el hook pide actualizarlo antes de seguir. Antes dependía de cerrar la sesión o de que el usuario escribiera justo antes de compactar.
- Reglas: `memoria.md` fija el handoff como estado actual (menos de 8,000 caracteres, lo viejo a `handoff-historial.md`) y `avisos.md` deja de pedir esperas encadenadas en primer plano, que contradecían a `subagentes-rapidos.md`.

## 2.0.1 — 2026-12-23

- **Tope falso de uso:** al reiniciarse el cupo sin cambiar su fecha, el entorno seguía creyendo el uso anterior y bajaba todo a Haiku. Ahora el dato nuevo puede bajar.
- **`/model` ya no se bloquea:** por encima del ritmo semanal pide confirmación en lugar de rechazar el cambio (tablero 1.12.4).

## 2.0.0 — 2026-12-22

- **Cambio de dirección:** el repo pasa de `claude-code-entorno` a `exoesqueleto`, y con él el marketplace de los mods (`tablero@exoesqueleto`), `~/.config/exoesqueleto` y las tareas programadas. El instalador migra solo una instalación anterior y conserva las opciones del tablero y los mods apagados. La carpeta de un clon que ya existe se queda como está; GitHub redirige la dirección vieja.

## 1.1.0 — 2026-12-22

- El entorno se llama **Exoesqueleto**. La dirección del repo y los comandos de instalación no cambian.

## 1.0.0 — 2026-12-22

- El repo pasa a tener versiones: archivo `VERSION`, release automática al llegar a `main` y revisión en el CI de que cada cambio suba la versión.
- Skills `grilling`, `domain-modeling` y `codebase-design`: `grill-me` e `improve-codebase-architecture` las llaman y fallaban con «Unknown skill».
- Regla nueva `comandos-legibles.md`: los agentes escriben los scripts en archivos y usan comandos cortos, para que Claude Code no pida confirmación porque no puede leer el comando.
- «Al día» actualiza impeccable con su propio instalador (skill, agentes y motor), sin tocar hooks. Una skill que falla al actualizarse ya no cuenta como al día aunque el comando salga con 0.
- Esfuerzo `medium` para `claude-opus-5-6` y `claude-sonnet-5-6`. La auditoría avisa de los modelos usados sin esfuerzo configurado y de familias que el guardián no conoce.
- `herramientas/auditoria.py`: informe de lo que falta en el entorno y el repo. Opcional; `--programar` la corre los días 1 y 15 en Mac.
- «Al día» avisa en el tablero cuando aparece una skill copiada a mano, que nada actualizaría.
- Repo: CI también en macOS, Dependabot para las acciones, plantillas de issue y de PR.
- «Al día» actualiza también REA (`rea update`), si está instalado, y reinstala su skill donde ya estaba (`rea setup`).
- Superpowers sale del marketplace de su autor (`obra/superpowers-marketplace`): el directorio oficial lo tenía fijado en 7.0.2. El instalador quita la copia vieja. Regla nueva `skills-al-dia.md`: todo lo que se instale debe poder actualizarse solo.
- Seguridad: la memoria maestra reconoce los tokens `glpat-` de GitLab y rechaza las URL con parámetros; el respaldo con Haiku no lanza un `claude` que esté en la carpeta del proyecto.
- Jev: deja de preguntar por el esfuerzo (de 409 decisiones medidas, 7 cambiaron algo). Respaldo opcional con Haiku cuando no hay Jev: `"respaldo": "haiku"` en `~/.claude/jev/config.json`. Usa `claude -p` con tu sesión de Claude, sin otra clave, y solo puede bajar el modelo.
- tablero 1.12.2: la caja JEV refleja esos dos cambios. Ver `mods/tablero/CHANGELOG.md`.
- tablero 1.12.1: en reposo ya no redibuja el panel cada 5 s si nada cambió. Ver `mods/tablero/CHANGELOG.md`.
- Documentación: corrige cuatro enlaces rotos, la versión del tablero y el número de hooks; `test_documentacion.py` lo revisa desde ahora.
- Actualización automática: los mods se actualizan desde la misma copia del repo que usa «Al día» (si el marketplace apuntaba a otra, el instalador lo corrige); unos cambios locales en `~/.config/opencode` son un aviso y ya no hacen fallar la instalación; y si el instalador falla, «Al día» enseña la causa y no la cabecera.
- Memoria maestra: la subida corre en segundo plano y junta los cambios de varios turnos en un commit (antes cada turno esperaba a git y a la red). Una subida fallida se reintenta aunque no haya cambios nuevos.
- Memoria maestra en otros servidores (Azure DevOps, GitLab, Bitbucket u otro git) con `--remoto <URL> --confirmo-privado`. Cambiar de repo ya sube al nuevo, se respeta la rama principal del remoto, una URL inaccesible termina en error sin tocar nada y se rechazan las URL con contraseña o token.
- Opción `--sin-statusline` / `-SinStatusline` del instalador: no deja la línea de estado (el tablero 1.12 ya muestra cache, cupos, costo y PR). Quita solo la propia y respeta una ajena.
- Rendimiento en Windows de empresa (cada proceso nuevo cuesta cerca de 1 s por los antivirus):
  - `claude/hooks/contexto-sesion.py`: un solo proceso por mensaje (y al abrir la sesión) para `caveman-activo.py`, `aviso-modelo.py` y `jev-sesion.py`, que eran tres. Jev en sombra solo se lanza (en segundo plano) si está encendido. El instalador retira esos tres hooks de `UserPromptSubmit` y `SessionStart` (`HOOKS_RETIRADOS_EN`); `aviso-modelo.py` sigue en `PreModelSwitch`.
  - `instalar.ps1`: los hooks llaman al `python.exe` real, no a `py -3` (el lanzador abre dos procesos por hook).
  - Instalador: `~/.claude/jev` queda con permisos 0700, borra de la caché de plugins las versiones viejas de cada mod, y si Windows no deja crear el enlace de `gomodel` (WinError 1314) copia el archivo en vez de fallar.
  - Pruebas: `test_presupuesto_procesos.py` cuenta los hooks por evento y falla si alguno pasa de su tope; el CI de Windows corre las pruebas nuevas y las de los mods (obligatorias).
  - Docs: sección «Rendimiento en Windows» en `docs/GUIA-DE-USO.md` y «Hooks y procesos» en `CONTRIBUTING.md`.
- Hooks (`aviso-modelo`, `caveman-activo`, `contexto-sesion`, `hilo`, `memoria-maestra`): imprimen el JSON con escapes ASCII. En Windows la salida estándar usa la página de códigos del sistema (cp1252) y una «ñ» o una tilde suelta dejaba el JSON ilegible; lo encontró el CI de Windows.
- tablero 1.12.0: la cache del prompt sale de `session.measure` y el PR de `gh pr view` cuando falta la línea de estado (primer paso para quitarla). Ver `mods/tablero/CHANGELOG.md`.
- tablero 1.11.2: arregla en las pruebas el separador de rutas de Windows (22 pruebas fallaban solo allí).
- tablero 1.11.1: README y una prueba; sin cambios de comportamiento.
- README: los diagramas y gráficas pasan de Mermaid a imágenes SVG propias en `docs/img/`, generadas por `herramientas/generar_graficas.py` con datos medidos del repo (líneas por carpeta, commits por mes, pruebas por mod). Para actualizarlas: `python3 herramientas/generar_graficas.py`.
- Documentación: el README pasa de 1 269 a unas 260 líneas, con insignias, diagramas y gráficas con datos medidos del repo (líneas por carpeta, commits por mes, pruebas por mod). El detalle sigue completo en `docs/instalacion.md`, `configuracion.md`, `herramientas.md`, `dos-macs.md` y `mantenimiento.md`; `AGENTS.md` apunta a esas guías.
- Pruebas: `test_jq_de_winget_fuera_del_path` ya no falla en macOS con el `jq` del sistema (`/usr/bin/jq` no se puede copiar: marcas de SIP y no corre fuera de su sitio); usa un script que llama al `jq` real.
- `guard-subagentes.py` baja a esfuerzo `medium` los subagentes Sonnet y Haiku que pidan `high` o `xhigh` (regla `subagentes-rapidos.md`). Opus y Fable no se tocan. Se informa en el motivo de la decisión.
- `aviso-modelo.py`: si en los últimos 2 MB del transcript no hay respuestas (salidas de herramientas enormes), la ventana crece ×8 hasta encontrarlas, así el aviso «EXTRA HIGH» no se pierde. La regla `subagentes-rapidos.md` aclara que `modelo.md` manda en tareas de causa raíz, arquitectura o riesgo alto.
- Regla nueva `subagentes-rapidos.md` (todos los proyectos): una sola revisión por lote de tareas, subagentes en Sonnet `medium` por omisión, tareas independientes en paralelo y sin bucles `sleep` esperando. Sale de medir una sesión de informes con 354 subagentes en serie que dejaron la sesión principal más de 2,5 h esperando.
- `aviso-modelo.py` lee solo los últimos 2 MB del transcript: con una sesión de 214 MB pasó de 0,46 s a 0,03 s por mensaje.
- Tope de gasto en la sesión principal (antes solo en los subagentes), con la misma regla de ritmo semanal de Jev:
  - Hook `aviso-modelo.py` en cada mensaje (`UserPromptSubmit`): «🚨 EXTRA HIGH» si la sesión usa esfuerzo `xhigh` o `max`, y aviso si su modelo o esfuerzo pasan del tope. Funciona también en sesiones abiertas antes de instalarlo.
  - `PreModelSwitch`: por encima del ritmo, `/model` no sube por encima del tope. `CLAUDE_SIN_TOPE=1` lo salta.
  - Al arrancar o reanudar (`claude`, `claude -c`, `cl`, herdr): por encima del ritmo, Claude arranca en Sonnet medium o menos, salvo que pases `--model` o `--effort`.
- Statusline: vuelve a escribir `~/.claude/jev/limites.json` si lleva más de 10 minutos sin cambiar, aunque el tablero esté activo. Las sesiones con un tablero anterior a 1.9 no lo escriben y el tope se quedaba con datos viejos.
- tablero 1.11.0: fila roja «🚨 EXTRA HIGH» con esfuerzo `xhigh` o `max`.
- Hook `aviso-modelo.py`: no avisa con un proveedor que no es Anthropic (`ANTHROPIC_BASE_URL` de `cl-ds`, `cl-go` o `cl-or`). Antes decía que `deepseek-flash` «gasta varias veces más que Sonnet».
- tablero 1.10.0 y sound-notify 0.2.0: en cuentas de organización el plugin de seguridad de la organización se salta los hooks `classic.*`, `prompt.compose` y `session.append` de los mods de usuario. Ahora el modo de permisos se lee de `engine/mode` en `prompt.submit` (sin `classic.UserPromptSubmit`) y las reglas de planes del tablero viajan como `context` del prompt cuando `prompt.compose` no corre. Queda sin alternativa la detección del asesor del lado del servidor (`session.append`); está en el README del tablero.
- Alias `cl-ds` (Mac, Linux y Windows): Claude Code contra la API de DeepSeek, pagando por uso, con `DEEPSEEK_API_KEY`. `opus` va a `deepseek-v4-pro` y `sonnet` y `haiku` a `deepseek-flash`. Como `cl-go` y `cl-or`, solo existe si la variable está definida; `claude` sigue usando la suscripción.
- Menos procesos por herramienta y por statusline. En una laptop con dos antivirus cada proceso nuevo cuesta mucho, y la statusline pasó de unos 46 s a unos 16 s y después a entre 6 y 10 s por ejecución. Las piezas:
  - Statusline mínima: un solo `jq` bajo `timeout` y un solo `git`; con el tablero activo no escribe `limites.json` ni llama a git. En Windows usa el `jq` de WinGet si aún no está en el PATH.
  - tablero 1.9.0: escribe `~/.claude/jev/limites.json` con los datos del motor (`$.session.usage()`), que antes escribía la statusline, directo y sin temporal ni rename (`$.fs.rename` no existe en Claude Code 2.1.331). tablero 1.9.1: sondea git cada 30 s.
  - `claude/hooks/guardias.py`: un solo proceso corre `guard-kill.py`, `guard-rm.py` y `guard-fable.py` en cada herramienta. Los tres siguen copiándose porque `guardias.py` los carga.
  - Mod `jev-reintento` 0.1.0: sustituye al hook `jev-reintento.py` de `settings.json`. Usa `tool.call` porque, en cuentas de organización, el plugin de seguridad de la organización se salta los hooks `classic.*` de los mods de usuario. No lanza procesos cuando la herramienta funciona; llama a `jev-reintento.py --consultar` cuando el mismo error se repite dos veces.
  - `memoria-maestra.py`: tope de tiempo en cada `git` (5 s en local, 15 s en red), con la salida en archivos temporales para no esperar a los nietos de git y con `GIT_TERMINAL_PROMPT=0`.
  - Migración automática de `settings.json`: el instalador retira los hooks `guard-kill.py`, `guard-rm.py`, `guard-fable.py` y `jev-reintento.py` (`HOOKS_RETIRADOS` en `herramientas/fusionar_settings.py`) y conserva los hooks ajenos. Como siempre, antes de escribir guarda `settings.json.bak-AAAAMMDD-HHMMSS` (se conservan las 3 más recientes). Corre el instalador una vez en cada máquina.
- tablero 1.8.1: «Por modelo» no carga gasto a «—» antes de saber el modelo de la sesión.
- Modelo por omisión de `settings.base.json`: Sonnet en vez de Opus. Solo cuenta en instalaciones nuevas: la fusión conserva el modelo que ya tenga la persona.
- Hook `aviso-modelo.py` (SessionStart al arrancar y reanudar): avisa a la persona si la sesión usa un modelo mayor que Sonnet o esfuerzo `xhigh`, si el modelo por omisión quedó en uno mayor (lo guarda `/model` en cualquier sesión sin que se note) y si reanudar vuelve a cachear el contexto por $1 o más. Solo avisa.
- tablero 1.8.0: fila «Por modelo» con lo gastado hoy entre todas las sesiones, repartido por modelo y esfuerzo.
- tablero 1.7.0: vista «Pecera» (tecla `p` o `/tablero pecera`), una escena ASCII animada con un pez por la sesión principal y uno por subagente. Cerrada por omisión.
- Hook `guard-fable.py`: también bloquea elegir Fable como asesor o como respaldo desde un archivo de ajustes (`advisorModel`, `fallbackModel`), con `claude config set` o con `/advisor` y `/model` en un comando. Antes solo veía `--advisor`.
- Hook `guard-rm.py`: rechaza un `rm` relativo que acaba en `/*` después de un `cd` y le dice a Claude que use la ruta absoluta. Claude Code pide aprobación para esa forma aunque la sesión tenga bypass, y un subagente estuvo parado 33 minutos esperándola.
- Avisos de herdr: si nadie contesta a un agente bloqueado, insisten cada 10 minutos («Informes: Claude espera tu respuesta hace 20 min»). Se cambia con `HERDR_AVISOS_REAVISO` (segundos; 0 no insiste).
- tablero 1.6.0: sección «Tiempo», que reparte el tiempo de los turnos entre esperar tu respuesta, herramientas, Claude pensando, y hooks y lo demás.
- Hook `jev-sesion.py`: modo sombra de Jev para la sesión principal. En cada mensaje anota qué modelo y esfuerzo elegiría, sin cambiar nada y en segundo plano. Apagado por omisión, porque manda tus mensajes a Jev por OpenRouter; se activa con `"sesion": "sombra"` en `~/.claude/jev/config.json`. Quita el texto pegado y tapa las claves reconocibles.
- tablero 1.5.0: fila «Aviso» en la sección Sesión cuando la sesión principal gasta más de `avisoPorHora` USD por hora de trabajo (20 por omisión), con el modelo y el esfuerzo, para decidir si bajarlo con `/model`. Solo avisa.
- tdd-gate y spec-gate 0.1.1: reconocen las pruebas con nombre en español (`probar_*`, `prueba_*`, `*_prueba.*`, `*.prueba.*` y la carpeta `pruebas/`). Antes preguntaban al editar un probador `probar_*.mjs` como si fuera código de producción, y la sesión se quedaba esperando la respuesta.
- El atajo `cl` (Claude Code sin pedir permisos) ahora lo instala el instalador: en Mac y Linux, `terminal/cl` en `~/.local/bin/cl`; en Windows, una función `cl` en el perfil de PowerShell. Antes solo existía en la Mac donde se creó a mano, y en Windows el comando no existía.
- `--saltar-aviso-permisos` también activa reanudar con bypass: pone `export CLAUDE_RESUME_SALTAR_PERMISOS=1` en el rc, antes de la línea que carga `terminal/terminal.sh`, y `claude --resume <id>` reanuda la sesión con `--dangerously-skip-permissions`. Con `--sin-terminal` avisa de que no se puede. CONTRIBUTING explica el archivo de términos privados que exigen los hooks.
- Los hooks de git exigen la lista de términos privados (`revisar_privacidad.py --exigir-terminos`): sin ella no dejan hacer commit ni push. Antes solo avisaban, y desde una copia sin la lista se publicó un nombre privado en una maqueta; se quitó de todo el historial.
- Avisos de herdr con nombre claro: en Mac, `herdr/avisos.py` (servicio de launchd que instala el instalador) avisa «Colabora: Claude terminó» con «m4 › Personales» debajo, también de las máquinas conectadas. El aviso de herdr se apaga (`delivery = "off"`): decía «claude finished · Personales · 1», sin la máquina, con el número del espacio y sin la pestaña si el espacio tenía una sola. En Windows y Linux sigue avisando herdr.
- Avisos de «terminó» solo cuando es verdad: herdr espera 30 s (`ui.toast.delay_seconds`) antes de avisar y solo lo hace si el agente sigue terminado o bloqueado; la regla `avisos.md` le pide a Claude no cerrar el turno mientras espera algo suyo (instalador, CI, pruebas), sino esperarlo en primer plano.
- «Al día» actualiza también este repo una vez al día: `git pull --ff-only` de `main` y, si hay commits nuevos, el instalador otra vez con las mismas opciones (`instalar.sh` e `instalar.ps1` las guardan en `~/.claude/al-dia/entorno.json`). No toca una copia con cambios sin commit o fuera de `main`. `tablero` 1.4.5 enseña su estado. Las máquinas ya instaladas necesitan correr el instalador una vez para guardar sus opciones.
- `tablero` 1.3.0: todo el estado de la sesión en el tablero, sin duplicados. Absorbe `barra-plan`, `aduana-panel` y `caveman-badge`, que salen del repo (el instalador los desinstala). **La herramienta de planes cambia de nombre** a `mcp__tablero__plan_progress`. La statusline calla con el tablero activo y le pasa la cache, el nombre de la sesión, thinking y el PR por `~/.claude/tablero/linea/`. Suma cache con cuenta atrás, $/h, presupuesto diario, Git y CI, estado del servicio de Claude, Config, Gasto y Sesiones. Detalle en `mods/tablero/CHANGELOG.md`.
- `tablero` 1.2.0: la vista por defecto es una lista de secciones con título, sin cajas ni conectores; la sección Sesión pone modelo, contexto, costo y cupos en filas con barras alineadas y ritmo `⇡/⇣`, y la cabecera es una línea sin emoji. El mapa de cajas queda como `layout: mapa`. Corrige lo que decía la entrada 1.1.0 sobre las cajas.
- `tablero` 1.1.0: segunda pasada del rediseño. El panel quita los marcos de sus secciones (quedan los títulos en `weight` y color `subtle`); la línea de ritmo del mapa usa `⇡/⇣` como el panel (`rojo ⇡61%`). Lo que falta (mapa en cuadrícula, barras de cupo, `$.state`, `Raster`) está en `mods/tablero/CHANGELOG.md`.
- Mod `barra-plan` 0.1.0 sustituye a `plan-progress`, que sale del repo. Una línea por plan abierto sobre el prompt, con su avance, paso activo y tiempo; sin sonidos, sin red y sin leer archivos. **El nombre de la herramienta cambia**: ahora es `mcp__barra-plan__plan_progress` (antes `mcp__plan-progress__plan_progress`), porque el nombre sale del `name` del plugin. Las instrucciones globales que nombran la herramienta vieja deben cambiarse a la nueva. El código viejo queda en el historial de git.
- `tablero` 1.0.0: rediseño visual. Paleta por defecto `theme`; estados con símbolos (`✓ ○ ✗` y un giro) en lugar de emoji; cupos con aviso desde 65 % y alerta desde 85 %, y su ritmo `⇡/⇣`; las tarjetas de subagentes sin marco. Lo pendiente está en `mods/tablero/CHANGELOG.md`.
- `cl-go` y `cl-or` en Windows: `opencode/opencode.ps1` los define en PowerShell y `instalar.ps1` lo carga desde el perfil de PowerShell 7 y 5.1 (antes el paso de OpenCode solo corría en Mac y Linux, así que en Windows los comandos no existían). Opción `-SinOpencode` para omitirlo.
- `tablero` 0.13.0: en reposo el panel se redibuja por minuto en vez de por segundo (en una sesión quieta, de ~1,1 s a ~0,38 s de CPU por minuto; con el panel cerrado son 0,30 s); con trabajo o con un permiso pendiente sigue igual.
- `tablero` 0.12.0: el mapa respeta `panels` (`jev`, `agents` y `gate` además de `architect` y `aldia`) y los manejadores que el kit no puede disparar tienen pruebas sobre funciones puras.
- `tablero` 0.11.0: revisión de seguridad, correctitud y rendimiento. El texto externo pierde los caracteres de control (un ESC tumbaba el panel), la redacción de secretos cubre más casos, las lecturas de disco tienen tope, una consulta al asesor interrumpida ya no queda abierta, el tope de tarjetas no quita agentes en curso y `decisiones.jsonl` no se reparsea sin cambios. Detalle en `mods/tablero/CHANGELOG.md`.
- Regla `codigo-minimo.md`: una línea que pide escribir lo mínimo que resuelva la tarea completa, reutilizando lo que ya existe y sin quitar validaciones ni pruebas. Sale de las pruebas de Aduana: con la regla, las mismas tareas pasaron las pruebas ocultas igual que sin ella (21 de 21 y 15 de 15 por modelo), con 28 a 44 % menos líneas y un costo de 0.81 a 0.98 veces el de antes. Se probó como texto añadido al sistema, no como archivo de regla, y con tareas acotadas.
- Mod `aduana-panel` 0.1.0: franja sobre el prompt con el avance de las pruebas largas de Aduana (corridas hechas del total, en curso, costo, toast al terminar). Lee `~/.cache/detector-humo/en-curso.json`; no escribe ni usa la red.
- `terminal/terminal.sh`: con `CLAUDE_RESUME_SALTAR_PERMISOS=1`, una función `claude` añade `--dangerously-skip-permissions` a `--resume`, `-r`, `--continue` y `-c`. herdr reanuda las sesiones al reiniciar con `claude --resume <id>`, sin esa bandera. Apagada por omisión, y no toca sesiones nuevas, `-p` ni `--permission-mode`.
- `/evaluar` hace evaluaciones completas cuando hay banco de pruebas para la categoría (hoy: grafo de código, continuidad, vara, salida de comandos y código mínimo): revisa y encierra al candidato en un contenedor sin red, corre un piloto para estimar el costo, respeta un tope de gasto y deja que el veredicto salga de las corridas. Avisa que se mide sobre un perfil controlado, no sobre el entorno completo. Sin banco, la evaluación sigue siendo rápida y sale «sin probar».
- Comando `/evaluar`: revisa si una herramienta o técnica de IA sirve o es humo y la compara contra este entorno. Acepta repositorios, videos, páginas, documentos o un nombre; sin argumentos lista lo ya evaluado. El registro y los programas de apoyo viven en un repo privado aparte, que el comando encuentra por `~/.config/detector-humo/ruta` o `DETECTOR_HUMO_RUTA`. Lo que escribe el usuario no entra a la línea de shell que el comando ejecuta al cargarse, sin pruebas propias el veredicto es «sin probar», no se ejecuta nada de un repositorio clonado y solo el usuario puede lanzarlo.
- Falso «te espera» en modo automático. Con el modo automático puesto, un permiso que decide el clasificador dejaba el tablero en `TE ESPERA · 1 permiso pendiente` y hacía sonar «Claude espera un permiso», sin ningún diálogo que responder. `tablero` 0.10.1 ya no lo cuenta como pendiente y retira los permisos de un subagente cuando ese subagente termina; `sound-notify` 0.1.1 solo avisa cuando la persona tiene algo que contestar (fuera del modo automático, o cuando el permiso lo pide el hook de un plugin).
- Hook `hilo.py` (SessionStart): el hilo literal de la conversación. Un 18 % de las sesiones se compactaba y seguía con un resumen escrito por el modelo; ahora, tras compactar o reanudar, el hook mete en el contexto los mensajes del usuario tal como los escribió (el primero y los últimos que quepan en 9.000 caracteres) y los archivos editados, sacados de la transcripción. Al abrir una sesión apunta a la anterior del proyecto con su último mensaje literal. Como comando, `hilo.py buscar "<término>"` cita lo dicho en sesiones pasadas con fecha y sesión (`--todos` para todos los proyectos) y `hilo.py ver <id>` muestra una sesión entera. No guarda nada nuevo. La regla `memoria.md` pide usarlo en vez de reconstruir de memoria, y decir que no se encontró si no aparece.
- `ctx-budget` 0.2.0: al cruzar el 70 % o el 85 % de contexto, el siguiente mensaje del usuario lleva una nota para Claude que le pide actualizar `handoff.md` antes de seguir, con la conversación entera todavía delante. Antes dependía de que Claude se acordara al cerrar y casi nunca se escribía (4 `handoff.md` contra 63 `handoff-auto.md`). El usuario no ve la nota y su texto no cambia.
- La sesión principal ya no arranca con Haiku. La regla `modelo.md` pide usar el modelo que el usuario tiene elegido y no cambiarlo por cuenta propia; `settings.base.json` propone `opus` para una máquina nueva (el instalador conserva el modelo que ya tengas).
- Hook `caveman-activo.py` (SessionStart y UserPromptSubmit): el modo caveman se activa solo en cada sesión. Antes dependía solo de la regla `caveman.md`, que es texto, y había sesiones que no cargaban la skill. Al abrir, reanudar, limpiar o compactar mete en el contexto las reglas del modo en corto (unos 1.100 caracteres; no copia la skill entera, que eran 5.300 en cada sesión y en cada subagente); en cada mensaje recuerda el modo en una línea. Sigue `/caveman lite|full|ultra`, «stop caveman» y «modo normal», y guarda el modo de cada sesión en `~/.claude/caveman/` (se borra a los 30 días sin uso). Una sesión nueva siempre empieza en `full`.
- Ghostty abre herdr con `herdr/esperar-discos.sh`: si la sesión guardada usa carpetas de un disco externo que aún no está montado (pasa al iniciar sesión), espera hasta 120 s (`HERDR_ESPERA_DISCOS`; Ctrl+C para no esperar) antes de abrir herdr. Sin eso herdr restauraba las pestañas sin carpeta, con «Saved directory is unavailable», y no lo reintentaba. No espera si el servidor de herdr ya está abierto.
- `guard-subagentes.py` vuelve a ser ejecutable en el repo: `settings.base.json` lo lanza por su ruta y sin el permiso fallaba con «Permission denied» en cada Agent o Task, sin bloquear, así que la guarda no revisaba nada. Prueba nueva (`pruebas/test_hooks_ejecutables.py`) que falla si un hook lanzado por su ruta no es ejecutable. `instalar_comun.py` recupera el permiso de ejecución aunque el contenido del archivo ya esté al día.
- Revisión de higiene (rama `fix/revision-higiene`):
  - `secret-guard` 0.2.0 detecta URL con credenciales, variables `*_PASSWORD`/`*_SECRET`/`*_TOKEN`, claves de OpenAI, Stripe, Google, JWT, tokens de Telegram, clave secreta de AWS y tokens de npm, y pregunta antes de que `cat`, `less`, `more`, `head`, `tail` o `bat` lean un archivo sensible (ahora también `.envrc`, `id_ecdsa`, `.npmrc`, `.netrc` y `*.key`).
  - `caveman-badge` 0.1.1: «stop caveman.» con puntuación final apaga el badge.
  - Poda de respaldos `.bak-*`: tras crear uno se conservan los 3 más recientes de ese archivo (`instalar_comun.py` y `fusionar_settings.py`).
  - Prueba nueva que falla si el clon no tiene `core.hooksPath=.githooks`; el comando está en `CONTRIBUTING.md` y en el arranque del README.
  - La regla `git.md` pide la línea `Co-Authored-By` con el modelo que realmente escribió el cambio, no uno fijo. La regla `mods-version.md` entra al repo y se exporta.
  - El CI corre `claude plugin test` en cada carpeta de `mods/`.
  - README: título `claude-code-entorno`, arranque rápido y la fila de reglas separada; AGENTS.md describe los mods, Jev, el tope de uso, «Al día» y la memoria maestra.
- Fable en subagentes, con tope de uso (decisión del usuario, 2026-11-10). `guard-subagentes.py` acepta `fable` en Agent y Task, y Jev lo tiene entre sus opciones de modelo. El tope (`jev_limites.py`) solo lo deja pasar con mucho margen: la semana 20 puntos o más por debajo del ritmo (o después del corte, bajo 97 %) y la ventana de 5 horas bajo 40 %. Con menos margen baja a opus, sonnet o haiku, y queda la línea `tope: fable → opus` en `decisiones.jsonl`. Sin dato de uso, o si el cálculo falla, baja a opus. `guard-fable.py` deja pasar Fable en Agent y Task solo si `guard-subagentes.py` está a su lado; en workflows, comandos y archivos sigue bloqueado. Las reglas `modelo.md` y `nunca-fable.md` piden elegir el modelo por el tamaño de la tarea y dejan el crédito al tope. Tablero 0.9.0 muestra `fable xhigh · sin recorte` y `· fable ok`.
- Topes por uso de la cuenta (`claude/hooks/jev_limites.py`, aplicados por `guard-subagentes.py`): antes de cada Agent o Task, el tope baja el modelo y el esfuerzo según el uso de la cuenta. El ritmo semanal pide llegar al jueves a las 23:00 con el 90 % usado; por encima de ese ritmo se bajan escalones. La ventana de 5 horas tiene sus propios escalones (60, 75 y 85 %). Después del corte del jueves no hay freno hasta el 97 % de uso semanal. El tope nunca bloquea: solo baja con `updatedInput`. Sin dato, o con un dato de más de 6 horas, no hay tope.
- `xhigh` con margen: es la cuarta opción de esfuerzo de Jev y de los subagentes. Solo pasa cuando la semana va bien por debajo del ritmo y la ventana de 5 horas está bajo el 60 %. Si no hay dato de uso, el esfuerzo máximo es `high`. Si el cálculo del tope falla, `xhigh` también baja a `high`. `max` sigue bloqueado siempre, y en un Workflow `xhigh` también se bloquea, porque no se puede bajar.
- La statusline guarda `~/.claude/jev/limites.json` en cada redibujo, con el uso de la ventana de 5 horas y de la semana y su reinicio. Escribe de forma atómica y solo cuando llegan los datos de suscripción; con clave de API no escribe nada. Como varias sesiones escriben el mismo archivo, mezcla con lo que ya hay: con el mismo reinicio (±60 s) conserva el uso mayor, un reinicio posterior gana y uno anterior no pisa la ventana actual.
- El tope se recalcula en cada subagente con el uso de toda la cuenta, aunque haya varios proyectos abiertos a la vez. El archivo es uno solo para la cuenta, así que cada decisión ve el dato más reciente de cualquier sesión.
- Tablero 0.3.1: fila de ritmo semanal en la caja JEV, y los topes en el log (`tope → sonnet · semana +12 pts`), sin contar en el total de decisiones de Jev.
- Memoria maestra privada: hook `memoria-maestra.py` (SessionStart y Stop) que pregunta si crear el repo privado, lo clona, enlaza la memoria y la sincroniza.
- Regla `git.md` (commit y push siempre), regla y hook `nunca-fable` al repo maestro.
- Agentes y subagentes: Haiku, Sonnet u Opus, con esfuerzo low, medium, high o xhigh (`xhigh` con margen, ver abajo); `max` sigue bloqueado y Fable sigue prohibido, salvo en subagentes de Agent y Task y con el tope de uso (ver la primera entrada). Hook `guard-subagentes.py` en Agent, Task y Workflow; esfuerzo de Opus `xhigh` retirado de la configuración base.
- Jev elige el modelo y el esfuerzo de los subagentes que lanza Claude (`guard-subagentes.py`). Solo cambia lo elegido con confianza suficiente; en los demás casos decide Claude y la decisión queda registrada.
- Jev sugiere qué hacer cuando la misma herramienta falla dos veces seguidas con el mismo error: reintentar, cambiar de enfoque o parar y preguntar (hook `jev-reintento.py`). La sugerencia llega a Claude como nota; el error va a Jev normalizado y recortado.
- Tablero 0.3.0 con vista en diagrama (`layout: diagrama`), y las decisiones de Jev en el log, la barra y las tarjetas.
- CI en GitHub Actions: pruebas, privacidad y gitleaks en Linux; PSScriptAnalyzer y
  pruebas en Windows.
- Hooks de git en `.githooks/` (`pre-commit` y `pre-push`).
- Pruebas de configuración: `settings.base.json` válido, hooks que existen, y
  `claude plugin validate` sobre el marketplace y cada mod.
- `exportar.sh` ahora muestra diferencias sin escribir; `--aplicar` escribe.
- La revisión de identidades acepta el correo acordado aunque el nombre de usuario
  de git sea otro.
- Documentación: `SECURITY.md`, `CONTRIBUTING.md`, guía de uso en `docs/`.

## 2026-10-31

- Los 8 mods de `claude-mods` se unen en `mods/`. Instalan por defecto.
- Modelo por defecto Haiku, con regla `claude/rules/modelo.md`.
- Regla de memoria persistente `claude/rules/memoria.md`.
- Se quitó la entrada duplicada de `guard-kill.py` en la config local.

## 2026-10-29

- OpenCode como respaldo, config de OpenCode, panel de servicios locales y
  Neovim con LazyVim.
- Universal Control: revisión y aviso entre dos Mac.
