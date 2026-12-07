"""claude/hooks/contexto-sesion.py: un solo proceso por mensaje para caveman, el aviso de
modelo y (si está encendido) el modo sombra de Jev.

En Windows cada proceso nuevo cuesta cerca de 1 s por los antivirus; antes eran tres
procesos de Python en cada mensaje.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "claude" / "hooks" / "contexto-sesion.py"


def cargar():
    spec = importlib.util.spec_from_file_location("contexto_sesion", str(SCRIPT))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class ContextoSesion(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="contexto-"))
        self.addCleanup(shutil.rmtree, str(self.home), True)
        self.m = cargar()
        self.lanzados = []
        self.m.lanzar_jev = lambda crudo: self.lanzados.append(crudo)

    def prompt(self, **extra):
        e = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "hola",
             "transcript_path": str(self.home / "no-existe.jsonl")}
        e.update(extra)
        return e

    def test_une_caveman_y_aviso_en_una_salida(self):
        salida = self.m.revisar(self.prompt(effort={"level": "xhigh"}), self.home, {})
        self.assertIn("caveman", salida["hookSpecificOutput"]["additionalContext"].lower())
        self.assertEqual(salida["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("EXTRA HIGH", salida["systemMessage"])

    def test_sin_aviso_solo_sale_caveman(self):
        salida = self.m.revisar(self.prompt(), self.home, {})
        self.assertNotIn("systemMessage", salida)
        self.assertIn("hookSpecificOutput", salida)

    def test_un_modulo_que_falla_no_frena_al_otro(self):
        def roto(*a, **k):
            raise RuntimeError("boom")
        self.m.AVISO.main = roto
        salida = self.m.revisar(self.prompt(), self.home, {})
        self.assertIn("hookSpecificOutput", salida)

    def test_jev_apagado_no_lanza_proceso(self):
        self.m.revisar(self.prompt(), self.home, {})
        self.assertEqual(self.lanzados, [])

    def test_jev_en_sombra_se_lanza_en_segundo_plano(self):
        carpeta = self.home / ".claude" / "jev"
        carpeta.mkdir(parents=True)
        (carpeta / "config.json").write_text(json.dumps({"sesion": "sombra"}))
        self.m.revisar(self.prompt(), self.home, {})
        self.assertEqual(len(self.lanzados), 1)

    def test_jev_no_se_lanza_en_session_start(self):
        carpeta = self.home / ".claude" / "jev"
        carpeta.mkdir(parents=True)
        (carpeta / "config.json").write_text(json.dumps({"sesion": "sombra"}))
        self.m.revisar({"hook_event_name": "SessionStart", "source": "startup",
                        "session_id": "s2", "model": "claude-sonnet-5-5"}, self.home, {})
        self.assertEqual(self.lanzados, [])

    def test_session_start_trae_el_texto_de_caveman(self):
        salida = self.m.revisar({"hook_event_name": "SessionStart", "source": "startup",
                                 "session_id": "s3", "model": "claude-sonnet-5-5"},
                                self.home, {})
        self.assertEqual(salida["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("caveman", salida["hookSpecificOutput"]["additionalContext"].lower())

    def test_session_start_avisa_de_un_modelo_caro(self):
        salida = self.m.revisar({"hook_event_name": "SessionStart", "source": "startup",
                                 "session_id": "s4", "model": "claude-opus-5-5"},
                                self.home, {})
        self.assertIn("Opus", salida["systemMessage"])

    def test_como_script_imprime_un_solo_json_y_sale_con_cero(self):
        entorno = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        entorno["HOME"] = entorno["USERPROFILE"] = str(self.home)
        r = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(self.prompt()).encode(),
                           capture_output=True, env=entorno)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("hookSpecificOutput", json.loads(r.stdout))

    def test_la_salida_es_ascii_puro(self):
        # En Windows stdout usa la página de códigos del sistema (cp1252), no UTF-8: una «ñ»
        # suelta rompe la lectura del JSON. Con escapes \\u la salida vale en cualquier codificación.
        entorno = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        entorno["HOME"] = entorno["USERPROFILE"] = str(self.home)
        r = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(self.prompt()).encode(),
                           capture_output=True, env=entorno)
        r.stdout.decode("ascii")

    def test_entrada_invalida_sale_con_cero_y_sin_texto(self):
        r = subprocess.run([sys.executable, str(SCRIPT)], input=b"no es json",
                           capture_output=True)
        self.assertEqual((r.returncode, r.stdout), (0, b""))


if __name__ == "__main__":
    unittest.main()
