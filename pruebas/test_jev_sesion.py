"""claude/hooks/jev-sesion.py: modo sombra de Jev para la sesión principal.

Nunca tocan la red real: servidor falso en 127.0.0.1, HOME temporal y JEV_URL.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_jev_reintento import CLAVE, ServidorJev, respuesta  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
HOOK = RAIZ / "claude" / "hooks" / "jev-sesion.py"


class JevSesion(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="jev-sesion-")
        self.addCleanup(shutil.rmtree, self.home, True)
        self.jev = Path(self.home, ".claude", "jev")
        self.jev.mkdir(parents=True)
        self.activar({"sesion": "sombra"})
        self.servidor = ServidorJev({
            "modelo": (200, respuesta("modelo", "haiku", 0.91)),
            "esfuerzo": (200, respuesta("esfuerzo", "low", 0.6)),
        })
        self.addCleanup(self.servidor.cerrar)

    def activar(self, config):
        (self.jev / "config.json").write_text(json.dumps(config), encoding="utf-8")

    def transcripcion(self, *lineas):
        ruta = Path(self.home, "t.jsonl")
        ruta.write_text("".join(json.dumps(l) + "\n" for l in lineas), encoding="utf-8")
        return str(ruta)

    def correr(self, prompt, transcripcion="", crudo=None, clave=CLAVE):
        entrada = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": prompt,
                   "transcript_path": transcripcion}
        entorno = {k: v for k, v in os.environ.items()
                   if k not in ("OPENROUTER_API_KEY", "JEV_URL", "HOME", "USERPROFILE")}
        entorno.update(HOME=self.home, USERPROFILE=self.home, JEV_URL=self.servidor.url)
        if clave:
            entorno["OPENROUTER_API_KEY"] = clave
        datos = json.dumps(entrada) if crudo is None else crudo
        r = subprocess.run([sys.executable, str(HOOK)], input=datos.encode("utf-8"),
                           capture_output=True, timeout=30, env=entorno)
        self.assertEqual((r.returncode, r.stdout), (0, b""), r.stderr)

    def registro(self):
        ruta = self.jev / "decisiones.jsonl"
        return [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()] if ruta.exists() else []

    def encargo(self):
        return self.servidor.peticiones[0]["state"]["encargo"]

    def test_anota_la_decision_y_no_imprime_nada(self):
        self.correr("cambia el título")
        self.assertEqual(len(self.registro()), 1)
        linea = self.registro()[0]
        self.assertEqual((linea["tipo"], linea["session_id"]), ("sesion", "s1"))
        self.assertEqual((linea["modelo"], linea["confianza_modelo"]), ("haiku", 0.91))
        self.assertEqual((linea["esfuerzo"], linea["confianza_esfuerzo"]), ("low", 0.6))
        self.assertIs(linea["aplicada"], False)
        self.assertIsNone(linea["modelo_actual"])
        self.assertNotIn("título", json.dumps(linea, ensure_ascii=False))

    def test_apagado_por_omision(self):
        for config in ({}, {"sesion": False}, {"sesion": True}):
            with self.subTest(config=config):
                self.activar(config)
                self.correr("hola")
                self.assertEqual((self.servidor.peticiones, self.registro()), ([], []))

    def test_sin_clave_no_hace_nada(self):
        self.correr("hola", clave=None)
        self.assertEqual((self.servidor.peticiones, self.registro()), ([], []))

    def test_solo_ofrece_tres_modelos(self):
        self.correr("hola")
        preguntas = [p["questions"] for p in self.servidor.peticiones]
        modelo = next(q["modelo"] for q in preguntas if "modelo" in q)
        self.assertEqual(sorted(modelo["criteria"]), ["haiku", "opus", "sonnet"])

    def test_lleva_los_mensajes_anteriores_el_modelo_y_el_contexto(self):
        t = self.transcripcion(
            *[{"type": "user", "message": {"content": "mensaje %d" % i}} for i in range(5)],
            {"type": "assistant", "effort": "xhigh", "message": {
                "model": "claude-opus-5-5", "content": [{"type": "text", "text": "respuesta privada"}],
                "usage": {"input_tokens": 1, "cache_read_input_tokens": 20,
                          "cache_creation_input_tokens": 300, "output_tokens": 4000}}},
            {"type": "assistant", "isSidechain": True,
             "message": {"model": "claude-haiku-5-5", "usage": {"input_tokens": 9}}},
            {"type": "assistant", "message": {"model": "<synthetic>", "usage": {"input_tokens": 0}}},
            {"type": "user", "message": {"content": "continúa"}})
        self.correr("continúa", t)
        self.assertNotIn("mensaje 1", self.encargo())
        self.assertIn("mensaje 2", self.encargo())
        self.assertIn("mensaje 4", self.encargo())
        self.assertEqual(self.encargo().count("continúa"), 1)
        self.assertNotIn("respuesta privada", self.encargo())
        linea = self.registro()[0]
        self.assertEqual((linea["modelo_actual"], linea["esfuerzo_actual"], linea["contexto"]),
                         ("claude-opus-5-5", "xhigh", 321))

    def test_no_manda_lo_pegado_ni_claves(self):
        claves = ["sk-ant-" + "a1B2" * 8, "sk-or-v1-" + "0af3" * 12, "ghp_" + "Ab1" * 12,
                  "AKIA" + "ABCD1234EFGH5678", "f0" * 24]
        self.correr("revisa <pasted_content id=\"1\">datos del cliente</pasted_content id=\"1\"> con "
                    + " ".join(claves) + " y contraseña: hunter2")
        for texto in claves + ["datos del cliente", "hunter2"]:
            self.assertNotIn(texto, self.encargo())
        self.assertIn("revisa", self.encargo())

    def test_un_pegado_sin_cierre_tampoco_sale(self):
        self.correr("revisa <pasted_content id=\"1\"> datos del cliente")
        self.assertNotIn("datos del cliente", self.encargo())

    def test_ignora_comandos_y_lo_que_no_escribio_el_usuario(self):
        for prompt in ("/model opus", "<task-notification>x</task-notification>", "  ", None):
            with self.subTest(prompt=prompt):
                self.correr(prompt)
        self.assertEqual((self.servidor.peticiones, self.registro()), ([], []))

    def test_si_jev_falla_anota_sin_respuesta(self):
        self.servidor.respuestas = {"modelo": (500, {}), "esfuerzo": (500, {})}
        self.correr("hola")
        self.assertIsNone(self.registro()[0]["modelo"])

    def test_entrada_rota(self):
        self.correr("", crudo="no es json")
        self.assertEqual(self.registro(), [])


class Registrado(unittest.TestCase):
    def test_en_segundo_plano_y_exportado(self):
        base = json.loads((RAIZ / "claude" / "settings.base.json").read_text(encoding="utf-8"))
        hooks = [h["command"] for g in base["hooks"]["UserPromptSubmit"] for h in g["hooks"]]
        # Lo lanza contexto-sesion.py en segundo plano, y solo si está encendido.
        self.assertEqual(hooks, ["python3 ~/.claude/hooks/contexto-sesion.py"])
        filtros = json.loads((RAIZ / "herramientas" / "filtros.json").read_text(encoding="utf-8"))
        self.assertIn("jev-sesion.py", filtros["settings"]["hooks_permitidos"])


if __name__ == "__main__":
    unittest.main()
