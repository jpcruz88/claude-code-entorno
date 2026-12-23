"""Pruebas del hook aviso-modelo.py: avisa al usuario cuando la sesión gasta de más.

Se corren con:  python3 -m unittest discover -s pruebas -v
La carpeta de usuario es una carpeta temporal.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOOK = RAIZ / "claude" / "hooks" / "aviso-modelo.py"


def cargar_hook():
    spec = importlib.util.spec_from_file_location("aviso_modelo", str(HOOK))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


am = cargar_hook()


class ConCarpeta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.ajustes({"model": "sonnet"})

    def tearDown(self):
        self.tmp.cleanup()

    def ajustes(self, datos):
        (self.home / ".claude").mkdir(exist_ok=True)
        (self.home / ".claude" / "settings.json").write_text(json.dumps(datos), encoding="utf-8")

    def limites(self, five_hour):
        carpeta = self.home / ".claude" / "jev"
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "limites.json").write_text(json.dumps({
            "actualizado": time.time(),
            "five_hour": {"usado": five_hour, "reinicio": time.time() + 3600}}), encoding="utf-8")

    def transcripcion(self, *lineas):
        ruta = self.home / "t.jsonl"
        ruta.write_text("".join(json.dumps(l) + "\n" for l in lineas), encoding="utf-8")
        return str(ruta)

    def aviso(self, env=None, **entrada):
        datos = {"hook_event_name": "SessionStart", "source": "startup"}
        datos.update(entrada)
        salida = am.main(datos, self.home, env or {})
        return salida["systemMessage"] if salida else ""


class Modelo(ConCarpeta):
    def test_sonnet_no_avisa(self):
        self.assertEqual(self.aviso(model="claude-sonnet-5-5"), "")

    def test_haiku_no_avisa(self):
        self.assertEqual(self.aviso(model="claude-haiku-5-5"), "")

    def test_opus_avisa_con_el_nombre(self):
        texto = self.aviso(model="claude-opus-5-5")
        self.assertIn("Opus 5.5", texto)
        self.assertIn("/model", texto)

    def test_esfuerzo_de_los_ajustes_al_arrancar(self):
        self.ajustes({"model": "sonnet",
                      "modelSettings": {"claude-opus-5-5": {"effortLevel": "xhigh"}}})
        self.assertIn("xhigh", self.aviso(model="claude-opus-5-5"))

    def test_esfuerzo_de_la_transcripcion_al_reanudar(self):
        ruta = self.transcripcion(
            {"type": "assistant", "effort": "high",
             "message": {"model": "claude-opus-5-5", "usage": {"output_tokens": 1}}},
            {"type": "assistant", "effort": "xhigh",
             "message": {"model": "claude-opus-5-5", "usage": {"output_tokens": 1}}})
        self.assertIn("xhigh", self.aviso(model="claude-opus-5-5", source="resume",
                                          transcript_path=ruta))

    def test_sonnet_con_xhigh_avisa_del_esfuerzo(self):
        self.ajustes({"model": "sonnet",
                      "modelSettings": {"claude-sonnet-5-5": {"effortLevel": "xhigh"}}})
        self.assertIn("xhigh", self.aviso(model="claude-sonnet-5-5"))


class ModeloPorOmision(ConCarpeta):
    def test_opus_por_omision_avisa_aunque_la_sesion_sea_sonnet(self):
        self.ajustes({"model": "opus"})
        texto = self.aviso(model="claude-sonnet-5-5")
        self.assertIn("sesiones nuevas", texto)
        self.assertIn("opus", texto)

    def test_sin_settings_no_falla(self):
        (self.home / ".claude" / "settings.json").unlink()
        self.assertEqual(self.aviso(model="claude-sonnet-5-5"), "")


class Reanudar(ConCarpeta):
    def test_recache_caro_avisa_con_el_costo(self):
        texto = self.aviso(model="claude-sonnet-5-5", source="resume",
                           prompt_cache_likely_expired=True, context_tokens=400000,
                           estimated_cache_write_usd=2.5)
        self.assertIn("2.50", texto)

    def test_recache_barato_no_avisa(self):
        self.assertEqual(self.aviso(model="claude-sonnet-5-5", source="resume",
                                    prompt_cache_likely_expired=True,
                                    estimated_cache_write_usd=0.1), "")


class Exportacion(unittest.TestCase):
    def test_se_exporta(self):
        filtros = json.loads((RAIZ / "herramientas" / "filtros.json").read_text(encoding="utf-8"))
        self.assertIn("aviso-modelo.py", filtros["settings"]["hooks_permitidos"])


class ProveedorExterno(ConCarpeta):
    """Con cl-ds, cl-go o cl-or los precios de Anthropic no cuentan: no se avisa."""

    def test_deepseek_no_avisa(self):
        self.ajustes({"model": "opus"})
        env = {"ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic"}
        self.assertEqual(self.aviso(env=env, model="deepseek-flash"), "")

    def test_url_de_anthropic_si_avisa(self):
        env = {"ANTHROPIC_BASE_URL": "https://api.anthropic.com"}
        self.assertIn("Opus", self.aviso(env=env, model="claude-opus-5-5"))


class EnCadaMensaje(ConCarpeta):
    """UserPromptSubmit: avisa en las sesiones ya abiertas, sin reiniciarlas."""

    def mensaje(self, modelo="claude-opus-5-5", env=None, **entrada):
        ruta = self.transcripcion({"type": "assistant", "effort": "high",
                                   "message": {"model": modelo, "usage": {"output_tokens": 1}}})
        datos = {"hook_event_name": "UserPromptSubmit", "prompt": "hola", "transcript_path": ruta}
        datos.update(entrada)
        salida = am.main(datos, self.home, env or {})
        return salida["systemMessage"] if salida else ""

    def test_xhigh_avisa_llamativo(self):
        texto = self.mensaje(env={"CLAUDE_EFFORT": "xhigh"})
        self.assertIn("EXTRA HIGH", texto)
        self.assertIn("Opus 5.5", texto)
        self.assertIn("/effort", texto)

    def test_primer_mensaje_sin_respuestas_previas_avisa_igual(self):
        datos = {"hook_event_name": "UserPromptSubmit", "prompt": "hola",
                 "transcript_path": self.transcripcion()}
        salida = am.main(datos, self.home, {"CLAUDE_EFFORT": "xhigh"})
        self.assertIn("EXTRA HIGH", salida["systemMessage"])

    def test_transcript_enorme_se_lee_por_el_final_y_la_ventana_crece(self):
        """Hay sesiones de 200 MB: se lee el final, pero si ahí no hay respuestas
        (salidas de herramientas enormes) la ventana crece hasta encontrar una."""
        relleno = json.dumps({"type": "user", "message": {"content": "x" * 1000}}) + "\n"
        vieja = {"type": "assistant", "effort": "xhigh",
                 "message": {"model": "claude-opus-5-5", "usage": {"output_tokens": 1}}}
        reciente = dict(vieja, effort="medium", message={"model": "claude-sonnet-5-5"})
        lejos = self.home / "lejos.jsonl"
        lejos.write_text(json.dumps(vieja) + "\n" + relleno * 3000, encoding="utf-8")
        self.assertEqual(am._ultimo_de_transcripcion(str(lejos)), ("claude-opus-5-5", "xhigh"))
        cerca = self.home / "cerca.jsonl"
        cerca.write_text(json.dumps(vieja) + "\n" + relleno * 3000 + json.dumps(reciente) + "\n",
                         encoding="utf-8")
        self.assertEqual(am._ultimo_de_transcripcion(str(cerca)), ("claude-sonnet-5-5", "medium"))

    def test_una_sola_linea_gigante_al_final(self):
        gigante = json.dumps({"type": "user", "message": {"content": "y" * (3 * 1024 * 1024)}}) + "\n"
        vieja = {"type": "assistant", "effort": "xhigh", "message": {"model": "claude-opus-5-5"}}
        ruta = self.home / "gigante.jsonl"
        ruta.write_text(json.dumps(vieja) + "\n" + gigante, encoding="utf-8")
        self.assertEqual(am._ultimo_de_transcripcion(str(ruta)), ("claude-opus-5-5", "xhigh"))

    def test_esfuerzo_de_la_entrada(self):
        self.assertIn("EXTRA HIGH", self.mensaje(effort={"level": "xhigh"}))

    def test_sonnet_medium_no_avisa(self):
        self.assertEqual(self.mensaje("claude-sonnet-5-5", env={"CLAUDE_EFFORT": "medium"}), "")

    def test_opus_high_sin_dato_de_uso_no_avisa_cada_vez(self):
        self.assertEqual(self.mensaje(env={"CLAUDE_EFFORT": "high"}), "")

    def test_por_encima_del_ritmo_avisa_aunque_no_sea_xhigh(self):
        self.limites(five_hour=90)
        texto = self.mensaje("claude-sonnet-5-5", env={"CLAUDE_EFFORT": "medium"})
        self.assertIn("ritmo", texto)
        self.assertIn("haiku", texto)

    def test_subagente_no_avisa(self):
        self.assertEqual(self.mensaje(env={"CLAUDE_EFFORT": "xhigh"}, agent_id="a1"), "")

    def test_proveedor_externo_no_avisa(self):
        env = {"CLAUDE_EFFORT": "xhigh", "ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic"}
        self.assertEqual(self.mensaje("deepseek-flash", env=env), "")


class CambioDeModelo(ConCarpeta):
    """PreModelSwitch: por encima del ritmo semanal, /model pide confirmar antes de subir."""

    def cambio(self, pedido, env=None):
        datos = {"hook_event_name": "PreModelSwitch", "requested_model": pedido, "source": "command"}
        return am.main(datos, self.home, env or {})

    def test_por_encima_del_ritmo_pide_confirmar_y_no_bloquea(self):
        self.limites(five_hour=90)
        salida = self.cambio("opus")["hookSpecificOutput"]
        self.assertEqual(salida["permissionDecision"], "ask")
        self.assertIn("haiku", salida["permissionDecisionReason"])
        self.assertIn("opus", salida["permissionDecisionReason"])

    def test_deja_bajar(self):
        self.limites(five_hour=90)
        self.assertIsNone(self.cambio("haiku"))

    def test_sin_dato_de_uso_no_bloquea(self):
        self.assertIsNone(self.cambio("opus"))

    def test_con_la_variable_no_bloquea(self):
        self.limites(five_hour=90)
        self.assertIsNone(self.cambio("opus", env={"CLAUDE_SIN_TOPE": "1"}))

    def test_por_omision_no_bloquea(self):
        self.limites(five_hour=90)
        self.assertIsNone(self.cambio(None))


class Arranque(ConCarpeta):
    """--arranque: qué modelo y esfuerzo poner al lanzar claude, cl o herdr."""

    def arranque(self, *args, env=None):
        return am.arranque(list(args), self.home, env or {})

    def test_por_encima_del_ritmo_baja_a_lo_que_permite_el_tope(self):
        self.limites(five_hour=90)  # tope haiku · medium
        self.assertEqual(self.arranque("-c"), ("haiku", "medium"))

    def test_nunca_pasa_de_sonnet_medium(self):
        self.limites(five_hour=70)  # tope opus · medium
        self.assertEqual(self.arranque(), ("sonnet", "medium"))

    def test_sin_dato_de_uso_no_cambia_nada(self):
        self.assertIsNone(self.arranque("-c"))

    def test_respeta_lo_que_pide_el_usuario(self):
        self.limites(five_hour=90)
        for args in (["--model", "opus"], ["--effort=high"], ["-p", "hola"], ["mcp", "list"]):
            with self.subTest(args=args):
                self.assertIsNone(self.arranque(*args))

    def test_con_la_variable_no_cambia_nada(self):
        self.limites(five_hour=90)
        self.assertIsNone(self.arranque("-c", env={"CLAUDE_SIN_TOPE": "1"}))

    def test_por_consola_imprime_modelo_y_esfuerzo(self):
        self.limites(five_hour=90)
        r = subprocess.run([sys.executable, str(HOOK), "--arranque", "-c"], capture_output=True,
                           text=True, env={"HOME": str(self.home)}, stdin=subprocess.DEVNULL,
                           timeout=30)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "haiku medium"))
        self.assertIn("CLAUDE_SIN_TOPE", r.stderr)


class Otros(ConCarpeta):
    def test_compactar_no_avisa(self):
        self.assertEqual(self.aviso(model="claude-opus-5-5", source="compact"), "")

    def test_subagente_no_avisa(self):
        self.assertEqual(self.aviso(model="claude-opus-5-5", agent_type="Explore"), "")

    def test_por_consola_imprime_json_y_sale_con_cero(self):
        r = subprocess.run([sys.executable, str(HOOK)], capture_output=True, text=True,
                           input=json.dumps({"hook_event_name": "SessionStart",
                                             "source": "startup", "model": "claude-opus-5-5"}),
                           env={"HOME": str(self.home)})
        self.assertEqual(r.returncode, 0)
        self.assertIn("Opus", json.loads(r.stdout)["systemMessage"])

    def test_entrada_rota_sale_con_cero_y_sin_texto(self):
        r = subprocess.run([sys.executable, str(HOOK)], capture_output=True, text=True,
                           input="no es json", env={"HOME": str(self.home)})
        self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
