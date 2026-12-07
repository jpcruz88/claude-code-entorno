#!/usr/bin/env python3
"""UserPromptSubmit y SessionStart: caveman, aviso de modelo y Jev en sombra, en un solo proceso.

Antes eran tres procesos de Python en cada mensaje (caveman-activo.py, jev-sesion.py y
aviso-modelo.py). En Windows cada proceso nuevo cuesta cerca de 1 s por los antivirus, y
esto corre en cada mensaje de cada sesión. Aquí se carga cada pieza desde esta misma
carpeta, se llama a su `main()` y se unen las salidas:

- caveman-activo.py pone el `hookSpecificOutput` (el contexto que ve Claude).
- aviso-modelo.py pone el `systemMessage` (lo que ve la persona).
- jev-sesion.py solo se lanza, ya en segundo plano, si `"sesion": "sombra"` está en
  ~/.claude/jev/config.json y el evento es un mensaje; apagado no cuesta ningún proceso.

Si una pieza falla por dentro se salta: un error propio nunca frena el trabajo. Los tres
scripts siguen existiendo y funcionando solos.
"""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
CARPETA = Path(__file__).resolve().parent


def _cargar(script):
    spec = importlib.util.spec_from_file_location(
        "ctx_" + script.replace("-", "_").replace(".py", ""), str(CARPETA / script))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


CAVEMAN = _cargar("caveman-activo.py")
AVISO = _cargar("aviso-modelo.py")


def lanzar_jev(crudo):
    """Lanza jev-sesion.py desacoplado: no espera su respuesta de red."""
    opciones = {"stdin": subprocess.PIPE, "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        opciones["creationflags"] = (getattr(subprocess, "DETACHED_PROCESS", 0x8)
                                     | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
    else:
        opciones["start_new_session"] = True
    proceso = subprocess.Popen([sys.executable, str(CARPETA / "jev-sesion.py")], **opciones)
    try:
        proceso.stdin.write(crudo)
        proceso.stdin.close()
    except OSError:
        pass


def _jev_en_sombra(home):
    try:
        config = json.loads((Path(home) / ".claude" / "jev" / "config.json")
                            .read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(config, dict) and config.get("sesion") == "sombra"


def _seguro(funcion, *args):
    try:
        return funcion(*args)
    except Exception:
        return None


def revisar(entrada, home, env=None):
    env = os.environ if env is None else env
    salidas = [_seguro(CAVEMAN.main, entrada, Path(home)),
               _seguro(AVISO.main, entrada, Path(home), env)]
    if entrada.get("hook_event_name") == "UserPromptSubmit" and _jev_en_sombra(home):
        _seguro(lanzar_jev, json.dumps(entrada).encode("utf-8"))
    final = {}
    mensajes = []
    for s in salidas:
        if not s:
            continue
        if s.get("hookSpecificOutput"):
            final["hookSpecificOutput"] = s["hookSpecificOutput"]
        if s.get("systemMessage"):
            mensajes.append(s["systemMessage"])
    if mensajes:
        final["systemMessage"] = "\n".join(mensajes)
    return final or None


if __name__ == "__main__":
    try:
        salida = revisar(json.loads(sys.stdin.buffer.read().decode("utf-8", "replace")),
                         Path.home())
        if salida:
            print(json.dumps(salida, ensure_ascii=False))
    except Exception:
        pass  # un error propio nunca debe frenar la sesión
    sys.exit(0)
