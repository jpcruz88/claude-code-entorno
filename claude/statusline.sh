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

entrada=$(cat)

# Windows: winget agrega jq al PATH del usuario, pero lo que ya estaba abierto al
# instalarlo (una terminal, herdr…) sigue con el PATH viejo hasta reiniciarse.
# Mientras tanto, se usa el jq de la carpeta donde lo deja winget.
if ! command -v jq >/dev/null 2>&1 && [ -n "${LOCALAPPDATA:-}" ]; then
  for f in "${LOCALAPPDATA//\\//}"/Microsoft/WinGet/{Links,Packages/jqlang.jq_*}/jq.exe; do
    if [ -x "$f" ]; then
      jq_winget=$f
      jq() { "$jq_winget" "$@"; }
      break
    fi
  done
fi

if ! command -v jq >/dev/null 2>&1; then
  printf '%s\n' "statusline: falta jq (macOS: brew install jq · Windows: winget install jqlang.jq)"
  exit 0
fi

# Fecha de reinicio a epoch en segundos: acepta número, o texto ISO 8601 con Z o con
# offset (+01:00, -0600). Lo usan los dos jq de abajo.
JQ_EP=$(cat <<'FIN'
  def ep: if type == "number" then floor
          elif type == "string" then
            (try (capture("^(?<f>[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\\.[0-9]+)?(?<z>Z|[+-][0-9]{2}:?[0-9]{2})?$")
                  | (.f + "Z" | fromdateiso8601)
                    - (if (.z // "Z") == "Z" then 0
                       else (.z | capture("(?<s>[+-])(?<h>[0-9]{2}):?(?<m>[0-9]{2})")
                             | (if .s == "-" then -1 else 1 end) * ((.h | tonumber) * 3600 + (.m | tonumber) * 60))
                       end)) catch null)
          else null end;
FIN
)

# Un solo jq calcula todo (en Windows cada programa que se lanza cuesta tiempo).
# Devuelve líneas `variable='valor'` listas para eval; @sh pone las comillas.
datos=$(jq -r '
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
  (.workspace.current_dir // .cwd // "") as $dir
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
      hora: (now | localtime | "\(.[3] | dos):\(.[4] | dos)")
    }
  | to_entries[] | "\(.key)=\(.value | tostring | @sh)"
' <<<"$entrada" 2>/dev/null | tr -d '\r')

if [ -z "$datos" ]; then
  printf '%s\n' "statusline: no pude leer los datos de la sesión"
  exit 0
fi
eval "$datos"

# Guarda el uso de la cuenta (5 h y semana) en ~/.claude/jev/limites.json para que el
# guardián de subagentes lo lea. Escritura atómica (temporal en la misma carpeta y
# mv -f); solo si llegan rate_limits; cualquier fallo se ignora en silencio.
# Varias sesiones escriben el mismo archivo y una inactiva trae datos viejos, así que
# el jq mezcla con lo que ya hay (sin lanzar otro proceso): con el mismo reinicio
# (±60 s) se queda el `usado` mayor; si el reinicio nuevo es posterior, gana el nuevo;
# si es anterior (dato de una ventana vieja), se conserva la ventana actual. Un archivo
# previo roto o ausente se ignora.
guardar_uso() {
  local json carpeta tmp previo
  carpeta="${HOME:-}/.claude/jev"
  [ -n "${HOME:-}" ] || return 0
  previo="$carpeta/limites.json"
  [ -r "$previo" ] || previo=/dev/null
  json=$(jq -c --rawfile previo "$previo" '
    '"$JQ_EP"'
    def ventana(v): (try ({usado: (v.used_percentage | select(type == "number")),
                           reinicio: (v.resets_at | ep | select(. != null))}) catch null) // null;
    def numero: type == "number";
    def mezcla(actual; nueva):
      if nueva == null then null
      elif (actual | type) != "object" or (actual.usado | numero | not)
           or (actual.reinicio | numero | not) then nueva
      elif nueva.reinicio - actual.reinicio > 60 then nueva
      elif actual.reinicio - nueva.reinicio > 60 then actual
      else {usado: ([nueva.usado, actual.usado] | max),
            reinicio: ([nueva.reinicio, actual.reinicio] | max)} end;
    (try ($previo | fromjson) catch null) as $p
    | (if ($p | type) == "object" then $p else {} end) as $p
    | {actualizado: (now | floor),
       five_hour: mezcla($p.five_hour; ventana(.rate_limits.five_hour)),
       seven_day: mezcla($p.seven_day; ventana(.rate_limits.seven_day))}
    | with_entries(select(.value != null))
    | select(has("five_hour") or has("seven_day"))
  ' <<<"$entrada" 2>/dev/null | tr -d '\r') || return 0
  [ -n "$json" ] || return 0
  mkdir -p "$carpeta" 2>/dev/null && chmod 700 "$carpeta" 2>/dev/null
  tmp=$(mktemp "$carpeta/.limites.XXXXXX" 2>/dev/null) || return 0
  if printf '%s\n' "$json" >"$tmp" 2>/dev/null && mv -f "$tmp" "$carpeta/limites.json" 2>/dev/null; then
    :
  else
    rm -f "$tmp" 2>/dev/null
  fi
  return 0
}
guardar_uso 2>/dev/null || true

# Lo que solo recibe la statusline (nombre, thinking, cache, PR) para el mod tablero:
# ~/.claude/tablero/linea/<session_id>.json, escrito de forma atómica.
guardar_linea() {
  local id json carpeta tmp
  [ -n "${HOME:-}" ] || return 0
  id=$(jq -r '.session_id // empty' <<<"$entrada" 2>/dev/null | tr -d '\r') || return 0
  # Solo ids de letras, cifras, guion y guion bajo: nada de rutas.
  [[ "$id" =~ ^[A-Za-z0-9_-]+$ ]] || return 0
  json=$(jq -c '{
      actualizado: (now | floor),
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
    }' <<<"$entrada" 2>/dev/null | tr -d '\r') || return 0
  [ -n "$json" ] || return 0
  carpeta="$HOME/.claude/tablero/linea"
  mkdir -p "$carpeta" 2>/dev/null && chmod 700 "$carpeta" 2>/dev/null
  tmp=$(mktemp "$carpeta/.linea.XXXXXX" 2>/dev/null) || return 0
  if printf '%s\n' "$json" >"$tmp" 2>/dev/null && mv -f "$tmp" "$carpeta/$id.json" 2>/dev/null; then
    :
  else
    rm -f "$tmp" 2>/dev/null
  fi
  return 0
}
guardar_linea 2>/dev/null || true

# Con el mod tablero activo, todo esto lo muestra el tablero: la statusline calla.
if jq -e '.enabledPlugins["tablero@claude-code-entorno"] == true' "${HOME:-}/.claude/settings.json" >/dev/null 2>&1; then
  exit 0
fi

# Colores
R=$'\e[0m'; DIM=$'\e[2m'; B=$'\e[1m'
CYAN=$'\e[36m'; MAG=$'\e[35m'; GRN=$'\e[32m'; YEL=$'\e[33m'; RED=$'\e[31m'; BLU=$'\e[34m'
SEP="${DIM} · ${R}"

# Verde < 70, amarillo < 90, rojo ≥ 90
color_pct() {
  local p=$1
  if [ -z "$p" ]; then echo "$DIM"; elif [ "$p" -ge 90 ]; then echo "$RED"; elif [ "$p" -ge 70 ]; then echo "$YEL"; else echo "$GRN"; fi
}

# Rama git (si la carpeta es un repo); «*» si hay cambios sin guardar
rama=""
if [ -n "$dir" ] && command -v git >/dev/null 2>&1 \
   && b=$(git -C "$dir" --no-optional-locks branch --show-current 2>/dev/null) && [ -n "$b" ]; then
  sucio=""
  [ -n "$(git -C "$dir" --no-optional-locks status --porcelain 2>/dev/null | head -1)" ] && sucio="${YEL}*${R}"
  rama="${MAG}⎇ ${b}${R}${sucio}"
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
  l2="ctx $(color_pct "$ctx")${ctx}%${R}"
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
  seg="sesión $(color_pct "$s5_pct")${s5_pct}%${R}"
  [ -n "$s5_falta" ] && seg+=" ${DIM}↻ ${s5_falta}${R}"
  l2+="${SEP}${seg}"
fi
if [ -n "$s7_pct" ]; then
  seg="semana $(color_pct "$s7_pct")${s7_pct}%${R}"
  [ -n "$s7_falta" ] && seg+=" ${DIM}↻ ${s7_falta} (${s7_dia})${R}"
  l2+="${SEP}${seg}"
fi

# Perfil de AWS (solo si está definido en el entorno de Claude Code) y hora
[ -n "${AWS_PROFILE:-}" ] && l2+="${SEP}${YEL}☁ ${AWS_PROFILE}${R}"
l2+="${SEP}${DIM}🕐 ${hora}${R}"

printf '%s\n' "${l1}${SEP}${l2}"
