#!/usr/bin/env python3
"""PreToolUse: corre guard-kill, guard-rm y guard-fable en un solo proceso.

Lanzar un proceso por guardia es lento (sobre todo con antivirus). Aquí se carga
cada guardia desde esta misma carpeta y se ejecuta su `main()` con el mismo evento.
Si un guardia falla por dentro, se salta: un error propio nunca frena el trabajo.
Una sola salida se pasa tal cual; si varios deniegan, se unen sus motivos en un deny.
"""
import importlib.util
import io
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

CARPETA = Path(__file__).resolve().parent
# (script, herramientas que revisa; None = todas)
GUARDIAS = [("guard-kill.py", {"Bash", "PowerShell"}), ("guard-rm.py", {"Bash"}),
            ("guard-fable.py", None)]


def _correr(script, crudo):
    nombre = "guardia_" + script.replace("-", "_").replace(".py", "")
    spec = importlib.util.spec_from_file_location(nombre, str(CARPETA / script))
    modulo = importlib.util.module_from_spec(spec)
    entrada, salida = sys.stdin, sys.stdout
    sys.stdin = io.TextIOWrapper(io.BytesIO(crudo), encoding="utf-8")
    sys.stdout = io.StringIO()
    try:
        try:
            spec.loader.exec_module(modulo)
            modulo.main()
        except SystemExit:
            pass
        except Exception:
            return ""
        return sys.stdout.getvalue()
    finally:
        sys.stdin, sys.stdout = entrada, salida


def revisar(crudo):
    try:
        herramienta = json.loads(crudo.decode("utf-8", "replace")).get("tool_name")
    except Exception:
        return ""
    salidas = []
    for script, herramientas in GUARDIAS:
        if herramientas is None or herramienta in herramientas:
            salida = _correr(script, crudo)
            if salida.strip():
                salidas.append(salida)
    if len(salidas) <= 1:
        return salidas[0] if salidas else ""
    try:
        motivos = [json.loads(s)["hookSpecificOutput"]["permissionDecisionReason"]
                   for s in salidas]
    except Exception:
        return salidas[0]
    return json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "\n\n".join(motivos),
    }}) + "\n"


if __name__ == "__main__":
    sys.stdout.write(revisar(sys.stdin.buffer.read()))
