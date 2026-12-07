"""La configuración del repo es válida: JSON correcto, hooks que existen y plugins
que `claude plugin validate` acepta (si el CLI de Claude Code está instalado)."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
AJUSTES = RAIZ / "claude" / "settings.base.json"
# Hooks que instala otro programa (codebase-memory-mcp), no viven en este repo.
HOOKS_DE_OTRO_PROGRAMA = ("cbm-",)


class AjustesBase(unittest.TestCase):
    def setUp(self):
        self.ajustes = json.loads(AJUSTES.read_text(encoding="utf-8"))

    def test_claves_basicas(self):
        for clave in ("model", "statusLine", "hooks", "enabledPlugins"):
            self.assertIn(clave, self.ajustes)

    def test_hooks_apuntan_a_archivos_del_repo(self):
        for evento, grupos in self.ajustes["hooks"].items():
            for grupo in grupos:
                for hook in grupo["hooks"]:
                    comando = hook["command"]
                    buscado = re.search(r"[\w.-]+\.(?:py|sh)", comando)
                    nombre = buscado.group(0) if buscado else Path(comando).name
                    if nombre.startswith(HOOKS_DE_OTRO_PROGRAMA):
                        continue
                    with self.subTest(evento=evento, comando=comando):
                        self.assertTrue((RAIZ / "claude" / "hooks" / nombre).is_file(),
                                        "falta claude/hooks/" + nombre)

    def test_modelo_es_un_alias_conocido(self):
        self.assertIn(self.ajustes["model"], ("haiku", "sonnet", "opus"))

    def test_modelo_por_omision_es_sonnet(self):
        # Un modelo mayor por omisión gasta varias veces más en cada sesión nueva.
        self.assertEqual(self.ajustes["model"], "sonnet")

    # En cada mensaje y al abrir la sesión, aviso-modelo.py corre dentro de contexto-sesion.py
    # (un solo proceso). El cambio de modelo no pasa por ahí: PreModelSwitch lo llama directo.
    def test_avisa_del_modelo_en_cada_mensaje_y_frena_model(self):
        for evento, script in (("UserPromptSubmit", "contexto-sesion.py"),
                               ("PreModelSwitch", "aviso-modelo.py")):
            comandos = [h["command"] for g in self.ajustes["hooks"].get(evento, []) for h in g["hooks"]]
            with self.subTest(evento=evento):
                self.assertTrue(any(script in c for c in comandos))

    def test_avisa_del_modelo_al_arrancar_y_reanudar(self):
        for origen in ("startup", "resume"):
            comandos = [h["command"] for g in self.ajustes["hooks"]["SessionStart"]
                        if origen in (g.get("matcher") or "").split("|") for h in g["hooks"]]
            with self.subTest(origen=origen):
                self.assertTrue(any("contexto-sesion.py" in c for c in comandos))


@unittest.skipUnless(shutil.which("claude"), "hace falta el CLI de Claude Code")
class ValidacionDeClaude(unittest.TestCase):
    def validar(self, ruta):
        r = subprocess.run(["claude", "plugin", "validate", str(ruta)],
                           capture_output=True, text=True, timeout=120)
        salida = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, salida[-800:])
        self.assertNotRegex(salida, re.compile(r"Validation failed", re.I))

    def test_marketplace_del_repo(self):
        self.validar(RAIZ)

    def test_cada_mod(self):
        for carpeta in sorted((RAIZ / "mods").iterdir()):
            if carpeta.is_dir():
                with self.subTest(mod=carpeta.name):
                    self.validar(carpeta)


if __name__ == "__main__":
    unittest.main()
