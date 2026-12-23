"""El entorno cambió de nombre: una instalación vieja pasa al nuevo sin perder nada."""
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import migrar_nombre  # noqa: E402

VIEJO, NUEVO = "claude-code-entorno", "exoesqueleto"


class Archivos(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.repo = self.home / "copia"
        self.llamadas = []

    def tearDown(self):
        shutil.rmtree(str(self.home), ignore_errors=True)

    def escribir(self, ruta, texto):
        destino = self.home / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto, encoding="utf-8")
        return destino

    def migrar(self, simular=False):
        migrar_nombre.migrar(self.home, self.repo, simular=simular, launchctl="launchctl",
                             correr=lambda cmd: self.llamadas.append(cmd) or (0, ""),
                             informar=lambda texto: None)

    def test_mueve_la_configuracion_sin_pisar_lo_nuevo(self):
        self.escribir(".config/%s/universal-control.conf" % VIEJO, "DESTINO=a\n")
        self.escribir(".config/%s/terminal.sh" % VIEJO, "viejo\n")
        self.escribir(".config/%s/terminal.sh" % NUEVO, "nuevo\n")
        self.migrar()
        config = self.home / ".config"
        self.assertEqual((config / NUEVO / "universal-control.conf").read_text(), "DESTINO=a\n")
        self.assertEqual((config / NUEVO / "terminal.sh").read_text(), "nuevo\n")
        self.assertEqual((config / VIEJO / "terminal.sh").read_text(), "viejo\n")

    def test_la_terminal_carga_la_ruta_nueva_y_no_toca_otras_lineas(self):
        rc = self.escribir(".zshrc", '[ -f "$HOME/.config/%s/terminal.sh" ] && . "$HOME/.config/%s/terminal.sh"\n'
                                     'cd ~/%s\n' % (VIEJO, VIEJO, VIEJO))
        self.migrar()
        texto = rc.read_text(encoding="utf-8")
        self.assertEqual(texto.count(".config/%s/terminal.sh" % NUEVO), 2)
        self.assertIn("cd ~/%s\n" % VIEJO, texto)

    def test_la_tarea_programada_pasa_a_la_etiqueta_nueva(self):
        etiqueta = "dev.%s.auditoria" % VIEJO
        plist = self.home / "Library" / "LaunchAgents" / (etiqueta + ".plist")
        plist.parent.mkdir(parents=True)
        plist.write_bytes(plistlib.dumps({
            "Label": etiqueta,
            "ProgramArguments": ["python3", "/x/%s/herramientas/auditoria.py" % VIEJO, "--avisar"],
            "StartCalendarInterval": [{"Day": 1}]}))
        self.migrar()
        nuevo = plist.parent / ("dev.%s.auditoria.plist" % NUEVO)
        datos = plistlib.loads(nuevo.read_bytes())
        self.assertEqual(datos["Label"], "dev.%s.auditoria" % NUEVO)
        self.assertEqual(datos["ProgramArguments"][1], str(self.repo / "herramientas" / "auditoria.py"))
        self.assertEqual(datos["StartCalendarInterval"], [{"Day": 1}])
        self.assertFalse(plist.exists())
        ordenes = [" ".join(c[1:3]) for c in self.llamadas]
        self.assertEqual([o.split()[0] for o in ordenes], ["bootout", "bootstrap"])

    def test_simular_no_cambia_nada(self):
        viejo = self.escribir(".config/%s/terminal.sh" % VIEJO, "viejo\n")
        self.migrar(simular=True)
        self.assertTrue(viejo.exists())
        self.assertFalse((self.home / ".config" / NUEVO).exists())


# claude de mentira: tiene el marketplace viejo, un mod apagado y opciones del tablero.
CLAUDE_FALSO = """#!/bin/sh
echo "$*" >> "$HOME/llamadas-claude.txt"
case "$*" in
  "plugin list --json") echo '[{"id":"tablero@claude-code-entorno","enabled":true},{"id":"tdd-gate@claude-code-entorno","enabled":false}]' ;;
  "plugin marketplace list --json") echo '[{"name":"claude-code-entorno"}]' ;;
  *--json*) echo "[]" ;;
  "mcp get"*) exit 1 ;;
esac
exit 0
"""


@unittest.skipIf(sys.platform == "win32", "el claude de mentira es un guion sh")
class Marketplace(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home, binario = self.tmp / "home", self.tmp / "bin"
        (self.home / ".claude").mkdir(parents=True)
        binario.mkdir()
        (binario / "claude").write_text(CLAUDE_FALSO, encoding="utf-8")
        (binario / "claude").chmod(0o755)
        (self.home / ".claude" / "settings.json").write_text(json.dumps(
            {"pluginConfigs": {"tablero@" + VIEJO: {"options": {"ancho": 40}}}}), encoding="utf-8")
        env = {"HOME": str(self.home), "TMPDIR": str(self.tmp), "PYTHONIOENCODING": "utf-8",
               "PATH": os.pathsep.join([str(binario), "/usr/bin", "/bin"])}
        subprocess.run([sys.executable, str(RAIZ / "herramientas" / "instalar_comun.py"),
                        "--plataforma", "unix", "--sin-codebase-memory", "--sin-skills", "--sin-herdr",
                        "--sin-terminal", "--sin-opencode", "--sin-opencode-config", "--sin-nvim"],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env=env, timeout=180)
        self.llamadas = (self.home / "llamadas-claude.txt").read_text(encoding="utf-8").splitlines()

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def test_quita_el_marketplace_viejo_antes_de_agregar_el_nuevo(self):
        quitar = self.llamadas.index("plugin marketplace remove " + VIEJO)
        agregar = next(i for i, l in enumerate(self.llamadas)
                       if l.startswith("plugin marketplace add ") and str(RAIZ) in l)
        self.assertLess(quitar, agregar)
        self.assertIn("plugin install tablero@%s --scope user" % NUEVO, self.llamadas)

    def test_conserva_las_opciones_y_los_mods_apagados(self):
        datos = json.loads((self.home / ".claude" / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(datos["pluginConfigs"]["tablero@" + NUEVO], {"options": {"ancho": 40}})
        self.assertNotIn("tablero@" + VIEJO, datos["pluginConfigs"])
        self.assertIn("plugin disable tdd-gate@%s" % NUEVO, self.llamadas)
        self.assertNotIn("plugin disable tablero@%s" % NUEVO, self.llamadas)


if __name__ == "__main__":
    unittest.main()
