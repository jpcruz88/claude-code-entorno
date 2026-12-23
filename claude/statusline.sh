#!/usr/bin/env bash
# Línea de estado de Claude Code. Claude Code le manda por stdin un JSON con los
# datos de la sesión y muestra lo que este script imprima.
#
# Muestra: modelo · nombre de la sesión · carpeta · rama git · worktree · agente ·
#   esfuerzo · thinking · contexto % · caché · costo · líneas +/− · duración ·
#   límite de 5 h y semanal (con cuenta regresiva) · perfil de AWS · hora
#
# Funciona igual en macOS, Linux y Git Bash de Windows. Solo necesita jq (y git
# para la rama). Todos los números y fechas los calcula jq, así que no depende de
# `bc`, de `date -r` (que solo existe en macOS) ni del idioma del sistema: los días
# salen en español aunque no exista el locale es_MX.
#
# Rendimiento (Windows): cada programa que se lanza cuesta caro, y más con antivirus
# que revisan cada proceso. Por eso:
#   - Un solo jq calcula todo (pantalla, limites.json, archivo del tablero y si el
#     tablero está activo). Antes eran cinco jq, cada uno con su `tr`.
#   - stdin se lee con `read` (builtin), sin `cat`; los \r se quitan con expansión de
#     bash, sin `tr`; los temporales se crean sin `mktemp`; mkdir/chmod solo si falta
#     la carpeta; una sola llamada a git; los colores sin subshells.
#   - jq corre bajo `timeout`: si Claude Code cancela este bash a medio camino, el
#     timeout sigue vivo y cierra a jq, así no se acumulan jq huérfanos.
#   - Se borran los temporales que dejaron ejecuciones canceladas.

IFS= read -r -d '' entrada || true

# Windows: winget agrega jq al PATH del usuario, pero lo que ya estaba abierto al
# instalarlo (una terminal, herdr…) sigue con el PATH viejo hasta reiniciarse.
# Mientras tanto, se usa el jq de la carpeta donde lo deja winget.
JQ=jq
if ! command -v jq >/dev/null 2>&1 && [ -n "${LOCALAPPDATA:-}" ]; then
  for f in "${LOCALAPPDATA//\\//}"/Microsoft/WinGet/{Links,Packages/jqlang.jq_*}/jq.exe; do
    if [ -x "$f" ]; then
      JQ=$f
      break
    fi
  done
fi

if ! command -v "$JQ" >/dev/null 2>&1; then
  printf '%s\n' "statusline: falta jq (macOS: brew install jq · Windows: winget install jqlang.jq)"
  exit 0
fi

# Vigilante: ruta fija para no tomar por error el timeout.exe de Windows (que es
# otra cosa). En macOS normalmente no existe y jq corre sin él.
vigilante=()
[ -x /usr/bin/timeout ] && vigilante=(/usr/bin/timeout -k 1 5)

# Fecha de reinicio a epoch en segundos: acepta número, o texto ISO 8601 con Z o con
# offset (+01:00, -0600).
JQ_EP='
  def ep: if type == "number" then floor
          elif type == "string" then
            (try (capture("^(?<f>[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\\.[0-9]+)?(?<z>Z|[+-][0-9]{2}:?[0-9]{2})?$")
                  | (.f + "Z" | fromdateiso8601)
                    - (if (.z // "Z") == "Z" then 0
                       else (.z | capture("(?<s>[+-])(?<h>[0-9]{2}):?(?<m>[0-9]{2})")
                             | (if .s == "-" then -1 else 1 end) * ((.h | tonumber) * 3600 + (.m | tonumber) * 60))
                       end)) catch null)
          else null end;
'

previo=/dev/null
ajustes=/dev/null
if [ -n "${HOME:-}" ]; then
  [ -r "$HOME/.claude/jev/limites.json" ] && previo="$HOME/.claude/jev/limites.json"
  [ -r "$HOME/.claude/settings.json" ] && ajustes="$HOME/.claude/settings.json"
fi

# Un solo jq calcula todo. Devuelve líneas `variable='valor'` listas para eval;
# @sh pone las comillas.
#
# limites_json: uso de la cuenta (5 h y semana) para ~/.claude/jev/limites.json, que
# lee el guardián de subagentes. Varias sesiones escriben el mismo archivo y una
# inactiva trae datos viejos, así que se mezcla con lo que ya hay: con el mismo
# reinicio (±60 s) manda la sesión cuyo dato cambió desde su última lectura (`visto`),
# aunque baje; la que repite el suyo no toca nada, y una sesión nueva solo puede subirlo.
# Si el reinicio nuevo es posterior, gana
# el nuevo; si es anterior (dato de una ventana vieja), se conserva la ventana actual.
# Un archivo previo roto o ausente se ignora. Vacío si no llegan rate_limits.
#
# linea_json: lo que solo recibe la statusline (nombre, thinking, cache, PR) para el
# mod tablero: ~/.claude/tablero/linea/<session_id>.json.
datos=$("${vigilante[@]}" "$JQ" -r --rawfile previo "$previo" --rawfile ajustes "$ajustes" '
  def r: (. + 0.5 | floor);
  def dos: tostring | if length < 2 then "0" + . else . end;
  def dinero: (. * 100 | r) as $c | "\($c / 100 | floor).\($c % 100 | dos)";
  def falta: (. - now | floor) as $s
    | if $s <= 0 then "ya"
      else ($s / 86400 | floor) as $d | ($s % 86400 / 3600 | floor) as $h
        | ($s % 3600 / 60 | floor) as $m
        | if $d > 0 then "\($d)d\($h)h" elif $h > 0 then "\($h)h\($m)m" else "\($m)m" end
      end;
  def dia_hora: localtime as $t
    | (["dom","lun","mar","mié","jue","vie","sáb"][$t[6]]) + " \($t[3] | dos):\($t[4] | dos)";
  def num(f): if f == null then "" else f end;
  '"$JQ_EP"'
  def ventana(v): (try ({usado: (v.used_percentage | select(type == "number")),
                         reinicio: (v.resets_at | ep | select(. != null))}) catch null) // null;
  def numero: type == "number";
  def mezcla(actual; nueva; antes):
    if nueva == null then null
    elif (actual | type) != "object" or (actual.usado | numero | not)
         or (actual.reinicio | numero | not) then nueva
    elif nueva.reinicio - actual.reinicio > 60 then nueva
    elif actual.reinicio - nueva.reinicio > 60 then actual
    else {usado: (if antes == null then [nueva.usado, actual.usado] | max
                  elif antes != nueva.usado then nueva.usado
                  else actual.usado end),
          reinicio: ([nueva.reinicio, actual.reinicio] | max)} end;

  (.workspace.current_dir // .cwd // "") as $dir
  | ((try ($previo | fromjson) catch null) | if type == "object" then . else {} end) as $p
  | ((.session_id | strings) // "") as $sid
  | (($p.visto | objects) // {}) as $visto
  | (($visto[$sid] | objects) // {}) as $antes
  | ventana(.rate_limits.five_hour) as $h5
  | ventana(.rate_limits.seven_day) as $d7
  | ({actualizado: (now | floor),
      five_hour: mezcla($p.five_hour; $h5; $antes.five_hour),
      seven_day: mezcla($p.seven_day; $d7; $antes.seven_day)}
     | with_entries(select(.value != null))
     | if has("five_hour") or has("seven_day") then
         . + {visto: ($visto | del(.[$sid])
                      + {($sid): {five_hour: $h5.usado, seven_day: $d7.usado}}
                      | to_entries | .[-30:] | from_entries)}
         | tojson
       else "" end) as $limites
  | ({actualizado: (now | floor),
      session_id: .session_id,
      session_name: (.session_name // null),
      thinking: (if (.thinking.enabled | type) == "boolean" then .thinking.enabled else null end),
      prompt_cache: (if (.prompt_cache | type) == "object" then
          {warm: .prompt_cache.warm, ttl: .prompt_cache.ttl,
           expires_at: .prompt_cache.expires_at, hit_ratio: .prompt_cache.hit_ratio}
        else null end),
      pr: (if (.pr | type) == "object" then
          {number: .pr.number, url: .pr.url, review_state: (.pr.review_state // null)}
        else null end)
     } | tojson) as $linea
  | ((try ($ajustes | fromjson) catch null)
     | if (try (type == "object" and .enabledPlugins["tablero@exoesqueleto"] == true) catch false)
       then "1" else "" end) as $tablero
  | {
      modelo: (.model.display_name // "?"),
      dir: $dir,
      carpeta: ($dir | gsub("\\\\"; "/") | split("/") | map(select(. != "")) | last // ""),
      esfuerzo: (.effort.level // ""),
      thinking: (if .thinking.enabled == true then "on"
                 elif .thinking.enabled == false then "off" else "" end),
      sesion: (.session_name // ""),
      worktree: (.worktree.name // .workspace.git_worktree // ""),
      agente: (.agent.name // ""),
      rapido: (if .fast_mode == true then "1" else "" end),
      ctx: num(.context_window.used_percentage | if . == null then null else r end),
      cache_frio: (if .prompt_cache.warm == false then "1" else "" end),
      cache_pct: num(.prompt_cache.hit_ratio | if . == null then null else (. * 100 | r) end),
      costo: num(.cost.total_cost_usd | if . == null then null else dinero end),
      mas: (.cost.total_lines_added // 0),
      menos: (.cost.total_lines_removed // 0),
      duracion: num(.cost.total_duration_ms
        | if . == null then null
          else (. / 1000 | floor) as $s | ($s / 3600 | floor) as $h | ($s % 3600 / 60 | floor) as $m
            | if $h > 0 then "\($h)h\($m | dos)m" else "\($m)m" end
          end),
      s5_pct: num(.rate_limits.five_hour.used_percentage | if . == null then null else r end),
      s5_falta: num(.rate_limits.five_hour.resets_at | ep | if . == null then null else falta end),
      s7_pct: num(.rate_limits.seven_day.used_percentage | if . == null then null else r end),
      s7_falta: num(.rate_limits.seven_day.resets_at | ep | if . == null then null else falta end),
      s7_dia: num(.rate_limits.seven_day.resets_at | ep | if . == null then null else dia_hora end),
      hora: (now | localtime | "\(.[3] | dos):\(.[4] | dos)"),
      limites_json: $limites,
      # Viejo: falta o lleva más de 10 min sin cambiar. Las sesiones con un tablero
      # anterior a 1.9 no lo escriben, y el tope de Jev no debe quedarse sin dato.
      limites_viejo: (if (($p.actualizado // 0) | type) == "number" and (now - ($p.actualizado // 0)) <= 600
                      then "" else "1" end),
      sesion_id: (.session_id // "" | tostring),
      linea_json: $linea,
      tablero: $tablero
    }
  | to_entries[] | "\(.key)=\(.value | tostring | @sh)"
' <<<"$entrada" 2>/dev/null)
datos=${datos//$'\r'/}

if [ -z "$datos" ]; then
  printf '%s\n' "statusline: no pude leer los datos de la sesión"
  exit 0
fi
eval "$datos"

# Escribe $4 en $2 de forma atómica (temporal en la misma carpeta $1 y mv -f).
# $3 es el prefijo del temporal. Antes borra temporales con ese prefijo más viejos
# que el destino: son de ejecuciones que se cancelaron entre crear el temporal y el mv.
# Cualquier fallo se ignora en silencio.
escribir_atomico() {
  local carpeta=$1 destino=$2 prefijo=$3 contenido=$4 tmp f
  local -a huerfanos=()
  if [ ! -d "$carpeta" ]; then
    mkdir -p "$carpeta" 2>/dev/null && chmod 700 "$carpeta" 2>/dev/null || return 0
  fi
  if [ -e "$destino" ]; then
    for f in "$carpeta/$prefijo".*; do
      [ -e "$f" ] && [ "$f" -ot "$destino" ] && huerfanos+=("$f")
    done
    [ ${#huerfanos[@]} -gt 0 ] && rm -f -- "${huerfanos[@]}" 2>/dev/null
  fi
  tmp="$carpeta/$prefijo.$$.$RANDOM"
  if printf '%s\n' "$contenido" >"$tmp" 2>/dev/null && mv -f "$tmp" "$destino" 2>/dev/null; then
    :
  else
    rm -f "$tmp" 2>/dev/null
  fi
  return 0
}

if [ -n "${HOME:-}" ]; then
  # Con el tablero activo, limites.json lo escribe el tablero con los datos del motor,
  # salvo que lleve más de 10 min sin cambiar (sesiones con un tablero anterior a 1.9).
  { [ -z "$tablero" ] || [ -n "$limites_viejo" ]; } && [ -n "$limites_json" ] \
    && escribir_atomico "$HOME/.claude/jev" "$HOME/.claude/jev/limites.json" .limites "$limites_json"
  # Solo ids de letras, cifras, guion y guion bajo: nada de rutas.
  [[ "$sesion_id" =~ ^[A-Za-z0-9_-]+$ ]] \
    && escribir_atomico "$HOME/.claude/tablero/linea" "$HOME/.claude/tablero/linea/$sesion_id.json" .linea "$linea_json"
fi

# Con el mod tablero activo, todo esto lo muestra el tablero: la statusline calla.
[ -n "$tablero" ] && exit 0

# Colores
R=$'\e[0m'; DIM=$'\e[2m'; B=$'\e[1m'
CYAN=$'\e[36m'; MAG=$'\e[35m'; GRN=$'\e[32m'; YEL=$'\e[33m'; RED=$'\e[31m'; BLU=$'\e[34m'
SEP="${DIM} · ${R}"

# Verde < 70, amarillo < 90, rojo ≥ 90. Deja el color en $cp (sin subshell).
color_pct() {
  local p=$1
  if [ -z "$p" ]; then cp=$DIM; elif [ "$p" -ge 90 ]; then cp=$RED; elif [ "$p" -ge 70 ]; then cp=$YEL; else cp=$GRN; fi
}

# Rama git (si la carpeta es un repo); «*» si hay cambios sin guardar.
# Una sola llamada: status --porcelain=v2 --branch trae la rama y los cambios.
rama=""
if [ -n "$dir" ] && command -v git >/dev/null 2>&1; then
  estado=$(git -C "$dir" --no-optional-locks status --porcelain=v2 --branch 2>/dev/null)
  b=""; sucio=""
  while IFS= read -r ln_; do
    case $ln_ in
      "# branch.head "*) b=${ln_#"# branch.head "} ;;
      "#"*) ;;
      ?*) sucio="${YEL}*${R}"; break ;;
    esac
  done <<<"${estado//$'\r'/}"
  [ "$b" = "(detached)" ] && b=""
  [ -n "$b" ] && rama="${MAG}⎇ ${b}${R}${sucio}"
fi

l1="${B}${CYAN}${modelo}${R}"
[ -n "$rapido" ] && l1+=" ${YEL}⚡${R}"
[ -n "$sesion" ] && l1+="${SEP}${B}«${sesion}»${R}"
[ -n "$carpeta" ] && l1+="${SEP}${BLU}📁 ${carpeta}${R}"
[ -n "$rama" ] && l1+="${SEP}${rama}"
[ -n "$worktree" ] && l1+="${SEP}${MAG}🌿 ${worktree}${R}"
[ -n "$agente" ] && l1+="${SEP}${CYAN}🤖 ${agente}${R}"
[ -n "$esfuerzo" ] && l1+="${SEP}eff ${B}${esfuerzo}${R}"
[ -n "$thinking" ] && l1+="${SEP}thinking ${B}${thinking}${R}"

# Contexto usado
if [ -n "$ctx" ]; then
  color_pct "$ctx"
  l2="ctx ${cp}${ctx}%${R}"
else
  l2="ctx ${DIM}–${R}"
fi

# Caché: % de aciertos (verde ≥ 80, amarillo ≥ 50, rojo abajo); ❄ si está fría
if [ -n "$cache_frio" ]; then
  l2+="${SEP}cache ${DIM}❄${R}"
elif [ -n "$cache_pct" ]; then
  if [ "$cache_pct" -ge 80 ]; then hc=$GRN; elif [ "$cache_pct" -ge 50 ]; then hc=$YEL; else hc=$RED; fi
  l2+="${SEP}cache ${hc}${cache_pct}%${R}"
fi

[ -n "$costo" ] && l2+="${SEP}\$${costo}"

# Líneas añadidas / quitadas
if [ "$mas" != 0 ] || [ "$menos" != 0 ]; then
  l2+="${SEP}${GRN}+${mas}${R} ${RED}−${menos}${R}"
fi

[ -n "$duracion" ] && l2+="${SEP}⏱ ${duracion}"

# Límites de la suscripción: sesión (5 h) y semanal (7 días)
if [ -n "$s5_pct" ]; then
  color_pct "$s5_pct"
  seg="sesión ${cp}${s5_pct}%${R}"
  [ -n "$s5_falta" ] && seg+=" ${DIM}↻ ${s5_falta}${R}"
  l2+="${SEP}${seg}"
fi
if [ -n "$s7_pct" ]; then
  color_pct "$s7_pct"
  seg="semana ${cp}${s7_pct}%${R}"
  [ -n "$s7_falta" ] && seg+=" ${DIM}↻ ${s7_falta} (${s7_dia})${R}"
  l2+="${SEP}${seg}"
fi

# Perfil de AWS (solo si está definido en el entorno de Claude Code) y hora
[ -n "${AWS_PROFILE:-}" ] && l2+="${SEP}${YEL}☁ ${AWS_PROFILE}${R}"
l2+="${SEP}${DIM}🕐 ${hora}${R}"

printf '%s\n' "${l1}${SEP}${l2}"
