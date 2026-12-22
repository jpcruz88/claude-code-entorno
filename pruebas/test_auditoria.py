"""herramientas/auditoria.py: datos sin modelo, informe sin herramientas y programación en Mac."""
import json
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import auditoria  # noqa: E402


class Auditoria(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        self.llamadas = []

    def ejecutar(self, cmd, entrada=None):
        self.llamadas.append((list(cmd), entrada))
        if cmd[0] == "claude" and "-p" in cmd:
            return 0, "# Informe\n\nTodo en orden.\n"
        if cmd[:3] == ["gh", "pr", "list"]:
            return 0, '[{"number": 7, "title": "bump"}]'
        return 1, "no existe"

    def test_los_datos_no_usan_el_modelo_y_dicen_lo_que_no_se_pudo_leer(self):
        datos = auditoria.datos(RAIZ, self.home, self.ejecutar)
        self.assertIn("bump", datos["PR abiertos"])
        self.assertTrue(datos["CI de main"].startswith("no se pudo leer"))
        self.assertFalse([c for c, _ in self.llamadas if c[0] == "claude" and "-p" in c])

    def test_poda_las_referencias_viejas_y_pide_el_estado_del_ci(self):
        auditoria.datos(RAIZ, self.home, self.ejecutar)
        cmds = [c for c, _ in self.llamadas]
        poda = ["git", "-C", str(RAIZ), "fetch", "-q", "--prune"]
        self.assertLess(cmds.index(poda), cmds.index(["git", "-C", str(RAIZ), "branch", "-a"]))
        self.assertIn("status,conclusion,displayTitle", [a for c in cmds for a in c])

    def test_avisa_de_modelos_sin_esfuerzo_y_de_familias_nuevas(self):
        claude = self.home / ".claude"
        (claude / "projects" / "-p-demo" / "s1" / "subagents").mkdir(parents=True)
        (claude / "settings.json").write_text(json.dumps(
            {"modelSettings": {"claude-opus-9-1": {"effortLevel": "medium"}}}))

        def linea(modelo):
            return json.dumps({"type": "assistant", "message": {"model": modelo}},
                              separators=(",", ":")) + "\n"

        (claude / "projects" / "-p-demo" / "s1.jsonl").write_text(
            linea("claude-opus-9-1[1m]") + linea("claude-sonnet-9-1") + linea("<synthetic>"))
        (claude / "projects" / "-p-demo" / "s1" / "subagents" / "agent-1.jsonl").write_text(
            linea("claude-nueva-1") + linea("claude-haiku-9-1"))
        self.assertEqual(auditoria.modelos(self.home, 14), {
            "sin esfuerzo en settings.json": ["claude-sonnet-9-1"],
            "de familia que el guardián no conoce": ["claude-nueva-1"]})
        self.assertIn("Modelos", " ".join(auditoria.datos(RAIZ, self.home, self.ejecutar)))

    def test_cuenta_subagentes_por_modelo_y_esfuerzo(self):
        carpeta = self.home / ".claude" / "projects" / "-p-demo" / "s1" / "subagents"
        carpeta.mkdir(parents=True)
        (carpeta / "agent-1.jsonl").write_text(json.dumps(
            {"type": "assistant", "effort": "high", "message": {"model": "claude-opus-x"}}) + "\n",
            encoding="utf-8")
        self.assertEqual(auditoria.subagentes(self.home, 14), {"-p-demo claude-opus-x high": 1})

    def test_el_informe_se_pide_sin_herramientas_y_se_guarda(self):
        ruta = auditoria.auditar(RAIZ, self.home, self.ejecutar, fecha="2026-01-15")
        self.assertEqual(ruta, self.home / ".claude" / "auditoria" / "2026-01-15.md")
        self.assertIn("Todo en orden", ruta.read_text(encoding="utf-8"))
        cmd, entrada = self.llamadas[-1]
        self.assertEqual(cmd[cmd.index("--model") + 1], "sonnet")
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", cmd)
        self.assertIn("bump", entrada)

    def test_si_el_modelo_falla_guarda_los_datos(self):
        def sin_claude(cmd, entrada=None):
            return 1, "Not logged in"
        texto = auditoria.auditar(RAIZ, self.home, sin_claude, fecha="2026-01-15").read_text(encoding="utf-8")
        self.assertIn("Not logged in", texto)
        self.assertIn("CI de main", texto)

    def test_plist_corre_el_dia_1_y_15(self):
        datos = plistlib.loads(auditoria.plist(RAIZ, self.home, "/usr/bin/python3"))
        self.assertEqual([x["Day"] for x in datos["StartCalendarInterval"]], [1, 15])
        self.assertEqual(datos["ProgramArguments"],
                         ["/usr/bin/python3", str(RAIZ / "herramientas" / "auditoria.py"), "--avisar"])
        self.assertIn("/opt/homebrew/bin", datos["EnvironmentVariables"]["PATH"])


if __name__ == "__main__":
    unittest.main()
