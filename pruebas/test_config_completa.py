"""El repo maestro trae toda la configuración genérica: reglas, hooks y su registro."""
import json
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


class ConfiguracionCompleta(unittest.TestCase):
    def setUp(self):
        self.filtros = json.loads((RAIZ / "herramientas" / "filtros.json").read_text(encoding="utf-8"))
        self.base = json.loads((RAIZ / "claude" / "settings.base.json").read_text(encoding="utf-8"))

    def test_reglas_genericas_en_el_repo_y_exportadas(self):
        for regla in ("nunca-fable.md", "git.md"):
            with self.subTest(regla=regla):
                self.assertTrue((RAIZ / "claude" / "rules" / regla).is_file())
                self.assertIn(regla, self.filtros["reglas_permitidas"])

    def test_reglas_del_repo_y_lista_de_permitidas_coinciden(self):
        """Cada regla de claude/rules se exporta (está en la lista) y cada permitida existe en el repo."""
        en_repo = {f.name for f in (RAIZ / "claude" / "rules").glob("*.md")}
        self.assertEqual(en_repo, set(self.filtros["reglas_permitidas"]))

    def test_regla_mods_version_en_el_repo(self):
        regla = RAIZ / "claude" / "rules" / "mods-version.md"
        self.assertTrue(regla.is_file())
        texto = regla.read_text(encoding="utf-8")
        for paso in ("plugin.json", "CHANGELOG", "claude plugin update", "diff -rq"):
            self.assertIn(paso, texto)

    def test_hook_fable_en_el_repo_registrado_y_exportado(self):
        self.assertTrue((RAIZ / "claude" / "hooks" / "guard-fable.py").is_file())
        permitidos = self.filtros["settings"]["hooks_permitidos"]
        self.assertIn("guardias.py", permitidos)
        self.assertNotIn("guard-fable.py", permitidos)
        comandos = [h["command"] for g in self.base["hooks"]["PreToolUse"] for h in g["hooks"]]
        self.assertIn("~/.claude/hooks/guardias.py", comandos)

    def test_reintento_es_un_mod(self):
        for evento in ("PostToolUse", "PostToolUseFailure"):
            with self.subTest(evento=evento):
                self.assertNotIn(evento, self.base["hooks"])
        self.assertTrue((RAIZ / "mods" / "jev-reintento" / ".claude-plugin" / "plugin.json").is_file())
        for archivo in ("jev-reintento.py", "jev_cliente.py"):
            with self.subTest(archivo=archivo):
                self.assertTrue((RAIZ / "claude" / "hooks" / archivo).is_file())
        self.assertNotIn("jev-reintento.py", self.filtros["settings"]["hooks_permitidos"])

    def test_al_dia_en_el_repo_registrado_y_exportado(self):
        self.assertTrue((RAIZ / "claude" / "hooks" / "al-dia.py").is_file())
        self.assertTrue((RAIZ / "claude" / "hooks" / "al_dia.py").is_file())
        self.assertIn("al-dia.py", self.filtros["settings"]["hooks_permitidos"])
        grupos = [g for g in self.base["hooks"]["SessionStart"] if g.get("matcher") == "startup"]
        comandos = [(h["command"], h.get("timeout")) for g in grupos for h in g["hooks"]]
        self.assertIn(("python3 ~/.claude/hooks/al-dia.py", 5), comandos)
        self.assertIn(("~/.claude/hooks/cbm-session-reminder", None), comandos)

    def test_memoria_maestra_inicio_y_fin(self):
        eventos = {e: [h["command"] for g in self.base["hooks"][e] for h in g["hooks"]]
                   for e in ("SessionStart", "Stop")}
        self.assertIn("python3 ~/.claude/hooks/memoria-maestra.py inicio", eventos["SessionStart"])
        self.assertIn("python3 ~/.claude/hooks/memoria-maestra.py fin", eventos["Stop"])
        self.assertIn("memoria-maestra.py", self.filtros["settings"]["hooks_permitidos"])

    def test_reglas_de_git_piden_commit_y_push(self):
        texto = (RAIZ / "claude" / "rules" / "git.md").read_text(encoding="utf-8")
        self.assertIn("commit", texto)
        self.assertIn("push", texto)
        self.assertIn("Co-Authored-By", texto)

    def test_regla_de_git_no_fija_el_modelo_de_la_linea_co_authored(self):
        """La línea lleva el modelo que escribió el cambio, no uno fijo."""
        texto = (RAIZ / "claude" / "rules" / "git.md").read_text(encoding="utf-8")
        self.assertNotIn("Haiku 5.5", texto)
        self.assertIn("Co-Authored-By: Claude <modelo y versión> <noreply@anthropic.com>", texto)
        self.assertIn("realmente", texto)


    def test_regla_de_git_deja_solo_main(self):
        """Regla de oro: al terminar, la rama se fusiona a main y se borra."""
        texto = (RAIZ / "claude" / "rules" / "git.md").read_text(encoding="utf-8")
        self.assertIn("Regla de oro", texto)
        self.assertIn("gh pr merge", texto)
        self.assertIn("--delete-branch", texto)
        self.assertIn("git fetch --prune", texto)


    def test_regla_no_cerrar_el_turno_mientras_se_espera(self):
        """Herdr avisa «terminó» en cuanto el turno acaba: no se cierra con trabajo pendiente."""
        texto = (RAIZ / "claude" / "rules" / "avisos.md").read_text(encoding="utf-8")
        self.assertIn("primer plano", texto)
        self.assertIn("te aviso", texto)
        self.assertIn("avisos.md", self.filtros["reglas_permitidas"])

    def test_regla_sugiere_comandos_en_su_momento(self):
        """El usuario olvida que los comandos existen: la regla dice cuándo sugerir cada uno."""
        texto = (RAIZ / "claude" / "rules" / "sugerir-comandos.md").read_text(encoding="utf-8")
        for comando in ("/code-review", "/simplify", "/compact", "/init", "/fewer-permission-prompts", "/loop"):
            self.assertIn(comando, texto)
        self.assertIn("sugerir-comandos.md", self.filtros["reglas_permitidas"])

    def test_regla_subagentes_rapidos(self):
        """Medido en la sesión de informes: 354 subagentes en serie, con doble revisión por tarea
        y Sonnet high, dejaban la sesión principal esperando horas. La regla lo evita."""
        texto = (RAIZ / "claude" / "rules" / "subagentes-rapidos.md").read_text(encoding="utf-8")
        for frase in ("una sola revisión", "lote", "sonnet", "medium", "en paralelo"):
            self.assertIn(frase, texto)
        self.assertIn("subagentes-rapidos.md", self.filtros["reglas_permitidas"])

    def test_herdr_espera_antes_de_avisar(self):
        """Un aviso solo si el agente sigue terminado o bloqueado 30 s después."""
        import tomllib
        config = tomllib.loads((RAIZ / "herdr" / "config.toml").read_text(encoding="utf-8"))
        self.assertGreaterEqual(config["ui"]["toast"]["delay_seconds"], 30)

    def test_herdr_no_da_sus_avisos_confusos(self):
        """En Mac avisa herdr/avisos.py: herdr no nombra la máquina ni siempre la pestaña."""
        import tomllib
        config = tomllib.loads((RAIZ / "herdr" / "config.toml").read_text(encoding="utf-8"))
        self.assertEqual(config["ui"]["toast"]["delivery"], "off")


class TestSkillsQueLlamanAOtras(unittest.TestCase):
    """Algunas skills solo mandan llamar a otra: sin ella fallan con «Unknown skill»."""

    DEPENDENCIAS = {
        "grill-me": ["grilling"],
        "improve-codebase-architecture": ["codebase-design", "domain-modeling", "grilling"],
    }

    def test_la_lista_trae_las_skills_que_llaman(self):
        lista = json.loads((RAIZ / "skills" / "lista.json").read_text(encoding="utf-8"))
        nombres = {s["nombre"] for s in lista["skills"]}
        for skill, pide in self.DEPENDENCIAS.items():
            if skill in nombres:
                self.assertEqual(sorted(set(pide) - nombres), [], f"{skill} no puede correr")


if __name__ == "__main__":
    unittest.main()
