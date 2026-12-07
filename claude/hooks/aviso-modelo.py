#!/usr/bin/env python3
"""Avisa al usuario cuando la sesión principal gasta de más, y frena /model por encima del ritmo.

UserPromptSubmit, en cada mensaje (también en sesiones abiertas antes de instalarlo):
avisa con un texto llamativo si la sesión usa esfuerzo `xhigh` o `max`, o si su modelo
o esfuerzo pasan del tope del ritmo semanal (el mismo de los subagentes, jev_limites).

PreModelSwitch: por encima del ritmo, `/model` no deja subir por encima del tope. Sin
dato de uso no bloquea; con `CLAUDE_SIN_TOPE=1` en el entorno tampoco.

`aviso-modelo.py --arranque <argumentos de claude>`: lo llaman la función `claude` de
terminal.sh y el atajo `cl` antes de lanzar Claude (también al reanudar con -c, -r o desde
herdr). Por encima del ritmo imprime «modelo esfuerzo» (como mucho sonnet medium), que
ellos pasan como --model y --effort, y avisa por stderr. No cambia nada si el usuario ya
eligió --model o --effort, con -p, con un subcomando, sin dato de uso o con
`CLAUDE_SIN_TOPE=1`.

SessionStart, al arrancar o reanudar, avisa (con `systemMessage`, que ve el usuario, no
Claude) en tres casos:

- La sesión arranca o se reanuda con un modelo que no es Haiku ni Sonnet, o con
  esfuerzo `xhigh`. El esfuerzo sale de la transcripción al reanudar y de
  `modelSettings` en settings.json al arrancar.
- El modelo por omisión de settings.json no es Haiku ni Sonnet. Lo cambia `/model`
  en cualquier sesión («saved as your default for new sessions») sin que se note.
- Al reanudar, volver a cachear el contexto cuesta al menos `RECACHE_USD` dólares.

No avisa en subagentes ni al compactar o limpiar, ni con un proveedor que no es
Anthropic (`ANTHROPIC_BASE_URL` de cl-ds, cl-go o cl-or): ahí no cuentan sus precios. Cualquier fallo propio sale con
código 0 y sin texto: este hook nunca bloquea por un error suyo.
"""
import json
import os
import re
import sys
from pathlib import Path

BARATOS = ("haiku", "sonnet")
ESFUERZO_CARO = "xhigh"
ESFUERZOS_ALARMA = ("xhigh", "max")
RECACHE_USD = 1.0
VENTANA_BYTES = 2 * 1024 * 1024


def _es_caro(modelo):
    return bool(modelo) and not any(b in modelo.lower() for b in BARATOS)


def _nombre(modelo):
    """claude-opus-5-5 -> Opus 5.5"""
    m = re.match(r"(?:claude-)?([a-z]+)-(\d+)-(\d+)", modelo or "")
    return "%s %s.%s" % (m.group(1).capitalize(), m.group(2), m.group(3)) if m else modelo


def _ajustes(home):
    try:
        return json.loads((Path(home) / ".claude" / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _esfuerzo_de_transcripcion(ruta):
    esfuerzo = None
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            for linea in f:
                try:
                    d = json.loads(linea)
                except ValueError:
                    continue
                if d.get("type") == "assistant" and not d.get("isSidechain") and d.get("effort"):
                    esfuerzo = d["effort"]
    except OSError:
        pass
    return esfuerzo


def _proveedor_externo(env):
    url = (env.get("ANTHROPIC_BASE_URL") or "").strip()
    return bool(url) and "anthropic.com" not in url


def _ultimo_de_transcripcion(ruta):
    """(modelo, esfuerzo) de la última respuesta de la sesión principal.

    Lee el final del archivo (una sesión puede pesar 200 MB y esto corre en cada mensaje).
    Si en esa ventana no hay respuestas, la agranda ×8 hasta leer el archivo entero."""
    try:
        with open(ruta, "rb") as crudo:
            tamano = crudo.seek(0, 2)
            ventana = VENTANA_BYTES
            while True:
                inicio = max(0, tamano - ventana)
                crudo.seek(inicio)
                if inicio:
                    crudo.readline()  # descarta la línea cortada por la mitad
                trozo = crudo.read().decode("utf-8", "replace")
                modelo, esfuerzo = _ultimo_del_texto(trozo)
                if modelo or esfuerzo or inicio == 0:
                    return modelo, esfuerzo
                ventana *= 8
    except (OSError, TypeError):
        return None, None


def _ultimo_del_texto(trozo):
    modelo = esfuerzo = None
    for linea in trozo.splitlines():
        try:
            d = json.loads(linea)
        except ValueError:
            continue
        if d.get("type") != "assistant" or d.get("isSidechain"):
            continue
        m = (d.get("message") or {}).get("model")
        if m and m != "<synthetic>":
            modelo = m
        esfuerzo = d.get("effort") or esfuerzo
    return modelo, esfuerzo


def _tope(home):
    """Tope vigente de jev_limites, o None sin dato de uso reciente."""
    import time
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import jev_limites
    ahora = time.time()
    limites = jev_limites.leer_limites(home, ahora)
    if limites is None:
        return None
    try:
        config = json.loads((Path(home) / ".claude" / "jev" / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        config = {}
    tope = jev_limites.calcular_tope(limites, ahora, config)
    return tope if tope.get("motivo") else None


def _por_encima(modelo, esfuerzo, tope):
    import jev_limites
    return jev_limites.aplicar_tope(modelo, esfuerzo, tope) != (modelo, esfuerzo)


def _en_cada_mensaje(entrada, home, env):
    if entrada.get("agent_id"):
        return None
    modelo, esfuerzo = _ultimo_de_transcripcion(entrada.get("transcript_path") or "")
    esfuerzo = ((entrada.get("effort") or {}).get("level") or env.get("CLAUDE_EFFORT")
                or esfuerzo)
    # En el primer mensaje aún no hay respuestas: el modelo no se sabe, el esfuerzo sí.
    nombre = _nombre(modelo) if modelo else "un modelo"
    avisos = []
    if esfuerzo in ESFUERZOS_ALARMA:
        avisos.append("🚨 EXTRA HIGH 🚨 Esta sesión usa %s con esfuerzo %s: gasta varias veces "
                      "más. Baja con /effort medium y, si no hace falta, /model sonnet." % (
                          nombre, esfuerzo))
    tope = _tope(home)
    if tope and modelo and _por_encima(modelo, esfuerzo, tope):
        avisos.append("⚠️ Vas por encima del ritmo semanal (%s): el tope ahora es %s · %s. "
                      "Esta sesión usa %s%s." % (
                          tope["motivo"], tope["modelo_max"], tope["esfuerzo_max"], nombre,
                          " · %s" % esfuerzo if esfuerzo else ""))
    return {"systemMessage": "\n".join(avisos)} if avisos else None


def _cambio_de_modelo(entrada, home, env):
    pedido = entrada.get("requested_model")
    if not pedido or env.get("CLAUDE_SIN_TOPE") == "1":
        return None
    tope = _tope(home)
    if not tope or not _por_encima(pedido, None, tope):
        return None
    return {"hookSpecificOutput": {
        "hookEventName": "PreModelSwitch",
        "permissionDecision": "deny",
        "permissionDecisionReason": (
            "Vas por encima del ritmo semanal (%s): el tope ahora es %s · %s, así que no "
            "subo a %s. Para saltarlo a propósito, arranca Claude con CLAUDE_SIN_TOPE=1." % (
                tope["motivo"], tope["modelo_max"], tope["esfuerzo_max"], pedido))}}


def arranque(args, home, env):
    """(modelo, esfuerzo) con que lanzar Claude, o None si no hay que cambiar nada."""
    if env.get("CLAUDE_SIN_TOPE") == "1" or _proveedor_externo(env):
        return None
    if args and not args[0].startswith("-"):
        return None  # subcomando (mcp, plugin…) o un mensaje inicial
    for a in args:
        if a in ("-p", "--print") or a.split("=")[0] in ("--model", "--effort"):
            return None
    tope = _tope(home)
    if not tope:
        return None
    import jev_limites
    modelo = min(tope["modelo_max"], "sonnet", key=jev_limites.MODELOS.index)
    esfuerzo = min(tope["esfuerzo_max"], "medium", key=jev_limites.ESFUERZOS.index)
    return modelo, esfuerzo


def main(entrada, home, env=None):
    env = os.environ if env is None else env
    if _proveedor_externo(env):
        return None
    evento = entrada.get("hook_event_name")
    if evento == "UserPromptSubmit":
        return _en_cada_mensaje(entrada, home, env)
    if evento == "PreModelSwitch":
        return _cambio_de_modelo(entrada, home, env)
    origen = entrada.get("source")
    if origen not in ("startup", "resume") or entrada.get("agent_type"):
        return None
    ajustes = _ajustes(home)
    modelo = entrada.get("model") or ""
    esfuerzo = None
    if origen == "resume" and entrada.get("transcript_path"):
        esfuerzo = _esfuerzo_de_transcripcion(entrada["transcript_path"])
    if not esfuerzo:
        esfuerzo = ((ajustes.get("modelSettings") or {}).get(modelo) or {}).get("effortLevel")

    avisos = []
    if _es_caro(modelo) or esfuerzo == ESFUERZO_CARO:
        avisos.append("Esta sesión usa %s%s: gasta varias veces más que Sonnet. Si la tarea "
                      "no lo pide, cambia con /model y /effort." % (
                          _nombre(modelo), " con esfuerzo %s" % esfuerzo if esfuerzo else ""))
    por_omision = ajustes.get("model")
    if isinstance(por_omision, str) and _es_caro(por_omision):
        avisos.append('El modelo por omisión para sesiones nuevas es "%s" (lo guarda /model '
                      'en cualquier sesión). Para volver a Sonnet: /model sonnet.' % por_omision)
    costo = entrada.get("estimated_cache_write_usd") or 0
    if entrada.get("prompt_cache_likely_expired") and costo >= RECACHE_USD:
        avisos.append("Reanudar vuelve a cachear %s tokens de contexto: unos $%.2f. "
                      "Si no hace falta todo, empieza una sesión nueva." % (
                          "{:,}".format(entrada.get("context_tokens") or 0), costo))
    return {"systemMessage": "\n".join(avisos)} if avisos else None


if __name__ == "__main__" and sys.argv[1:2] == ["--arranque"]:
    try:
        elegido = arranque(sys.argv[2:], Path.home(), os.environ)
        if elegido:
            print("%s %s" % elegido)
            sys.stderr.write(
                "⚠️  Vas por encima del ritmo semanal: Claude arranca en %s · %s. Para saltarlo "
                "a propósito: CLAUDE_SIN_TOPE=1 claude …\n" % elegido)
    except Exception:
        pass  # un error propio nunca debe impedir arrancar Claude
elif __name__ == "__main__":
    try:
        salida = main(json.loads(sys.stdin.read()), Path.home())
        if salida:
            print(json.dumps(salida, ensure_ascii=False))
    except Exception:
        pass  # un error propio nunca debe frenar la sesión
