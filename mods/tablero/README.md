# Tablero

Mod de Claude Code que dibuja un panel en español junto al chat con todo el estado de la sesión, en un solo sitio y sin datos repetidos. Desde 1.3.0 absorbe los antiguos mods `barra-plan`, `aduana-panel` y `caveman-badge`.

La vista por defecto es una lista de secciones con título, sin cajas:

- **Cabecera:** estado (`⠹ Trabajando` / `○ En espera`), modo caveman, servicio de Claude, versión y tiempo. La rama y la hora solo salen fuera de herdr.
- **Sesión:** Modelo, Contexto, Cache, Costo, Aviso, Hoy, Por modelo, Cupo 5 h, Cupo 7 d, Proyecto, Git y Config. «Aviso» sale en ámbar cuando la sesión gasta más de `avisoPorHora` USD por hora de trabajo (20 por omisión; 0 lo apaga) y dice el modelo y el esfuerzo, para que decidas si bajarlo con `/model`. Solo avisa: no cambia el modelo. Con esfuerzo `xhigh` o `max`, una fila roja «🚨 EXTRA HIGH» encabeza la sección para que lo bajes con `/effort`. «Por modelo» reparte lo gastado hoy entre todas las sesiones por modelo y esfuerzo, para ver cuál se lleva el dinero.
- **Planes:** los de la herramienta `mcp__tablero__plan_progress`.
- **Agentes:** tarjetas animadas.
- **Jev.**
- **Aduana:** solo mientras corren las pruebas largas.
- **Tiempo:** en qué se va el tiempo de los turnos (esperando tu respuesta, herramientas, Claude pensando, hooks y lo demás). Plegada, se abre con `t`.
- **Gasto:** plegada, se abre con `g`.
- **Sesiones:** plegada, se abre con `v`.
- **Conversaciones:** quién le habla a quién entre sesiones (`SendMessage` y `herdr agent prompt|send-keys|wait`, `herdr pane run`) y quién espera respuesta. Plegada, se abre con `c`; solo sale con mensajes de la última media hora o una espera abierta. Si el destino es una sesión sin este mod, no avisa cuando termina: su espera dura hasta 30 min. De `send-keys` no guarda lo tecleado.
- **Permisos.**
- **Pecera:** con `p` (o `/tablero pecera`) ocupa el panel entero con un pez por la sesión principal y uno por subagente en curso, hasta ocho. El color es el modelo; nada si trabaja, se queda quieto con `!` si te espera y se va al terminar. Solo en la terminal y desde 40×13. En reposo está quieta.

Con el panel sin colocar, un resumen de hasta 8 filas va sobre el prompt. El mapa de cajas de versiones anteriores sigue en `/tablero layout mapa`.

Qué lee, qué lanza y qué escribe. Cada fuente se apaga con la opción `extras`, y un fallo oculta su fila, nunca el panel:

- **Lee:**
  - `~/.claude/jev/decisiones.jsonl` y `~/.claude/jev/limites.json` (Jev);
  - `~/.claude/al-dia/resultado.json`;
  - `.git/HEAD`;
  - `~/.claude/tablero/linea/<sesión>.json`: lo que deja la statusline (cache, nombre de la sesión, thinking, PR);
  - `~/.claude/tablero/sesiones/*.json`: las demás sesiones;
  - `~/.claude/tablero/conversaciones/*.json`: lo que se mandan las sesiones;
  - `~/.cache/detector-humo/en-curso.json` (Aduana);
  - los mensajes de la propia sesión, para Gasto.

  Cada lectura de archivo tiene un tope de 2 000 000 de caracteres.
- **Lanza:** `git diff --shortstat` y `git rev-list` cada 30 s, `gh pr checks` cada minuto si hay PR, y `herdr agent get <destino>` cuando la sesión envía algo por herdr (tope de 2 s). Cada uno con tope de tiempo.
- **Red:** `https://status.claude.com/api/v2/status.json` cada 5 min.
- **Escribe:** `~/.claude/jev/limites.json` (el uso de la cuenta, como mucho una vez por minuto o cuando cambia un cupo), su propio `~/.claude/tablero/sesiones/<sesión>.json`, con su estado y el fin de su último turno, para las demás sesiones y el presupuesto, y `~/.claude/tablero/conversaciones/<sesión>.json` con sus últimos 20 envíos a otras sesiones.

## Instalar

En Claude Code 2.1.275 o posterior:

```
/plugin install tablero --marketplace jpcruz88/claude-code-entorno
```

O desde la terminal:

```
claude plugin marketplace add jpcruz88/claude-code-entorno
claude plugin install tablero@claude-code-entorno --scope user
```

Reinicia Claude. El panel sale junto al chat y su cabecera dice `v<versión>`. Para verlo en marcha, pide a Claude que lance dos o tres subagentes: la cabecera pasa a `● trabajando` y cada agente sale en la sección de agentes. La caja JEV solo se llena si usas los hooks de Jev de este repo (ver «Jev»), y la caja AL DÍA solo si usas el hook `al-dia.py`.

## Atribución

Derivado de [Flightdeck](https://github.com/scasella/claude-flightdeck), de Stephen Casella (scasella), con licencia MIT. Hasta la 0.5.3 incluyó una adaptación de [savvy-progress](https://github.com/JohnnyVizz/claude-kit/tree/main/plugins/savvy-progress), de johnnyvizz, también MIT; desde la 0.6.0 esa parte la da el propio plugin savvy-progress. Los avisos de copyright originales se conservan en `LICENSE`.

## Jev

Jev es un modelo de decisiones de TypeSafe que se consulta por la Decisions API de OpenRouter (modelo `typesafe/jev-1.14`). Responde preguntas cerradas: elige una opción de una lista y dice con qué confianza lo hace.

Jev responde tres preguntas, desde dos hooks de Python del repo:

- **Modelo y esfuerzo de un subagente** (`guard-subagentes.py`): cuando Claude lanza un subagente con `Agent` o `Task`, Jev propone el modelo (`haiku`, `sonnet` u `opus`) y el esfuerzo (`low`, `medium` o `high`). Solo si su confianza es de al menos 0,80 (umbral configurable) su elección reemplaza la de Claude. Si no, la decisión se registra y no cambia nada.
- **Reintento** (`jev-reintento.py`): si la misma herramienta falla dos veces seguidas con el mismo error, Jev sugiere reintentar, cambiar de enfoque o parar y preguntar. Su sugerencia llega a Claude como nota.

Las decisiones las toman esos hooks, no el mod. Cada decisión queda en `~/.claude/jev/decisiones.jsonl`, sin el encargo, y el archivo se recorta a sus últimas 2000 líneas.

**Para Jev, el mod solo lee ese archivo.** Tablero no llama a Jev ni a ninguna otra red: solo muestra lo que los hooks ya registraron. Lo que ves en la caja JEV, en la barra (`jev [N decisiones]`) y en las tarjetas (`jev ↑ sonnet`) sale de ese archivo. La fila de ritmo semanal de la caja sale de otro archivo, `~/.claude/jev/limites.json` (ver «Tope por uso de la cuenta»).

### Dónde poner la clave

Jev necesita una clave de OpenRouter. Nunca la pegues en el chat de Claude Code: quedaría en la transcripción. Hay dos sitios, en este orden:

1. **La variable `OPENROUTER_API_KEY`**, en tu perfil de shell (por ejemplo `~/.zshrc`), con una línea `export` que asigne tu clave a la variable `OPENROUTER_API_KEY`. La clave va escrita allí, no en el chat.
2. **El archivo `~/.claude/jev/clave`**, solo si la variable no está. El archivo se acepta únicamente con permisos `600` (solo tu usuario puede leerlo); con otros permisos se ignora sin avisar.

Para crear el archivo sin que la clave aparezca en pantalla ni en el historial, corre estos dos comandos en tu terminal:

```sh
mkdir -p -m 700 ~/.claude/jev
read -rs clave && printf '%s\n' "$clave" > ~/.claude/jev/clave && chmod 600 ~/.claude/jev/clave && unset clave
```

El primero crea la carpeta de Jev con permisos privados. El segundo pide la clave sin mostrarla mientras la escribes; pégala y pulsa Enter. Después revisa que el archivo quedó con permisos `600` con `ls -l ~/.claude/jev/clave`.

### Costo

La consulta cuesta 0,042 USD por millón de tokens de entrada. Con el encargo completo, eso son unos 8 centavos por cada mil decisiones, si cada encargo ronda los 2000 tokens. Un encargo largo (hasta 32 000 caracteres) cuesta hasta unas cuatro veces más. Cada subagente hace dos consultas, una de modelo y otra de esfuerzo.

### Sin clave, todo sigue igual

Si no hay clave, Jev no se consulta y la decisión queda como «sin respuesta». Pasa lo que eligió Claude. Lo mismo ocurre si Jev no responde, responde algo que no entiende, o si OpenRouter devuelve error por falta de saldo (402) o por límite de peticiones (429). Ningún fallo de Jev frena un subagente ni una herramienta.

### Tiempo

Cada subagente puede tardar hasta unos 2 segundos más, porque el guardián espera la respuesta de Jev antes de lanzarlo. El tiempo máximo por consulta es de 2 segundos y es configurable en `~/.claude/jev/config.json`.

### Tope por uso de la cuenta

Antes de lanzar un subagente, el guardián calcula un **tope** de modelo y de esfuerzo con el uso actual de tu cuenta, y lo aplica a la elección final, sea de Jev o de Claude. El tope solo baja el modelo o el esfuerzo; nunca bloquea un subagente.

El uso es **de la cuenta**, no de la sesión. Si tienes varios proyectos abiertos, todos usan el mismo dato, y el tope se recalcula en cada subagente.

**El archivo `~/.claude/jev/limites.json`.** Con el tablero activo lo escribe el tablero (como mucho una vez por minuto, o cuando cambia un cupo); sin él, la statusline. Guarda el uso y la hora de reinicio de la ventana de 5 horas y de la semana. Se escribe directo, sin temporal (pesa unos 120 bytes), y quien lo lee tolera un JSON a medio escribir. Su forma es:

```text
{"actualizado": <epoch s>, "five_hour": {"usado": n, "reinicio": <epoch s>}, "seven_day": {"usado": n, "reinicio": <epoch s>}}
```

Sin el archivo, con JSON roto (por ejemplo, a medio escribir), o con un dato de más de 6 horas, no hay tope. Tampoco lo hay si Claude Code no entrega datos de suscripción, como con clave de API (con el tablero activo, el que escribe `limites.json` es el tablero). El tope nunca inventa un dato.

**Ritmo semanal.** Con la ventana de la semana:

- El ritmo ideal sube en línea recta desde 0 % al inicio de la semana hasta 90 % en el corte, que es el jueves a las 23:00 (hora local). Un reinicio que cae justo en ese momento hace coincidir el corte con él.
- El exceso es el uso de la semana menos el ritmo ideal, en puntos. Negativo significa que vas por debajo.

Antes del corte, el exceso marca el escalón:

| Exceso | Modelo máximo | Esfuerzo máximo |
|---|---|---|
| ≤ −20 | fable | xhigh |
| ≤ −10 | opus | xhigh |
| ≤ 5 | opus | high |
| ≤ 10 | opus | medium |
| ≤ 15 | sonnet | high |
| ≤ 25 | sonnet | medium |
| > 25, o uso ≥ 90 % | haiku | medium |

Después del corte, la semana no baja nada hasta llegar a 97 % de uso: queda fable con xhigh y decide la ventana de 5 horas. Desde 97 %, haiku con esfuerzo medium.

**Ventana de 5 horas.** El uso de la ventana marca el escalón:

| Uso | Modelo máximo | Esfuerzo máximo |
|---|---|---|
| < 40 % | fable | xhigh |
| 40 % a 60 % | opus | xhigh |
| 60 % a 75 % | opus | medium |
| 75 % a 85 % | sonnet | medium |
| ≥ 85 % | haiku | medium |

Si la ventana se reinicia en menos de 15 minutos, no pone ningún tope. Si su reinicio ya pasó, cuenta como sin dato.

**Combinación.** Se toma el menor modelo y el menor esfuerzo de las dos ventanas. El motivo que se anota es el de la ventana que baja el modelo, por ejemplo `tope semana +12 pts → sonnet` o `tope 5h 78% → sonnet`.

**`xhigh` con margen.** `xhigh` solo pasa si se cumplen todas estas condiciones:

- Hay datos de las dos ventanas (5 horas y semana) y la de 5 horas sigue vigente (su reinicio es futuro).
- La ventana de 5 horas va por debajo de 60 %, o está en gracia (se reinicia en menos de 15 minutos).
- Antes del corte, la semana va al menos 10 puntos por debajo del ritmo (exceso ≤ −10). Después del corte, la semana está por debajo de 97 %.

En cualquier otro caso, `xhigh` baja a `high` o a lo que marque su escalón. Si falta una de las dos ventanas, `xhigh` baja a `high`, porque `xhigh` exige conocer las dos. Sin ningún dato, el esfuerzo máximo es `high`. `max` sigue bloqueado siempre. Un Workflow con `xhigh` se bloquea, porque un Workflow no se puede bajar; el tope no lo toca.

**Fable con mucho margen.** Un subagente de Agent o Task puede pedir `fable` para una tarea muy pesada. Solo pasa si se cumplen todas estas condiciones: hay dato de la semana y, si la cuenta trae ventana de 5 horas, también de esa; la ventana de 5 horas va por debajo de 40 % o está en gracia; y, antes del corte, la semana va al menos 20 puntos por debajo del ritmo, o, después del corte, está bajo 97 %. En otro caso baja a `opus` o a lo que marque su escalón, y la línea `tope` lo anota (`tope: fable → opus`). Sin ningún dato de uso baja a `opus`. En un Workflow, `fable` se bloquea, porque un Workflow no se puede bajar. Fuera de los subagentes sigue prohibido (regla `nunca-fable.md`).

**Qué queda registrado.** Cada recorte añade una línea `tope` a `~/.claude/jev/decisiones.jsonl`, con lo que quedó y lo que había. Los topes no cuentan en el total de decisiones de Jev.

**Vista en la caja JEV.** Con dato, la caja muestra la fila `semana 52% · ritmo 40% · +12`: uso de la semana, ritmo ideal y diferencia. El color es el del tope que rige: verde hasta +5 (el tope deja pasar opus con high o xhigh), ámbar de +5 a +25 (el tope recorta) y rojo por encima de +25 (baja a haiku). La ventana de 5 horas también puede poner el color. Añade `· fable ok` cuando el tope dejaría pasar Fable, y `· xhigh ok` solo cuando el tope de Python devolvería `xhigh`, con la regla exacta de «`xhigh` con margen» (las dos ventanas con dato, la de 5 horas vigente y bajo 60 % o en gracia, y la semana a −10 o menos antes del corte, o bajo 97 % después). Sin dato de la semana, la fila no aparece; sin la ventana de 5 horas, aparece sin `xhigh ok`.

**La fila usa los valores por defecto.** El mod no lee `~/.claude/jev/config.json`: calcula la fila con los valores de `DEFAULTS_LIMITES`. Si cambias `limites`, el tope real del guardián puede no coincidir con lo que muestra la fila (el ritmo, el corte y `xhigh ok`).

**Quién escribe el dato.** `limites.json`: con el tablero activo lo escribe el tablero (como mucho una vez por minuto, o cuando cambia un cupo); sin él, la statusline de este repo (`claude/statusline.sh`). Sin tablero y con otra línea de estado, no hay topes ni fila de ritmo.

**Configuración.** La clave `limites` de `~/.claude/jev/config.json` cambia los valores. Es opcional: sin ella, se usan los de `DEFAULTS_LIMITES` en `claude/hooks/jev_limites.py`. Si cambias una lista, reemplaza la lista entera. Ejemplo:

```json
{
  "limites": {
    "meta_corte": 90,
    "final": 97
  }
}
```

| Clave | Por defecto | Qué hace |
|---|---|---|
| `meta_corte` | `90` | Uso semanal que el ritmo pide tener al corte. |
| `final` | `97` | Uso semanal desde el que, después del corte, baja a haiku. |
| `semana_escalones` | `[[-20,"fable","xhigh"],[-10,"opus","xhigh"],[5,"opus","high"],[10,"opus","medium"],[15,"sonnet","high"],[25,"sonnet","medium"]]` | Escalones de la semana: umbral de exceso, modelo y esfuerzo. Por encima del último, haiku con medium. |
| `h5_escalones` | `[[40,"fable","xhigh"],[60,"opus","xhigh"],[75,"opus","medium"],[85,"sonnet","medium"]]` | Escalones de la ventana de 5 horas: umbral de uso, modelo y esfuerzo. Desde el último, haiku con medium. |
| `h5_gracia_min` | `15` | Minutos antes del reinicio de 5 horas en que esa ventana ya no pone tope. |
| `corte_dia` | `3` | Día del corte, con lunes = 0 (3 es jueves). |
| `corte_hora` | `23` | Hora local del corte. |
| `max_antiguedad_h` | `6` | Horas máximas de antigüedad de `limites.json`. Con más, no hay tope. |

## La barra de vida

En la tarjeta principal, una barra muestra la vida que te queda de contexto (`vida 50% ████████░░░░`).

- **Vida** = el contexto que te queda. La barra se vacía al usar contexto.
- **Color**: verde con vida alta (60 % o más), ámbar a media (de 30 a 59 %) y rojo cuando queda poca (menos de 30 %). En la terminal son tres tonos; en la app de escritorio la barra es un SVG con degradado continuo de rojo a verde.
- Sin lectura de contexto, la barra no se dibuja.

## Subagentes

Cada subagente se ve en la caja AGENTES del panel con su nombre, modelo, estado (en curso, listo, 🛑 detenido, ❌ falló) y los pasos que lleva. La barra de avance y la cuenta `n/n` salen solo si alguien reporta un plan de pasos; si no, se muestran los pasos dados. Para el progreso de `savvy-flow`, usa el plugin savvy-progress.

## El asesor

La caja ASESOR aparece solo cuando Claude consulta a un asesor: un subagente cuyo tipo coincide con `architectPattern` (por omisión `advisor|architect`) o la herramienta de servidor `advisor`. Sin consultas no ocupa sitio.

### Cuentas de organización

En una cuenta de organización, el plugin de seguridad de la organización se salta los hooks `session.append` de los mods de usuario. Sin ellos el tablero no ve las filas del asistente y no detecta las consultas a un asesor de servidor (`server_tool_use`): la caja ASESOR no aparece con esa herramienta. No hay otro evento que vea esas filas.
