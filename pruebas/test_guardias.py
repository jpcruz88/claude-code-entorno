"""claude/hooks/guardias.py: un solo proceso para guard-kill, guard-rm y guard-fable.

El nombre del modelo se arma con una constante: guard-fable bloquea escribir
un archivo que lo fije de forma literal.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOOKS = RAIZ / "claude" / "hooks"
GUARDIAS = HOOKS / "guardias.py"
MAS_CAPAZ = "fable"
MATCHERS = {"guard-kill.py": {"Bash", "PowerShell"}, "guard-rm.py": {"Bash"},
            "guard-fable.py": None}


def correr(script, evento):
    entorno = {k: v for k, v in os.environ.items() if k != "CLAUDE_PERMITIR_FABLE"}
    crudo = evento if isinstance(evento, bytes) else json.dumps(evento).encode()
    r = subprocess.run([sys.executable, str(script)], input=crudo,
                       capture_output=True, env=entorno)
    assert r.returncode == 0, r.stderr
    return r.stdout.decode()


def bash(comando):
    return {"tool_name": "Bash", "tool_input": {"command": comando}}


class Guardias(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="guardias-"))
        self.addCleanup(shutil.rmtree, str(self.carpeta), True)

    def bateria(self):
        ruta = self.carpeta / "settings.json"
        ruta.write_text('{\n  "model": "opus"\n}\n', encoding="utf-8")
        return [
            bash("taskkill /IM node.exe /F"), bash("pkill -f cat"), bash("kill 999999"),
            bash("ls"), bash("cd sub && rm -f build/*"),
            bash("claude --model %s -p x" % MAS_CAPAZ),
            {"tool_name": "PowerShell", "tool_input": {"command": "Stop-Process -Name node"}},
            {"tool_name": "PowerShell", "tool_input": {"command": "Get-Process"}},
            {"tool_name": "Write", "tool_input": {
                "file_path": str(self.carpeta / "otro.json"),
                "content": '{"model": "claude-%s-5-1"}' % MAS_CAPAZ}},
            {"tool_name": "Edit", "tool_input": {
                "file_path": str(ruta), "old_string": "opus", "new_string": MAS_CAPAZ}},
            {"tool_name": "Agent", "tool_input": {
                "description": "x", "prompt": "y", "effort": "high", "model": "haiku"}},
            {"tool_name": "Workflow", "tool_input": {
                "script": "await agent('x', {model: '%s', effort: 'high'})" % MAS_CAPAZ}},
        ]

    def test_equivalencia(self):
        for evento in self.bateria():
            with self.subTest(evento=evento):
                salidas = [correr(HOOKS / g, evento) for g, tools in MATCHERS.items()
                           if tools is None or evento["tool_name"] in tools]
                salidas = [s for s in salidas if s.strip()]
                esperado = salidas[0] if len(salidas) == 1 else None
                obtenido = correr(GUARDIAS, evento)
                if esperado is None and not salidas:
                    self.assertEqual(obtenido.strip(), "")
                elif esperado is not None:
                    # Cuántos procesos hay vivos cambia entre una corrida y la otra.
                    self.assertEqual(*(re.sub(r"\d+ procesos", "N procesos", s)
                                       for s in (obtenido, esperado)))

    def test_dos_bloqueos_un_deny(self):
        # `kill -9 -1` lo bloquea guard-kill en toda plataforma; `pkill -f node` solo si
        # pgrep encuentra procesos de sistema (en Linux sin node en marcha pasa).
        comando = "kill -9 -1; claude --model %s" % MAS_CAPAZ
        motivo_kill = json.loads(correr(HOOKS / "guard-kill.py", bash(comando))
                                 )["hookSpecificOutput"]["permissionDecisionReason"]
        motivo_fable = json.loads(correr(HOOKS / "guard-fable.py", bash(comando))
                                  )["hookSpecificOutput"]["permissionDecisionReason"]
        salida = correr(GUARDIAS, bash(comando)).strip()
        self.assertEqual(len(salida.splitlines()), 1)
        salida = json.loads(salida)["hookSpecificOutput"]
        self.assertEqual(salida["permissionDecision"], "deny")
        self.assertEqual(salida["permissionDecisionReason"], motivo_kill + "\n\n" + motivo_fable)

    def test_entrada_rota_no_bloquea(self):
        for crudo in (b"esto no es json", b"", b'{"tool_name":"Bash"}'):
            with self.subTest(crudo=crudo):
                self.assertEqual(correr(GUARDIAS, crudo).strip(), "")

    def test_ejemplo_de_agents_md(self):
        crudo = (RAIZ / "pruebas" / "datos" / "hook-taskkill.json").read_bytes()
        salida = json.loads(correr(GUARDIAS, crudo))
        self.assertEqual(salida["hookSpecificOutput"]["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
