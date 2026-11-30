#!/usr/bin/env python3
"""PreToolUse(Bash): rechaza un `rm` relativo con `/*` después de un `cd`.

Claude Code pide aprobación para ese comando aunque la sesión tenga bypass, porque no sabe
qué carpeta borraría, y la sesión se queda parada hasta que alguien contesta. Con la ruta
absoluta no pregunta. Este hook lo rechaza al momento y le dice a Claude cómo escribirlo.

Solo rechaza; nunca autoriza nada. Ante un fallo propio deja pasar el comando, y Claude Code
hace su revisión de siempre.
"""
import importlib.util
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2\s*$", re.S | re.M)
ABSOLUTA = ("/", "~", "$", "`")
MOTIVO = ("`rm` relativo con comodín después de `cd`: Claude Code pediría aprobación a la persona, "
          "aunque tenga bypass, y la sesión se quedaría parada. Comprueba qué carpeta es y vuelve a "
          "correrlo con la ruta absoluta: rm -f \"/ruta/completa\"/%s")


def objetivo_dudoso(comando):
    """El primer objetivo relativo que acaba en `*` de un `rm` que va después de un cd; o None."""
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-kill.py")
    spec = importlib.util.spec_from_file_location("guard_kill", ruta)
    gk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gk)

    cambio = False
    comando = HEREDOC.sub(r"\3\n", comando)  # el cuerpo de un heredoc es texto, no comandos
    for tuberia in gk.pipelines(gk.tokenize(comando)):
        for segmento in tuberia:
            argv = gk.strip_wrappers(gk.strip_redirections(segmento))
            if not argv:
                continue
            if argv[0] in ("cd", "pushd"):
                cambio = True
            elif cambio and gk.nombre(argv[0]) == "rm":
                for a in argv[1:]:
                    if a.split("/")[-1] == "*" and not a.startswith(ABSOLUTA):
                        return a
    return None


def main():
    try:
        comando = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))["tool_input"]["command"]
        if "rm" not in comando or "*" not in comando:
            return
        objetivo = objetivo_dudoso(comando)
    except Exception:
        return  # un error propio nunca debe frenar el trabajo normal
    if objetivo:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": MOTIVO % objetivo,
        }}))


if __name__ == "__main__":
    main()
