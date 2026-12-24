"""claude/hooks/memoria-maestra.py: al abrir sesión, Claude recuerda en qué quedó.

El handoff vive en la carpeta de memoria del proyecto (así viaja al repo privado):
- handoff.md: resumen escrito por Claude al cerrar (qué se hizo, qué sigue).
- handoff-auto.md: estado de git que el hook de fin escribe solo (rama, commits, cambios).
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOOK = RAIZ / "claude" / "hooks" / "memoria-maestra.py"
sys.path.insert(0, str(HOOK.parent))
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("memoria_maestra", HOOK)
mm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mm)


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd)] + list(args), capture_output=True, text=True)


class ConProyecto(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.base = self.tmp / "claude"          # imita ~/.claude
        self.proyecto = self.tmp / "mi-proyecto"
        self.proyecto.mkdir()
        self.memoria = mm.carpeta_memoria(self.proyecto, self.base)
        self.memoria.mkdir(parents=True)
        self.config = self.tmp / "config.json"   # no existe: sin memoria maestra

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def repo_git(self):
        git(self.proyecto, "init", "-q", "-b", "main")
        git(self.proyecto, "config", "user.email", "prueba@localhost")
        git(self.proyecto, "config", "user.name", "Prueba")
        (self.proyecto / "a.txt").write_text("uno\n", encoding="utf-8")
        git(self.proyecto, "add", "a.txt")
        git(self.proyecto, "commit", "-q", "-m", "feat: primer cambio")


class Resumen(ConProyecto):
    def test_sin_git_no_hay_resumen(self):
        self.assertEqual(mm.resumen_git(self.proyecto), "")

    def test_con_git_trae_rama_commits_y_cambios(self):
        self.repo_git()
        (self.proyecto / "b.txt").write_text("sin commit\n", encoding="utf-8")
        texto = mm.resumen_git(self.proyecto)
        self.assertIn("main", texto)
        self.assertIn("feat: primer cambio", texto)
        self.assertIn("b.txt", texto)


class EscribirAuto(ConProyecto):
    def test_escribe_handoff_auto_en_la_carpeta_de_memoria(self):
        self.repo_git()
        mm.escribir_handoff_auto(self.proyecto, self.base)
        destino = self.memoria / "handoff-auto.md"
        self.assertTrue(destino.exists())
        self.assertIn("feat: primer cambio", destino.read_text(encoding="utf-8"))

    def test_sin_cambios_no_reescribe_el_archivo(self):
        self.repo_git()
        mm.escribir_handoff_auto(self.proyecto, self.base)
        destino = self.memoria / "handoff-auto.md"
        antes = destino.stat().st_mtime_ns
        mm.escribir_handoff_auto(self.proyecto, self.base)
        self.assertEqual(destino.stat().st_mtime_ns, antes)

    def test_sin_git_no_crea_nada(self):
        mm.escribir_handoff_auto(self.proyecto, self.base)
        self.assertFalse((self.memoria / "handoff-auto.md").exists())


class Contexto(ConProyecto):
    def test_sin_handoff_ni_git_no_hay_contexto(self):
        self.assertEqual(mm.texto_inicio(self.proyecto, self.base), "")

    def test_incluye_el_handoff_escrito_por_claude(self):
        (self.memoria / "handoff.md").write_text("Sigue: probar el panel.\n", encoding="utf-8")
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertIn("Sigue: probar el panel.", texto)

    def test_incluye_el_estado_de_git_si_existe(self):
        self.repo_git()
        mm.escribir_handoff_auto(self.proyecto, self.base)
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertIn("feat: primer cambio", texto)

    def test_pide_a_claude_actualizar_el_handoff_al_cerrar(self):
        (self.memoria / "handoff.md").write_text("x\n", encoding="utf-8")
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertIn("handoff.md", texto)
        self.assertIn("cerrar", texto.lower())


def largo(texto):
    """Como mide Claude Code (JavaScript): un emoji cuenta dos."""
    return len(texto.encode("utf-16-le")) // 2


class Tope(ConProyecto):
    """Claude Code cambia por una vista previa de 2,000 caracteres lo que pase de 10,000."""

    def escribir(self, texto):
        (self.memoria / "handoff.md").write_text(texto, encoding="utf-8")

    def grande(self):
        medio = "".join("## bloque %d\n%s\n" % (i, "relleno 🧭 " * 40) for i in range(300))
        return "PRIMERA LÍNEA\n" + medio + "ÚLTIMA LÍNEA\n"

    def test_un_handoff_enorme_cabe_en_el_tope(self):
        self.escribir(self.grande())
        self.assertLess(largo(mm.texto_inicio(self.proyecto, self.base)), 10000)

    def test_conserva_el_principio_y_el_final(self):
        # Unos proyectos anotan lo nuevo arriba y otros abajo.
        self.escribir(self.grande())
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertIn("PRIMERA LÍNEA", texto)
        self.assertIn("ÚLTIMA LÍNEA", texto)

    def test_dice_que_lineas_faltan_y_donde_leerlas(self):
        self.escribir(self.grande())
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertRegex(texto, r"líneas \d+ a \d+")
        self.assertIn(str(self.memoria / "handoff.md"), texto)
        self.assertIn("handoff-historial.md", texto)

    def test_las_lineas_omitidas_son_las_que_faltan(self):
        lineas = ["linea-%04d %s" % (i, "x" * 60) for i in range(1, 1001)]
        self.escribir("\n".join(lineas))
        texto = mm.texto_inicio(self.proyecto, self.base)
        import re
        desde, hasta = map(int, re.search(r"líneas (\d+) a (\d+)", texto).groups())
        for i in range(1, 1001):
            self.assertEqual("linea-%04d " % i in texto, not desde <= i <= hasta, i)

    def test_una_sola_linea_enorme_tambien_cabe(self):
        self.escribir("inicio " + "x" * 50000 + " final")
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertLess(largo(texto), 10000)
        self.assertIn("inicio ", texto)

    def test_muchos_cambios_en_git_no_se_comen_el_handoff(self):
        self.escribir("Sigue: publicar el lote 4.\n")
        (self.memoria / "handoff-auto.md").write_text("?? archivo.txt\n" * 5000, encoding="utf-8")
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertLess(largo(texto), 10000)
        self.assertIn("Sigue: publicar el lote 4.", texto)

    def test_uno_corto_llega_entero_y_sin_avisos(self):
        self.escribir("Sigue: publicar el lote 4.\n")
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertNotIn("puede no caber", texto)
        self.assertNotIn("faltan las líneas", texto)


class AlCompactar(ConProyecto):
    """Las sesiones largas no se cierran: compactan. Ahí se pide actualizar el handoff."""

    def escribir(self, texto, horas=0):
        ruta = self.memoria / "handoff.md"
        ruta.write_text(texto, encoding="utf-8")
        import time
        cuando = time.time() - horas * 3600
        os.utime(str(ruta), (cuando, cuando))

    def test_si_esta_viejo_pide_actualizarlo_antes_de_seguir(self):
        self.escribir("x\n", horas=72)
        texto = mm.texto_inicio(self.proyecto, self.base, compactado=True)
        self.assertTrue(texto.startswith(mm.ACTUALIZA_YA[:40]), texto[:200])
        self.assertIn("3 días", texto)

    def test_si_esta_reciente_no_lo_pide(self):
        self.escribir("x\n", horas=1)
        texto = mm.texto_inicio(self.proyecto, self.base, compactado=True)
        self.assertNotIn(mm.ACTUALIZA_YA, texto)

    def test_si_no_existe_pide_crearlo(self):
        texto = mm.texto_inicio(self.proyecto, self.base, compactado=True)
        self.assertIn(mm.ACTUALIZA_YA, texto)

    def test_al_abrir_solo_avisa_de_que_esta_viejo(self):
        self.escribir("x\n", horas=72)
        texto = mm.texto_inicio(self.proyecto, self.base)
        self.assertNotIn(mm.ACTUALIZA_YA, texto)
        self.assertIn("3 días", texto)

    def test_la_edad_sale_de_git_y_no_de_la_copia(self):
        # Al clonar en otra máquina el archivo parece recién escrito.
        git(self.memoria, "init", "-q", "-b", "main")
        self.escribir("x\n")
        git(self.memoria, "add", "handoff.md")
        entorno = dict(os.environ, GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
        subprocess.run(["git", "-C", str(self.memoria), "-c", "user.email=p@localhost", "-c", "user.name=P",
                        "commit", "-q", "-m", "x"], env=entorno, check=True)
        self.assertGreater(mm.horas_sin_actualizar(self.memoria / "handoff.md"), 24)


class HookInicioFin(ConProyecto):
    def correr(self, modo, datos, *extra):
        entorno = dict(os.environ)
        entorno["MEMORIA_MAESTRA_CONFIG"] = str(self.config)
        entorno["CLAUDE_CONFIG_DIR"] = str(self.base)
        r = subprocess.run([sys.executable, str(HOOK), modo] + list(extra), input=json.dumps(datos).encode("utf-8"),
                           capture_output=True, timeout=60, env=entorno)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.decode("utf-8").strip()

    def test_inicio_entrega_el_handoff_al_abrir(self):
        (self.memoria / "handoff.md").write_text("Quedamos en la mascota.\n", encoding="utf-8")
        salida = self.correr("inicio", {"cwd": str(self.proyecto)})
        contexto = json.loads(salida)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Quedamos en la mascota.", contexto)

    def test_inicio_tras_compactar_cabe_y_pide_actualizar(self):
        (self.memoria / "handoff.md").write_text("dato viejo\n" * 20000, encoding="utf-8")
        salida = self.correr("inicio", {"cwd": str(self.proyecto), "source": "compact"})
        contexto = json.loads(salida)["hookSpecificOutput"]["additionalContext"]
        self.assertLess(largo(contexto), 10000)
        self.assertIn(mm.ACTUALIZA_YA, contexto)

    def test_subir_escribe_el_handoff_auto(self):
        self.repo_git()
        self.correr("subir", {}, "--cwd", str(self.proyecto), "--espera", "0")
        self.assertTrue((self.memoria / "handoff-auto.md").exists())


if __name__ == "__main__":
    unittest.main()
