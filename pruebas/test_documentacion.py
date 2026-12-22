"""La documentación no se queda atrás: enlaces internos, versiones de los mods y número de hooks."""
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCUMENTOS = sorted(p for p in [*RAIZ.glob("*.md"), *(RAIZ / "docs").rglob("*.md"),
                                *(RAIZ / "mods").glob("*/*.md")] if not p.name.startswith("._"))


class Documentacion(unittest.TestCase):
    def test_los_enlaces_internos_existen(self):
        rotos = []
        for doc in DOCUMENTOS:
            texto = re.sub(r"```.*?```", "", doc.read_text(encoding="utf-8"), flags=re.S)
            for destino in re.findall(r"\]\(([^)\s]+)\)", texto):
                ruta = destino.split("#")[0]
                if ruta and "://" not in destino and not destino.startswith("mailto:") \
                        and not (doc.parent / ruta).exists():
                    rotos.append("%s → %s" % (doc.relative_to(RAIZ).as_posix(), destino))
        self.assertEqual(rotos, [])

    def test_el_readme_dice_la_version_de_cada_mod(self):
        readme = (RAIZ / "README.md").read_text(encoding="utf-8")
        for plugin in sorted((RAIZ / "mods").glob("*/.claude-plugin/plugin.json")):
            mod = json.loads(plugin.read_text(encoding="utf-8"))
            with self.subTest(mod=mod["name"]):
                self.assertIn("| `%s` | %s |" % (mod["name"], mod["version"]), readme)

    def test_el_readme_dice_cuantos_hooks_hay(self):
        hooks = [p for p in (RAIZ / "claude" / "hooks").glob("*.py") if not p.name.startswith("._")]
        self.assertIn("| **Hooks** (%d) |" % len(hooks), (RAIZ / "README.md").read_text(encoding="utf-8"))

    def test_la_version_del_repo_es_la_primera_del_changelog(self):
        version = (RAIZ / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        cambios = (RAIZ / "CHANGELOG.md").read_text(encoding="utf-8")
        primera = re.search(r"^## (.+)$", cambios, flags=re.M).group(1)
        self.assertRegex(primera, "^%s — \\d{4}-\\d{2}-\\d{2}$" % re.escape(version))


if __name__ == "__main__":
    unittest.main()
