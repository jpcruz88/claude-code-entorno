"""Pruebas de claude/statusline.sh: le da JSON como el que manda Claude Code.

Necesitan bash y jq (en Windows, el bash de Git for Windows). Si faltan, se omiten.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "claude" / "statusline.sh"
EJEMPLO = RAIZ / "pruebas" / "datos" / "statusline-ejemplo.json"


def buscar_bash():
    """El bash con el que se corre el script.

    En Windows, el de Git for Windows (el que usa Claude Code): el primer `bash` del
    PATH suele ser el lanzador de WSL (C:\\Windows\\System32\\bash.exe), que no entiende
    rutas de Windows.
    """
    if os.name != "nt":
        return shutil.which("bash")
    raices = []
    git = shutil.which("git")
    if git:
        raices += list(Path(git).parents)[1:3]  # …\Git\cmd\git.exe o …\Git\mingw64\bin\git.exe
    raices += [Path(os.environ[v], "Git") for v in ("ProgramW6432", "ProgramFiles")
               if os.environ.get(v)]
    for raiz in raices:
        bash = raiz / "bin" / "bash.exe"
        if bash.is_file():
            return str(bash)
    return None


BASH = buscar_bash()
ANSI = re.compile(r"\x1b\[[0-9;]*m")
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]  # time.gmtime: lunes = 0


def correr(datos, home=None, **entorno):
    """Corre la statusline. HOME apunta a una carpeta temporal para no tocar ~/.claude."""
    propio = None
    try:
        if home is None:
            propio = tempfile.TemporaryDirectory()
            home = propio.name
        env = dict(os.environ, TZ="UTC", HOME=str(home))
        env.update(entorno)  # entorno_sin_jq() trae su propio HOME
        entrada = datos if isinstance(datos, str) else json.dumps(datos)
        r = subprocess.run([BASH, str(SCRIPT)], input=entrada.encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=30)
    finally:
        if propio:
            propio.cleanup()
    return r.returncode, ANSI.sub("", r.stdout.decode("utf-8"))


@contextlib.contextmanager
def entorno_sin_jq():
    """Variables para correr el script sin jq en el PATH, pero con cat y tr.

    LOCALAPPDATA y HOME apuntan a carpetas vacías: ahí busca el script el jq de
    winget y ahí está el ~/bin que el bash de Git agrega al PATH.
    """
    with tempfile.TemporaryDirectory() as tmp:
        if os.name == "nt":
            # El bash.exe de Git antepone sus carpetas al PATH (/usr/bin trae cat y tr,
            # no jq), y en Windows los enlaces simbólicos piden permisos especiales.
            path = str(Path(BASH).parents[1] / "usr" / "bin")
        else:
            bin_ = Path(tmp, "bin")
            bin_.mkdir()
            for prog in ("cat", "tr"):
                os.symlink(shutil.which(prog), str(bin_ / prog))
            path = str(bin_)
        local = Path(tmp, "local")
        local.mkdir()
        yield {"PATH": path, "LOCALAPPDATA": str(local), "HOME": tmp}


@unittest.skipUnless(BASH and shutil.which("jq"), "hace falta bash y jq")
class GuardaUso(unittest.TestCase):
    """La statusline escribe ~/.claude/jev/limites.json con el uso de la cuenta."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.archivo = self.home / ".claude" / "jev" / "limites.json"

    def ejemplo(self):
        return json.loads(EJEMPLO.read_text(encoding="utf-8"))

    def test_escribe_el_uso(self):
        antes = int(time.time())
        codigo, salida = correr(self.ejemplo(), home=self.home)
        self.assertEqual(codigo, 0)
        datos = json.loads(self.archivo.read_text(encoding="utf-8"))
        self.assertEqual(sorted(datos), ["actualizado", "five_hour", "seven_day", "visto"])
        self.assertGreaterEqual(datos["actualizado"], antes)
        self.assertLessEqual(datos["actualizado"], int(time.time()))
        self.assertEqual(datos["five_hour"], {"usado": 23.5, "reinicio": 1738425600})
        self.assertEqual(datos["seven_day"], {"usado": 41.2, "reinicio": 1738857600})
        self.assertEqual(oct(self.archivo.parent.stat().st_mode & 0o777), "0o700")

    def test_reinicio_en_iso_se_guarda_como_epoch(self):
        datos = self.ejemplo()
        datos["rate_limits"]["five_hour"]["resets_at"] = "2025-02-01T16:00:00.123Z"
        correr(datos, home=self.home)
        escrito = json.loads(self.archivo.read_text(encoding="utf-8"))
        self.assertEqual(escrito["five_hour"]["reinicio"], 1738425600)
        self.assertIsInstance(escrito["five_hour"]["reinicio"], int)

    def _escribir(self, usado, reinicio, ventana="seven_day", sesion="a"):
        datos = self.ejemplo()
        datos["session_id"] = sesion
        datos["rate_limits"][ventana] = {"used_percentage": usado, "resets_at": reinicio}
        correr(datos, home=self.home)
        return json.loads(self.archivo.read_text(encoding="utf-8"))

    def test_sesion_inactiva_con_mismo_reinicio_conserva_el_uso_mayor(self):
        self._escribir(80, 1738857600)
        escrito = self._escribir(30, 1738857600, sesion="inactiva")
        self.assertEqual(escrito["seven_day"], {"usado": 80, "reinicio": 1738857600})

    def test_reinicio_de_cupo_con_la_misma_fecha_baja_el_uso(self):
        # Anthropic puede poner el uso a cero sin mover la fecha de reinicio.
        self._escribir(90, 1738857600)
        escrito = self._escribir(4, 1738857600)
        self.assertEqual(escrito["seven_day"], {"usado": 4, "reinicio": 1738857600})

    def test_una_sesion_que_repite_su_dato_viejo_no_deshace_la_bajada(self):
        self._escribir(90, 1738857600)
        self._escribir(90, 1738857600, sesion="b")
        self._escribir(4, 1738857600)
        escrito = self._escribir(90, 1738857600, sesion="b")
        self.assertEqual(escrito["seven_day"]["usado"], 4)

    def test_mismo_reinicio_con_tolerancia_de_60_s_conserva_el_mayor(self):
        self._escribir(80, 1738857600)
        escrito = self._escribir(30, 1738857640, sesion="inactiva")
        self.assertEqual(escrito["seven_day"]["usado"], 80)

    def test_mismo_reinicio_con_uso_mayor_sube(self):
        self._escribir(30, 1738857600)
        escrito = self._escribir(55, 1738857600)
        self.assertEqual(escrito["seven_day"]["usado"], 55)

    def test_reinicio_posterior_gana_el_nuevo(self):
        self._escribir(80, 1738857600)
        escrito = self._escribir(5, 1738857600 + 7 * 86400)
        self.assertEqual(escrito["seven_day"], {"usado": 5, "reinicio": 1738857600 + 7 * 86400})

    def test_reinicio_anterior_no_pisa_la_ventana_actual(self):
        self._escribir(5, 1738857600 + 7 * 86400)
        escrito = self._escribir(80, 1738857600)
        self.assertEqual(escrito["seven_day"], {"usado": 5, "reinicio": 1738857600 + 7 * 86400})

    def test_actualizado_es_el_ahora_al_fusionar(self):
        self._escribir(80, 1738857600)
        antes = int(time.time())
        escrito = self._escribir(30, 1738857600, sesion="inactiva")
        self.assertGreaterEqual(escrito["actualizado"], antes)

    def test_cada_ventana_se_fusiona_por_separado(self):
        self._escribir(80, 1738857600)
        escrito = self._escribir(60, 1738425600, ventana="five_hour", sesion="otra")
        # el ejemplo trae la semana en 41.2 con el mismo reinicio: gana el 80 guardado
        self.assertEqual(escrito["seven_day"]["usado"], 80)
        self.assertEqual(escrito["five_hour"]["usado"], 60)

    def test_archivo_previo_roto_escribe_el_nuevo(self):
        self.archivo.parent.mkdir(parents=True)
        self.archivo.write_text('{"actualizado": ', encoding="utf-8")
        escrito = self._escribir(30, 1738857600)
        self.assertEqual(escrito["seven_day"], {"usado": 30, "reinicio": 1738857600})

    def _leer(self):
        sys.path.insert(0, str(RAIZ / "claude" / "hooks"))
        try:
            import jev_limites
        finally:
            sys.path.pop(0)
        return jev_limites.leer_limites(str(self.home), time.time())

    def test_solo_five_hour_valida(self):
        datos = self.ejemplo()
        del datos["rate_limits"]["seven_day"]
        correr(datos, home=self.home)
        escrito = json.loads(self.archivo.read_text(encoding="utf-8"))
        self.assertEqual(sorted(escrito), ["actualizado", "five_hour", "visto"])
        self.assertEqual(escrito["five_hour"], {"usado": 23.5, "reinicio": 1738425600})
        self.assertIsNotNone(self._leer())

    def test_seven_day_sin_resets_at(self):
        datos = self.ejemplo()
        del datos["rate_limits"]["seven_day"]["resets_at"]
        correr(datos, home=self.home)
        escrito = json.loads(self.archivo.read_text(encoding="utf-8"))
        self.assertEqual(sorted(escrito), ["actualizado", "five_hour", "visto"])
        self.assertIsNotNone(self._leer())

    def test_ninguna_ventana_valida_no_escribe(self):
        datos = self.ejemplo()
        datos["rate_limits"] = {"five_hour": {"used_percentage": 5}, "seven_day": {}}
        correr(datos, home=self.home)
        self.assertFalse(self.archivo.exists())

    def test_reinicio_iso_con_offset(self):
        datos = self.ejemplo()
        datos["rate_limits"]["five_hour"]["resets_at"] = "2026-11-07T06:00:00+01:00"
        datos["rate_limits"]["seven_day"]["resets_at"] = "2026-11-07T06:00:00.5-06:00"
        codigo, _ = correr(datos, home=self.home)
        self.assertEqual(codigo, 0)
        escrito = json.loads(self.archivo.read_text(encoding="utf-8"))
        self.assertEqual(escrito["five_hour"]["reinicio"], 1794027600)  # 05:00 UTC
        self.assertEqual(escrito["seven_day"]["reinicio"], 1794052800)  # 12:00 UTC

    def test_sin_rate_limits_no_escribe_y_salida_igual(self):
        datos = self.ejemplo()
        con = correr(datos, home=self.home)[1]
        shutil.rmtree(self.archivo.parent, ignore_errors=True)
        del datos["rate_limits"]
        codigo, salida = correr(datos, home=self.home)
        self.assertEqual(codigo, 0)
        self.assertFalse(self.archivo.exists())
        self.assertIn("Opus", salida)
        self.assertNotIn("sesión", salida)
        self.assertIn("sesión 24%", con)

    def test_carpeta_no_escribible_dibuja_igual(self):
        (self.home / ".claude").write_text("soy un archivo", encoding="utf-8")
        codigo, salida = correr(self.ejemplo(), home=self.home)
        self.assertEqual(codigo, 0)
        self.assertIn("sesión 24%", salida)
        self.assertFalse(self.archivo.exists())

    def test_cinco_en_paralelo_dejan_json_valido(self):
        procesos = []
        for i in range(5):
            datos = self.ejemplo()
            datos["rate_limits"]["five_hour"]["used_percentage"] = 10 + i
            env = dict(os.environ, TZ="UTC", HOME=str(self.home))
            p = subprocess.Popen([BASH, str(SCRIPT)], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
            p.stdin.write(json.dumps(datos).encode("utf-8"))
            p.stdin.close()
            procesos.append(p)
        for p in procesos:
            p.wait(timeout=30)
            p.stdout.close()
            p.stderr.close()
        datos = json.loads(self.archivo.read_text(encoding="utf-8"))
        self.assertIn(datos["five_hour"]["usado"], [10, 11, 12, 13, 14])
        sobras = [f.name for f in self.archivo.parent.iterdir() if f.name != "limites.json"]
        self.assertEqual(sobras, [])

    def test_leer_limites_acepta_lo_escrito(self):
        sys.path.insert(0, str(RAIZ / "claude" / "hooks"))
        try:
            import jev_limites
        finally:
            sys.path.pop(0)
        correr(self.ejemplo(), home=self.home)
        ahora = time.time()
        datos = jev_limites.leer_limites(str(self.home), ahora)
        self.assertIsNotNone(datos)
        self.assertEqual(datos["seven_day"]["usado"], 41.2)
        self.assertEqual(datos["five_hour"]["reinicio"], 1738425600)


@unittest.skipUnless(BASH and shutil.which("jq"), "hace falta bash y jq")
class Statusline(unittest.TestCase):
    def ejemplo(self):
        return json.loads(EJEMPLO.read_text(encoding="utf-8"))

    def test_ejemplo_completo(self):
        datos = self.ejemplo()
        ahora = int(time.time())
        semanal = ahora + 3 * 86400 + 4 * 3600 + 120
        datos["rate_limits"]["five_hour"]["resets_at"] = ahora + 2 * 3600 + 13 * 60 + 30
        datos["rate_limits"]["seven_day"]["resets_at"] = semanal
        codigo, salida = correr(datos)
        self.assertEqual(codigo, 0)
        t = time.gmtime(semanal)
        dia = "%s %02d:%02d" % (DIAS[t.tm_wday], t.tm_hour, t.tm_min)
        for esperado in ["Opus", "«mi-sesion»", "📁 demo", "🌿 mi-rama", "🤖 revisor",
                         "eff xhigh", "thinking on", "ctx 8%", "cache 91%", "$0.01",
                         "+156 −23", "⏱ 1h15m", "sesión 24% ↻ 2h13m",
                         "semana 41%% ↻ 3d4h (%s)" % dia, "🕐 "]:
            self.assertIn(esperado, salida)

    def test_fechas_pasadas(self):
        codigo, salida = correr(self.ejemplo())
        self.assertEqual(codigo, 0)
        self.assertIn("↻ ya", salida)

    def test_json_minimo(self):
        codigo, salida = correr("{}")
        self.assertEqual(codigo, 0)
        self.assertTrue(salida.startswith("? · ctx –"), salida)

    def test_ruta_de_windows_y_cache_fria(self):
        datos = {"cwd": "C:\\proyectos\\demo-win", "model": {"display_name": "Sonnet"},
                 "prompt_cache": {"warm": False}, "context_window": {"used_percentage": 91.6}}
        codigo, salida = correr(datos)
        self.assertEqual(codigo, 0)
        for esperado in ["📁 demo-win", "ctx 92%", "cache ❄"]:
            self.assertIn(esperado, salida)

    def test_no_depende_del_idioma(self):
        """Con un idioma que usa coma decimal, los números siguen saliendo bien."""
        datos = {"context_window": {"used_percentage": 45.5}, "cost": {"total_cost_usd": 1.5}}
        for idioma in ("de_DE.UTF-8", "es_MX.UTF-8", "C"):
            codigo, salida = correr(datos, LC_ALL=idioma)
            self.assertEqual(codigo, 0)
            self.assertIn("ctx 46%", salida)
            self.assertIn("$1.50", salida)

    def test_json_roto(self):
        codigo, salida = correr("esto no es json")
        self.assertEqual(codigo, 0)
        self.assertIn("no pude leer", salida)

    def test_perfil_aws(self):
        codigo, salida = correr("{}", **{"AWS_" + "PROFILE": "perfil-de-prueba"})
        self.assertIn("☁ perfil-de-prueba", salida)

    @unittest.skipUnless(shutil.which("git"), "hace falta git")
    def test_rama_git(self):
        with tempfile.TemporaryDirectory() as carpeta:
            subprocess.run(["git", "init", "-q", "-b", "principal", carpeta], check=True)
            codigo, salida = correr({"cwd": carpeta})
            self.assertIn("⎇ principal", salida)
            self.assertNotIn("principal*", salida)
            Path(carpeta, "nuevo.txt").write_text("x")
            codigo, salida = correr({"cwd": carpeta})
            self.assertIn("⎇ principal*", salida)

    def test_sin_jq(self):
        """Sin jq avisa en lugar de fallar."""
        with entorno_sin_jq() as entorno:
            codigo, salida = correr("{}", **entorno)
            self.assertEqual(codigo, 0)
            self.assertIn("falta jq", salida)

    def test_jq_de_winget_fuera_del_path(self):
        """Una terminal abierta antes de instalar jq con winget no lo tiene en el PATH:
        el script lo busca donde lo deja winget."""
        with entorno_sin_jq() as entorno:
            paquete = Path(entorno["LOCALAPPDATA"], "Microsoft", "WinGet", "Packages",
                           "jqlang.jq_Microsoft.Winget.Source_prueba")
            paquete.mkdir(parents=True)
            if sys.platform == "win32":
                shutil.copy2(shutil.which("jq"), str(paquete / "jq.exe"))
            else:
                # Un script que llama al jq real: copiar /usr/bin/jq falla en macOS (marcas de SIP,
                # y el binario no corre fuera de su sitio).
                jq_falso = paquete / "jq.exe"
                jq_falso.write_text('#!/bin/sh\nexec "%s" "$@"\n' % shutil.which("jq"), encoding="utf-8")
                jq_falso.chmod(0o755)
            codigo, salida = correr("{}", **entorno)
            self.assertEqual(codigo, 0)
            self.assertTrue(salida.startswith("? · ctx –"), salida)


@unittest.skipUnless(BASH and shutil.which("jq"), "hace falta bash y jq")
class LineaParaTablero(unittest.TestCase):
    """Escribe ~/.claude/tablero/linea/<session_id>.json y calla si el tablero está activo."""

    ENTRADA = {
        "session_id": "abc",
        "session_name": "Prueba",
        "model": {"display_name": "Opus 5.5"},
        "thinking": {"enabled": True},
        "prompt_cache": {"warm": True, "ttl": "5m", "expires_at": 1900000000, "hit_ratio": 0.91},
        "pr": {"number": 41, "url": "u", "review_state": "pending"},
    }

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.linea = self.home / ".claude" / "tablero" / "linea"

    def con_tablero(self, activo):
        ajustes = self.home / ".claude" / "settings.json"
        ajustes.parent.mkdir(parents=True, exist_ok=True)
        planes = {"tablero@exoesqueleto": True} if activo else {}
        ajustes.write_text(json.dumps({"enabledPlugins": planes}), encoding="utf-8")

    def test_escribe_linea_por_sesion(self):
        antes = int(time.time())
        codigo, _ = correr(self.ENTRADA, home=self.home)
        self.assertEqual(codigo, 0)
        datos = json.loads((self.linea / "abc.json").read_text(encoding="utf-8"))
        self.assertEqual(datos["session_id"], "abc")
        self.assertEqual(datos["session_name"], "Prueba")
        self.assertIs(datos["thinking"], True)
        self.assertEqual(datos["prompt_cache"]["expires_at"], 1900000000)
        self.assertEqual(datos["prompt_cache"]["ttl"], "5m")
        self.assertEqual(datos["pr"]["number"], 41)
        self.assertGreaterEqual(datos["actualizado"], antes)
        self.assertEqual(oct(self.linea.stat().st_mode & 0o777), "0o700")

    def test_thinking_apagado_se_guarda_como_false(self):
        correr(dict(self.ENTRADA, thinking={"enabled": False}), home=self.home)
        datos = json.loads((self.linea / "abc.json").read_text(encoding="utf-8"))
        self.assertIs(datos["thinking"], False)

    def test_silencio_con_tablero(self):
        self.con_tablero(True)
        datos = dict(self.ENTRADA, rate_limits={"five_hour": {"used_percentage": 10, "resets_at": 1900000000}})
        codigo, salida = correr(datos, home=self.home)
        self.assertEqual(codigo, 0)
        self.assertEqual(salida, "")
        self.assertTrue((self.linea / "abc.json").exists())

    def limites_previo(self, hace_s):
        ruta = self.home / ".claude" / "jev" / "limites.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self.actualizado_previo = int(time.time() - hace_s)
        ruta.write_text(json.dumps({"actualizado": self.actualizado_previo,
                                    "five_hour": {"usado": 77, "reinicio": 1900000000}}),
                        encoding="utf-8")
        return ruta

    def test_con_tablero_no_toca_limites_recientes(self):
        """El tablero lo escribe como mucho una vez por minuto: uno reciente se deja."""
        self.con_tablero(True)
        ruta = self.limites_previo(60)
        datos = dict(self.ENTRADA, rate_limits={"five_hour": {"used_percentage": 10, "resets_at": 1900000000}})
        correr(datos, home=self.home)
        self.assertEqual(json.loads(ruta.read_text(encoding="utf-8"))["actualizado"], self.actualizado_previo)

    def test_con_tablero_reescribe_limites_viejos(self):
        """Las sesiones con un tablero antiguo no lo escriben: si lleva 10 min sin cambiar, lo escribe la statusline."""
        self.con_tablero(True)
        ruta = self.limites_previo(11 * 60)
        datos = dict(self.ENTRADA, rate_limits={"five_hour": {"used_percentage": 10, "resets_at": 1900000000}})
        correr(datos, home=self.home)
        self.assertGreater(json.loads(ruta.read_text(encoding="utf-8"))["actualizado"], self.actualizado_previo)

    def test_con_tablero_escribe_limites_si_no_hay(self):
        self.con_tablero(True)
        datos = dict(self.ENTRADA, rate_limits={"five_hour": {"used_percentage": 10, "resets_at": 1900000000}})
        correr(datos, home=self.home)
        self.assertTrue((self.home / ".claude" / "jev" / "limites.json").exists())

    def test_sin_tablero_escribe_limites(self):
        self.con_tablero(False)
        datos = dict(self.ENTRADA, rate_limits={"five_hour": {"used_percentage": 10, "resets_at": 1900000000}})
        codigo, _ = correr(datos, home=self.home)
        self.assertEqual(codigo, 0)
        self.assertTrue((self.home / ".claude" / "jev" / "limites.json").exists())
        self.assertTrue((self.linea / "abc.json").exists())

    def test_enabledplugins_raro_cuenta_como_sin_tablero(self):
        """Una lista o un texto en enabledPlugins no debe tirar toda la línea."""
        for raro in ([], "x", 5):
            with self.subTest(enabledPlugins=raro):
                home = self.home / ("h%s" % type(raro).__name__)
                ajustes = home / ".claude" / "settings.json"
                ajustes.parent.mkdir(parents=True, exist_ok=True)
                ajustes.write_text(json.dumps({"enabledPlugins": raro}), encoding="utf-8")
                datos = dict(self.ENTRADA, rate_limits={"five_hour": {"used_percentage": 10, "resets_at": 1900000000}})
                env = dict(os.environ, TZ="UTC", HOME=str(home))
                r = subprocess.run([BASH, str(SCRIPT)], input=json.dumps(datos).encode("utf-8"),
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=120)
                salida = ANSI.sub("", r.stdout.decode("utf-8"))
                self.assertEqual(r.returncode, 0)
                self.assertNotIn("no pude leer", salida)
                self.assertTrue((home / ".claude" / "tablero" / "linea" / "abc.json").exists())
                self.assertTrue((home / ".claude" / "jev" / "limites.json").exists())

    def test_imprime_sin_tablero(self):
        self.con_tablero(False)
        codigo, salida = correr(self.ENTRADA, home=self.home)
        self.assertEqual(codigo, 0)
        self.assertIn("Opus 5.5", salida)

    def test_sin_session_id_no_escribe(self):
        datos = {k: v for k, v in self.ENTRADA.items() if k != "session_id"}
        correr(datos, home=self.home)
        self.assertFalse(self.linea.exists() and any(self.linea.iterdir()))

    def test_session_id_con_barra_no_escapa_de_la_carpeta(self):
        correr(dict(self.ENTRADA, session_id="../x"), home=self.home)
        self.assertFalse((self.home / ".claude" / "tablero" / "x.json").exists())
        self.assertFalse(self.linea.exists() and any(self.linea.iterdir()))


@unittest.skipUnless(BASH and shutil.which("jq") and shutil.which("git"), "hace falta bash, jq y git")
class ProgramasLanzados(unittest.TestCase):
    """Cada programa que se lanza cuesta caro en Windows: cuenta cuántos usa la statusline.

    Un `bin` temporal con envoltorios que anotan su nombre en $HOME/llamadas.txt y luego
    ejecutan el programa real. BASH_ENV lo antepone al PATH ya dentro de bash, porque el
    bash de Git for Windows antepone sus propias carpetas (git, cat, tr…) al PATH de fuera.
    """

    PROGRAMAS = ("jq", "git", "mv", "cat", "tr", "mktemp")
    # Estas pruebas lanzan procesos de verdad: con antivirus lentos 30 s no alcanzan.
    LIMITE = 120

    @staticmethod
    def posix(ruta):
        """Ruta de Windows a la forma que entiende bash (de C:/a/b a /c/a/b)."""
        ruta = str(ruta)
        if os.name == "nt":
            ruta = ruta.replace("\\", "/")
            if ruta[1:3] == ":/":
                ruta = "/" + ruta[0].lower() + ruta[2:]
        return ruta

    def real(self, prog):
        if os.name == "nt" and prog not in ("jq", "git"):
            return str(Path(BASH).parents[1] / "usr" / "bin" / (prog + ".exe"))
        return shutil.which(prog)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name, "home")
        self.home.mkdir()
        bin_ = Path(self.tmp.name, "bin")
        bin_.mkdir()
        for prog in self.PROGRAMAS:
            envoltorio = bin_ / prog
            envoltorio.write_text(
                '#!/bin/sh\necho %s >>"$HOME/llamadas.txt"\nexec "%s" "$@"\n'
                % (prog, self.posix(self.real(prog))), encoding="utf-8", newline="\n")
            envoltorio.chmod(0o755)
        antepone = Path(self.tmp.name, "antepone.sh")
        antepone.write_text('PATH="%s:$PATH"\n' % self.posix(bin_), encoding="utf-8", newline="\n")
        self.antepone = antepone

    def repo(self):
        repo = Path(self.tmp.name, "repo")
        repo.mkdir()
        git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        for orden in (["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "x"]):
            subprocess.run(git + orden, check=True, capture_output=True)
        return repo

    def correr(self, repo=None, tablero=False):
        datos = json.loads(EJEMPLO.read_text(encoding="utf-8"))
        if repo:
            datos["workspace"]["current_dir"] = str(repo)
        if tablero:
            ajustes = self.home / ".claude" / "settings.json"
            ajustes.parent.mkdir(parents=True, exist_ok=True)
            ajustes.write_text(json.dumps({"enabledPlugins": {"tablero@exoesqueleto": True}}),
                               encoding="utf-8")
        env = dict(os.environ, TZ="UTC", HOME=str(self.home), BASH_ENV=self.posix(self.antepone))
        r = subprocess.run([BASH, str(SCRIPT)], input=json.dumps(datos).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                           timeout=self.LIMITE)
        self.assertEqual(r.returncode, 0, r.stderr)
        return ANSI.sub("", r.stdout.decode("utf-8"))

    def llamadas(self):
        archivo = self.home / "llamadas.txt"
        lineas = archivo.read_text(encoding="utf-8").split() if archivo.exists() else []
        return {p: lineas.count(p) for p in self.PROGRAMAS}

    def test_sin_tablero_un_jq_y_un_git(self):
        self.correr(repo=self.repo())
        llamadas = self.llamadas()
        self.assertEqual(llamadas["jq"], 1, llamadas)
        self.assertEqual(llamadas["git"], 1, llamadas)
        for prog in ("cat", "tr", "mktemp"):
            self.assertEqual(llamadas[prog], 0, llamadas)

    def test_con_tablero_sin_git(self):
        self.correr(repo=self.repo(), tablero=True)
        llamadas = self.llamadas()
        self.assertEqual(llamadas["jq"], 1, llamadas)
        self.assertEqual(llamadas["git"], 0, llamadas)

    def test_con_tablero_un_jq_y_un_mv(self):
        # Con un limites.json reciente, solo se escribe la línea del tablero.
        jev = self.home / ".claude" / "jev"
        jev.mkdir(parents=True)
        (jev / "limites.json").write_text(json.dumps({"actualizado": int(time.time())}), encoding="utf-8")
        self.correr(tablero=True)
        llamadas = self.llamadas()
        self.assertEqual(llamadas["jq"], 1, llamadas)
        self.assertEqual(llamadas["mv"], 1, llamadas)

    def test_borra_temporales_huerfanos(self):
        jev = self.home / ".claude" / "jev"
        jev.mkdir(parents=True)
        (jev / "limites.json").write_text("{}", encoding="utf-8")
        huerfano = jev / ".limites.1.2"
        huerfano.write_text("{", encoding="utf-8")
        antiguo = time.time() - 100
        os.utime(huerfano, (antiguo, antiguo))
        self.correr()
        self.assertFalse(huerfano.exists())
        self.assertTrue((jev / "limites.json").exists())

    def test_head_separado_sin_rama(self):
        repo = self.repo()
        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "--detach"],
                       check=True, capture_output=True)
        self.assertNotIn("⎇", self.correr(repo=repo))


if __name__ == "__main__":
    unittest.main()
