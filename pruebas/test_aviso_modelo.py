"""Pruebas del hook aviso-modelo.py: avisa al usuario cuando la sesión gasta de más.

Se corren con:  python3 -m unittest discover -s pruebas -v
La carpeta de usuario es una carpeta temporal.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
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
