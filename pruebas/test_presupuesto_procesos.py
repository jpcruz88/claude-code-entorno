"""Presupuesto de procesos de los hooks de claude/settings.base.json.

En Windows de empresa cada proceso nuevo cuesta cerca de 1 s (antivirus en tiempo real) y
los hooks corren cientos de veces por hora en cada sesión. Esta prueba cuenta cuántos hooks
de comando (un proceso cada uno) corren por evento y falla si alguno pasa de su tope.
Para subir un tope hay que justificarlo en el PR (ver CONTRIBUTING.md, «Hooks y procesos»).
"""
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOOKS = json.loads((RAIZ / "claude" / "settings.base.json").read_text(encoding="utf-8"))["hooks"]

# Herramientas de uso común: una llamada no debe costar más de 1 proceso.
HERRAMIENTAS_FRECUENTES = ["Bash", "PowerShell", "Write", "Edit", "NotebookEdit", "Read",
                           "Grep", "Glob"]
# Agent, Task y Workflow son raras (una por subagente): guard-subagentes.py + guardias.py.
HERRAMIENTAS_RARAS = {"Agent": 2, "Task": 2, "Workflow": 2}
# Una vez por sesión (o por compactación): tope actual, no debe crecer.
POR_ARRANQUE = {"startup": 5, "resume": 4, "clear": 4, "compact": 4}


def procesos(evento, valor):
    """Hooks de comando de `evento` cuyo matcher acepta `valor` (None = sin matcher)."""
    n = 0
    for grupo in HOOKS.get(evento, []):
        matcher = grupo.get("matcher")
        if matcher not in (None, "", "*") and valor is not None \
                and not re.fullmatch(matcher, valor):
            continue
        n += sum(1 for h in grupo.get("hooks", []) if h.get("type") == "command")
    return n


class PresupuestoDeProcesos(unittest.TestCase):
    def test_una_herramienta_frecuente_cuesta_como_mucho_un_proceso(self):
        for herramienta in HERRAMIENTAS_FRECUENTES:
            for evento in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
                self.assertLessEqual(procesos(evento, herramienta), 1, (evento, herramienta))

    def test_las_herramientas_raras_tienen_su_tope(self):
        for herramienta, tope in HERRAMIENTAS_RARAS.items():
            self.assertLessEqual(procesos("PreToolUse", herramienta), tope, herramienta)

    def test_cada_mensaje_cuesta_un_proceso(self):
        self.assertEqual(procesos("UserPromptSubmit", None), 1)

    def test_el_cambio_de_modelo_y_el_fin_de_turno_cuestan_uno(self):
        for evento in ("PreModelSwitch", "Stop"):
            self.assertLessEqual(procesos(evento, None), 1, evento)

    def test_el_arranque_de_sesion_no_crece(self):
        for origen, tope in POR_ARRANQUE.items():
            self.assertLessEqual(procesos("SessionStart", origen), tope, origen)

    def test_ningun_hook_usa_matcher_comodin(self):
        for evento, grupos in HOOKS.items():
            for grupo in grupos:
                self.assertNotEqual(grupo.get("matcher"), "*", evento)

    def test_ningun_hook_usa_el_lanzador_py(self):
        for evento, grupos in HOOKS.items():
            for grupo in grupos:
                for h in grupo.get("hooks", []):
                    self.assertNotIn("py -3", h.get("command", ""), evento)


if __name__ == "__main__":
    unittest.main()
