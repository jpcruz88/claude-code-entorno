#!/usr/bin/env python3
"""SessionStart: avisa al usuario cuando la sesión va a gastar de más.

Avisa (con `systemMessage`, que ve el usuario, no Claude) en tres casos:

- La sesión arranca o se reanuda con un modelo que no es Haiku ni Sonnet, o con
  esfuerzo `xhigh`. El esfuerzo sale de la transcripción al reanudar y de
  `modelSettings` en settings.json al arrancar.
- El modelo por omisión de settings.json no es Haiku ni Sonnet. Lo cambia `/model`
  en cualquier sesión («saved as your default for new sessions») sin que se note.
- Al reanudar, volver a cachear el contexto cuesta al menos `RECACHE_USD` dólares.

No avisa en subagentes ni al compactar o limpiar, ni con un proveedor que no es
Anthropic (`ANTHROPIC_BASE_URL` de cl-ds, cl-go o cl-or): ahí no cuentan sus precios. Cualquier fallo propio sale con
código 0 y sin texto: este hook nunca bloquea.
"""
import json
import os
import re
import sys
from pathlib import Path

BARATOS = ("haiku", "sonnet")
ESFUERZO_CARO = "xhigh"
RECACHE_USD = 1.0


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


def main(entrada, home, env=None):
    origen = entrada.get("source")
    if origen not in ("startup", "resume") or entrada.get("agent_type"):
        return None
    if _proveedor_externo(os.environ if env is None else env):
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


if __name__ == "__main__":
    try:
        salida = main(json.loads(sys.stdin.read()), Path.home())
        if salida:
            print(json.dumps(salida, ensure_ascii=False))
    except Exception:
        pass  # un error propio nunca debe frenar la sesión
