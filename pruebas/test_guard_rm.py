"""claude/hooks/guard-rm.py: rechaza el `rm` que haría preguntar a Claude Code aun con bypass.

Las formas que preguntan y las que pasan se midieron con Claude Code 2.1.332.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOOK = RAIZ / "claude" / "hooks" / "guard-rm.py"


def correr(comando, crudo=None, herramienta="Bash"):
    datos = crudo if crudo is not None else json.dumps(
        {"tool_name": herramienta, "tool_input": {"command": comando}})
    r = subprocess.run([sys.executable, str(HOOK)], input=datos.encode("utf-8"),
                       capture_output=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout.decode("utf-8").strip()


class GuardRm(unittest.TestCase):
    def test_rechaza_lo_que_preguntaria(self):
        for c in ('cd "/a b" && rm -f r3/*',
                  'cd /a; rm -f r3/*',
                  'cd /a && rm -f r3/* && cd /tmp && echo x',
                  'cd /a && echo a; rm -f r3/*; echo b',
                  'X=/a; cd "$X" && rm -f r3/*',
                  '(cd /a && rm -f r3/*)',
                  'pushd /a >/dev/null && rm -f r3/*; popd >/dev/null',
                  'cd /a\nrm -f r3/*\necho b',
                  'cd /a && rm -rf *',
                  'cd /a && rm -rf ./*',
                  'cd /a && sudo rm -rf r3/*',
                  'cd /a && python3 - <<\'EOF\'\nprint(1)\nEOF\nrm -f r3/*; cd /b && node x.mjs >/dev/null'):
            with self.subTest(comando=c):
                salida = json.loads(correr(c))["hookSpecificOutput"]
                self.assertEqual(salida["permissionDecision"], "deny")
                self.assertIn("ruta absoluta", salida["permissionDecisionReason"])
                self.assertIn('rm -f "/ruta/completa"/', salida["permissionDecisionReason"])

    def test_deja_pasar_lo_que_no_pregunta(self):
        for c in ('cd /a && rm -rf d',
                  'cd /a && rm -f r3/a.png; cd /tmp',
                  'rm -f r3/*',
                  'rm -f r3/*; cd /a',
                  'rm -f /a/r3/*; cd /tmp',
                  'cd /a && rm -f /a/r3/*',
                  'cd /a && rm -f "$X"/r3/*',
                  'cd /a && rm -f ~/r3/*',
                  'cd /a && rm -f r3/*.png',
                  'cd /a && find r3 -name "*.png" -delete',
                  'cd /a && ls r3/*',
                  'cd /a && git commit -m "quita rm -f r3/*"',
                  'cd /a && cat > x.sh <<EOF\nrm -f r3/*\nEOF\necho b',
                  'cd /a && git rm -f r3/*'):
            with self.subTest(comando=c):
                self.assertEqual(correr(c), "")

    def test_nunca_autoriza(self):
        self.assertNotIn("allow", HOOK.read_text(encoding="utf-8"))

    def test_entrada_rota_no_bloquea(self):
        for crudo in ("no es json", "[]", '{"tool_input": null}', ""):
            with self.subTest(crudo=crudo):
                self.assertEqual(correr("", crudo=crudo), "")

    def test_registrado_y_exportado(self):
        """guard-rm.py se copia al instalar, pero lo registra y exporta guardias.py."""
        self.assertTrue((RAIZ / "claude" / "hooks" / "guard-rm.py").is_file())
        base = json.loads((RAIZ / "claude" / "settings.base.json").read_text(encoding="utf-8"))
        hooks = [h["command"] for g in base["hooks"]["PreToolUse"] for h in g["hooks"]]
        self.assertIn("~/.claude/hooks/guardias.py", hooks)
        self.assertFalse([c for c in hooks if "guard-rm.py" in c])
        filtros = json.loads((RAIZ / "herramientas" / "filtros.json").read_text(encoding="utf-8"))
        self.assertNotIn("guard-rm.py", filtros["settings"]["hooks_permitidos"])


if __name__ == "__main__":
    unittest.main()
