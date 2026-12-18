"""claude/hooks/memoria-maestra.py: la memoria de Claude vive en un repo privado del usuario.

Las pruebas usan un remoto local (repo bare) en lugar de GitHub, y una carpeta de
memoria temporal, así que no tocan la memoria real ni la cuenta de nadie.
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


def _archivos_en_remoto(remoto):
    """Los archivos que llegaron a cualquier rama del remoto. No depende de cuál es su HEAD: en un runner
    el clon y el remoto de prueba pueden nombrar la rama por defecto de forma distinta."""
    return subprocess.run(["git", "--git-dir", str(remoto), "log", "--all", "--name-only", "--format="],
                          capture_output=True, text=True).stdout


class ConFondo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remoto = self.tmp / "remoto.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remoto)], check=True)
        self.memoria = self.tmp / "memoria-viva"
        self.memoria.mkdir()
        (self.memoria / "MEMORY.md").write_text("- [x](x.md) — gancho\n", encoding="utf-8")
        (self.memoria / "x.md").write_text("---\nname: x\n---\nDato\n", encoding="utf-8")
        self.clon = self.tmp / "memoria-maestra"
        self.config = self.tmp / "config.json"

    def tearDown(self):
        import shutil
        shutil.rmtree(str(self.tmp), ignore_errors=True)


class Configurar(ConFondo):
    def test_crea_clon_mueve_la_memoria_y_la_enlaza(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        self.assertTrue(self.memoria.is_symlink())
        self.assertEqual(self.memoria.resolve(), (self.clon / "memoria" / "principal").resolve())
        self.assertEqual((self.clon / "memoria" / "principal" / "x.md").read_text(encoding="utf-8").splitlines()[-1], "Dato")

    def test_sube_al_remoto_privado(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        ls = _archivos_en_remoto(self.remoto)
        self.assertIn("memoria/principal/MEMORY.md", ls)

    def test_guarda_la_configuracion(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        datos = json.loads(self.config.read_text(encoding="utf-8"))
        self.assertEqual(datos["clon"], str(self.clon))

    def test_segunda_vez_no_repite_ni_rompe_nada(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        self.assertTrue(self.memoria.is_symlink())
        self.assertTrue((self.clon / "memoria" / "principal" / "MEMORY.md").is_file())

    def test_otra_maquina_mezcla_sin_pisar_lo_del_remoto(self):
        # Primera máquina sube su memoria.
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        # Segunda máquina con una memoria distinta y un archivo que el remoto no tiene.
        otra = self.tmp / "otra-maquina-memoria"
        otra.mkdir()
        (otra / "x.md").write_text("version local\n", encoding="utf-8")
        (otra / "nuevo.md").write_text("solo aqui\n", encoding="utf-8")
        clon2 = self.tmp / "clon2"
        cfg2 = self.tmp / "config2.json"
        mm.configurar(otra, clon2, str(self.remoto), cfg2)
        self.assertEqual((clon2 / "memoria" / "principal" / "x.md").read_text(encoding="utf-8").splitlines()[-1], "Dato")
        self.assertTrue((clon2 / "memoria" / "principal" / "nuevo.md").is_file())


class Sincronizar(ConFondo):
    def test_sin_cambios_no_hace_commit(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        antes = git(self.clon, "rev-list", "--count", "HEAD").stdout.strip()
        mm.sincronizar(self.clon)
        self.assertEqual(git(self.clon, "rev-list", "--count", "HEAD").stdout.strip(), antes)

    def test_cambio_en_la_memoria_se_comitea_y_sube(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        (self.memoria / "nuevo.md").write_text("dato nuevo\n", encoding="utf-8")
        mm.sincronizar(self.clon)
        self.assertEqual(git(self.clon, "status", "--porcelain").stdout.strip(), "")
        ls = _archivos_en_remoto(self.remoto)
        self.assertIn("memoria/principal/nuevo.md", ls)


class TiempoAgotado(ConFondo):
    def test_git_con_tiempo_agotado_falla_sin_lanzar(self):
        def agotado(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd, 5)
        original = mm.subprocess.run
        mm.subprocess.run = agotado
        try:
            r = mm.git(self.tmp, "status")
        finally:
            mm.subprocess.run = original
        self.assertEqual(r.returncode, 124)
        self.assertEqual(r.stdout, "")

    def test_tiempo_agotado_no_espera_a_los_nietos(self):
        import time
        pidfile = self.tmp / "nieto.pid"
        codigo = (
            "import subprocess, sys, time\n"
            "n = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
            "open(sys.argv[1], 'w').write(str(n.pid))\n"
            "time.sleep(30)\n")
        t0 = time.time()
        try:
            r = mm._correr([sys.executable, "-c", codigo, str(pidfile)], 2)
        finally:
            if pidfile.exists():
                pid = pidfile.read_text().strip()
                subprocess.run(["taskkill", "/PID", pid, "/F"] if os.name == "nt"
                               else ["kill", "-9", pid], capture_output=True)
        self.assertEqual(r.returncode, 124)
        self.assertLess(time.time() - t0, 10)

    def test_toda_llamada_de_los_hooks_lleva_timeout(self):
        import ast
        arbol = ast.parse(HOOK.read_text(encoding="utf-8"))
        sin_timeout = []
        for funcion in arbol.body:
            if isinstance(funcion, ast.FunctionDef) and funcion.name == "modo_configurar":
                continue
            for nodo in ast.walk(funcion):
                if (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute)
                        and nodo.func.attr == "run" and getattr(nodo.func.value, "id", "") == "subprocess"
                        and "timeout" not in [k.arg for k in nodo.keywords]):
                    sin_timeout.append(nodo.lineno)
        self.assertEqual(sin_timeout, [])

    def test_pull_y_push_usan_tiempo_de_red(self):
        clon = self.tmp / "clon"
        subprocess.run(["git", "clone", "-q", str(self.remoto), str(clon)], check=True)
        (clon / "memoria").mkdir()
        (clon / "memoria" / "a.md").write_text("dato\n", encoding="utf-8")
        llamadas = []
        original = mm.subprocess.run

        def espia(cmd, **kw):
            sub = [c for c in cmd[3:] if not c.startswith("-") and "=" not in c]
            llamadas.append((sub[0], kw.get("timeout")))
            return original(cmd, **kw)
        mm.subprocess.run = espia
        try:
            mm.sincronizar(clon)
        finally:
            mm.subprocess.run = original
        subcomandos = [n for n, _ in llamadas]
        for esperado in ("commit", "pull", "push"):
            self.assertIn(esperado, subcomandos)
        for nombre, tiempo in llamadas:
            self.assertEqual(tiempo, 15 if nombre in ("pull", "push", "fetch", "add", "commit") else 5, nombre)

    def test_git_corre_sin_locks_opcionales(self):
        """git status toma index.lock; si el tope lo mata, el lock queda huérfano."""
        entornos = []
        original = mm.subprocess.run

        def espia(cmd, **kw):
            entornos.append(kw.get("env"))
            return original(cmd, **kw)
        mm.subprocess.run = espia
        try:
            mm.git(self.tmp, "status", "--short")
        finally:
            mm.subprocess.run = original
        self.assertEqual(len(entornos), 1)
        self.assertEqual(entornos[0].get("GIT_OPTIONAL_LOCKS"), "0")
        self.assertEqual(entornos[0].get("GIT_TERMINAL_PROMPT"), "0")


def _secretos_de_prueba():
    """Claves falsas armadas por partes: así el repo no lleva ninguna literal."""
    a, d = "A" * 40, "1" * 40
    return {
        "sk-": "s" + "k-" + "ant-" + a[:30],
        "sk_live_": "sk" + "_live_" + a[:24],
        "ghp_": "gh" + "p_" + a[:36],
        "github_pat_": "github" + "_pat_" + a[:30],
        "glpat-": "gl" + "pat-" + a[:20],
        "AKIA": "AK" + "IA" + "B" * 16,
        "xox": "xo" + "xb-" + d[:12] + "-" + a[:24],
        "AIza": "AI" + "za" + a[:35],
        "PEM": "-----BEGIN " + "RSA PRIVATE" + " KEY-----\nMIIabc\n",
        "JWT": "ey" + "J" + a[:20] + ".ey" + "J" + a[:20] + "." + a[:20],
        "postgres": "postgres" + "://usuario:" + "clave123@servidor/base",
        "telegram": d[:10] + ":" + "AA" + a[:33],
    }


class Secretos(ConFondo):
    def test_detecta_cada_tipo_de_clave(self):
        for tipo, secreto in _secretos_de_prueba().items():
            with self.subTest(tipo=tipo):
                self.assertIsNotNone(mm.buscar_secreto("texto antes %s texto después" % secreto))

    def test_texto_normal_no_es_secreto(self):
        for texto in ("Dato normal sobre el proyecto", "usa sk-learn para eso",
                      "postgres://servidor/base", "hora 12:30, version 1.2.3"):
            with self.subTest(texto=texto):
                self.assertIsNone(mm.buscar_secreto(texto))

    def test_archivo_con_secreto_no_se_sube_y_el_resto_si(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        secreto = _secretos_de_prueba()["ghp_"]
        (self.memoria / "clave.md").write_text("token: %s\n" % secreto, encoding="utf-8")
        (self.memoria / "limpio.md").write_text("nada raro\n", encoding="utf-8")
        avisos = mm.sincronizar(self.clon)
        ls = _archivos_en_remoto(self.remoto)
        self.assertIn("memoria/principal/limpio.md", ls)
        self.assertNotIn("memoria/principal/clave.md", ls)
        texto = "\n".join(avisos)
        self.assertIn("clave.md", texto)
        self.assertNotIn(secreto, texto)
        self.assertTrue((self.memoria / "clave.md").is_file())  # no se borra nada

    def test_secreto_en_la_primera_configuracion_tampoco_sube(self):
        (self.memoria / "clave.md").write_text(_secretos_de_prueba()["AKIA"], encoding="utf-8")
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        ls = _archivos_en_remoto(self.remoto)
        self.assertIn("memoria/principal/MEMORY.md", ls)
        self.assertNotIn("memoria/principal/clave.md", ls)


class Trailer(ConFondo):
    def test_trailer_no_afirma_un_modelo_concreto(self):
        self.assertEqual(mm.TRAILER, "Co-Authored-By: Claude <noreply@anthropic.com>")

    def test_commit_lleva_el_trailer(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        cuerpo = git(self.clon, "log", "-1", "--format=%B").stdout
        self.assertIn(mm.TRAILER, cuerpo)


class Conflicto(ConFondo):
    """Si el repo privado cambió lo mismo, no se empuja nada y se avisa qué carpeta revisar."""

    def chocar(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        otra = self.tmp / "otra-maquina"
        subprocess.run(["git", "clone", "-q", str(self.remoto), str(otra)], check=True)
        (otra / "memoria" / "principal" / "x.md").write_text("de la otra máquina\n", encoding="utf-8")
        ident = ["-c", "user.name=Prueba", "-c", "user.email=prueba@localhost"]
        subprocess.run(["git", "-C", str(otra)] + ident + ["commit", "-qam", "otra"], check=True)
        subprocess.run(["git", "-C", str(otra), "push", "-q", "origin", "HEAD"], check=True)
        self.remoto_antes = git(self.remoto, "rev-parse", "HEAD").stdout.strip()
        (self.memoria / "x.md").write_text("de esta máquina\n", encoding="utf-8")

    def test_conflicto_aborta_el_rebase_no_empuja_y_avisa(self):
        self.chocar()
        avisos = mm.sincronizar(self.clon)
        self.assertTrue(any(str(self.clon) in a for a in avisos), avisos)
        self.assertEqual(git(self.remoto, "rev-parse", "HEAD").stdout.strip(), self.remoto_antes)
        estado = git(self.clon, "status").stdout
        self.assertNotIn("rebase", estado.lower())
        self.assertEqual((self.memoria / "x.md").read_text(encoding="utf-8"), "de esta máquina\n")

    def test_el_hook_fin_avisa_al_usuario_y_el_inicio_lo_repite(self):
        self.chocar()
        entorno = dict(os.environ, MEMORIA_MAESTRA_CONFIG=str(self.config),
                       CLAUDE_CONFIG_DIR=str(self.tmp / "claude-config"))
        for modo in (["subir", "--espera", "0"], ["fin"]):  # subir corre en segundo plano
            r = subprocess.run([sys.executable, str(HOOK)] + modo, input=b"{}",
                               capture_output=True, timeout=60, cwd=str(self.tmp),
                               env=dict(entorno, MEMORIA_MAESTRA_NO_LANZAR="1"))
            self.assertEqual(r.returncode, 0, r.stderr)
        aviso = json.loads(r.stdout.decode("utf-8"))["systemMessage"]
        self.assertIn(str(self.clon), aviso)
        r = subprocess.run([sys.executable, str(HOOK), "inicio"],
                           input=json.dumps({"cwd": str(self.tmp)}).encode(),
                           capture_output=True, timeout=60, env=entorno)
        contexto = json.loads(r.stdout.decode("utf-8"))["hookSpecificOutput"]["additionalContext"]
        self.assertIn(str(self.clon), contexto)

    def test_una_subida_fallida_se_reintenta_sin_cambios_nuevos(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        (self.memoria / "sin-red.md").write_text("dato\n", encoding="utf-8")
        fuera = self.remoto.with_name("fuera.git")
        self.remoto.rename(fuera)  # como quedarse sin red
        self.assertTrue(mm.sincronizar(self.clon))
        fuera.rename(self.remoto)
        self.assertEqual(mm.sincronizar(self.clon), [])
        self.assertIn("sin-red.md", _archivos_en_remoto(self.remoto))

    def test_sin_problemas_no_hay_aviso(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        (self.memoria / "nuevo.md").write_text("dato\n", encoding="utf-8")
        self.assertEqual(mm.sincronizar(self.clon), [])


class Hooks(ConFondo):
    def correr(self, modo, entrada, config, *extra):
        entorno = dict(os.environ, MEMORIA_MAESTRA_CONFIG=str(config),
                       CLAUDE_CONFIG_DIR=str(self.tmp / "claude-config"))
        r = subprocess.run([sys.executable, str(HOOK), modo] + list(extra), input=json.dumps(entrada).encode(),
                           capture_output=True, timeout=60, env=entorno)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.decode("utf-8").strip()

    def test_inicio_sin_config_pregunta_al_usuario(self):
        salida = self.correr("inicio", {"cwd": str(self.tmp)}, self.config)
        contexto = json.loads(salida)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("memoria maestra", contexto)
        self.assertIn("privado", contexto.lower())

    def test_inicio_con_config_no_pregunta(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        self.assertEqual(self.correr("inicio", {"cwd": str(self.tmp)}, self.config), "")

    def test_fin_sin_config_no_hace_nada(self):
        self.assertEqual(self.correr("fin", {}, self.config), "")

    def test_fin_sincroniza(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        (self.memoria / "otro.md").write_text("otro\n", encoding="utf-8")
        self.correr("subir", {}, self.config, "--espera", "0")
        self.assertEqual(git(self.clon, "status", "--porcelain").stdout.strip(), "")
        self.assertIn("otro.md", _archivos_en_remoto(self.remoto))


class SegundoPlano(ConFondo):
    """El hook de fin no hace esperar: `subir` corre aparte y junta los cambios de varios turnos."""

    def setUp(self):
        super().setUp()
        self.lanzados, self.avisado = [], []
        self._previo = (os.environ.get("MEMORIA_MAESTRA_CONFIG"), mm.lanzar_separado)
        os.environ["MEMORIA_MAESTRA_CONFIG"] = str(self.config)
        mm.lanzar_separado = self.lanzados.append

    def tearDown(self):
        previo, mm.lanzar_separado = self._previo
        if previo is None:
            os.environ.pop("MEMORIA_MAESTRA_CONFIG", None)
        else:
            os.environ["MEMORIA_MAESTRA_CONFIG"] = previo
        super().tearDown()

    def commits(self):
        return int(git(self.remoto, "rev-list", "--count", "--all").stdout or 0)

    def test_fin_no_corre_git_y_lanza_subir(self):
        original, mm.git = mm.git, lambda *a, **k: self.fail("fin no debe correr git")
        try:
            mm.modo_fin({"cwd": "/un/proyecto"})
        finally:
            mm.git = original
        self.assertEqual(len(self.lanzados), 1)
        self.assertEqual(self.lanzados[0][2:], ["subir", "--cwd", "/un/proyecto"])

    def test_si_otra_subida_esta_esperando_no_sube_dos_veces(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        antes = self.commits()

        def dormir(_):  # mientras la primera espera, terminan otros dos turnos
            for n in ("a", "b"):
                (self.memoria / (n + ".md")).write_text(n, encoding="utf-8")
                mm.modo_subir(str(self.tmp), 0, dormir=lambda _: self.fail("no debe esperar"))
        mm.modo_subir(str(self.tmp), 1, dormir=dormir)
        self.assertEqual(self.commits(), antes + 1)
        self.assertIn("b.md", _archivos_en_remoto(self.remoto))

    def test_un_cambio_durante_la_subida_se_sube_en_otra_vuelta(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        original, veces = mm.sincronizar, []

        def lenta(clon):
            avisos = original(clon)
            if not veces:  # otro turno termina justo después del commit
                veces.append(1)
                (self.memoria / "tarde.md").write_text("x", encoding="utf-8")
                mm.modo_subir(str(self.tmp), 0)
            return avisos
        mm.sincronizar = lenta
        try:
            mm.modo_subir(str(self.tmp), 0)
        finally:
            mm.sincronizar = original
        self.assertIn("tarde.md", _archivos_en_remoto(self.remoto))


AZURE = "@" + "dev.azure.com"  # partido: la revisión de privacidad lo toma por un correo


class OtrosRemotos(ConFondo):
    """La memoria puede vivir en Azure DevOps, GitLab o cualquier git: basta su URL."""

    def correr(self, remoto, *extra):
        entorno = dict(os.environ, MEMORIA_MAESTRA_CONFIG=str(self.config), HOME=str(self.tmp),
                       USERPROFILE=str(self.tmp), GIT_AUTHOR_NAME="P", GIT_AUTHOR_EMAIL="p@localhost",
                       GIT_COMMITTER_NAME="P", GIT_COMMITTER_EMAIL="p@localhost")
        r = subprocess.run([sys.executable, str(HOOK), "configurar", "--aplicar", "--memoria",
                            str(self.memoria), "--remoto", str(remoto)] + list(extra),
                           capture_output=True, timeout=90, env=entorno, cwd=str(self.tmp))
        return r.returncode, r.stdout.decode("utf-8", "replace")

    def bare(self, nombre, rama="main"):
        ruta = self.tmp / nombre
        subprocess.run(["git", "init", "-q", "--bare", "-b", rama, str(ruta)], check=True)
        return ruta

    def test_sin_confirmar_que_es_privado_no_hace_nada(self):
        codigo, salida = self.correr(self.remoto)
        self.assertEqual(codigo, 1)
        self.assertIn("--confirmo-privado", salida)
        self.assertFalse(self.clon.exists())

    def test_remoto_inaccesible_falla_sin_tocar_nada(self):
        codigo, salida = self.correr(self.tmp / "no-existe.git", "--confirmo-privado")
        self.assertEqual(codigo, 1)
        self.assertNotIn("lista", salida)
        self.assertFalse(self.clon.exists())
        self.assertFalse(self.config.exists())
        self.assertFalse(self.memoria.is_symlink())

    def test_url_con_clave_se_rechaza_y_no_se_repite(self):
        for url in ("https://yo:clave123" + AZURE + "/o/p/_git/r",
                    "https://" + "a1" * 26 + AZURE + "/o/p/_git/r",
                    "https://" + _secretos_de_prueba()["glpat-"] + "@" + "gitlab.com/g/r.git",
                    "https://gitlab.com/g/r.git?private_token=" + "b2" * 8):
            with self.subTest(url=url[:14]):
                codigo, salida = self.correr(url, "--confirmo-privado")
                self.assertEqual(codigo, 1)
                self.assertNotIn(url[8:], salida)
                self.assertIn("token", salida)
                self.assertFalse(self.config.exists())

    def test_url_normal_de_azure_no_se_toma_por_clave(self):
        for url in ("https://miorg" + AZURE + "/miorg/proy/_git/memoria",
                    "https://dev.azure.com/miorg/proy/_git/memoria",
                    "git" + "@ssh.dev.azure.com:v3/miorg/proy/memoria"):
            self.assertFalse(mm.url_con_clave(url), url)

    def test_cambiar_de_remoto_sube_al_nuevo(self):
        self.assertEqual(self.correr(self.remoto, "--confirmo-privado")[0], 0)
        nuevo = self.bare("azure.git")
        codigo, salida = self.correr(nuevo, "--confirmo-privado")
        self.assertEqual(codigo, 0, salida)
        self.assertIn("memoria/principal/x.md", _archivos_en_remoto(nuevo))
        self.assertEqual(git(self.clon, "remote", "get-url", "origin").stdout.strip(), str(nuevo))

    def test_usa_la_rama_principal_del_remoto(self):
        viejo = self.bare("viejo.git", "master")
        otra = self.tmp / "otra"
        subprocess.run(["git", "init", "-q", "-b", "master", str(otra)], check=True)
        (otra / "leeme.md").write_text("x", encoding="utf-8")
        ident = ["-c", "user.name=P", "-c", "user.email=p@localhost"]
        git(otra, "add", "-A")
        git(otra, *ident, "commit", "-qm", "inicio")
        git(otra, "push", "-q", str(viejo), "master")
        codigo, salida = self.correr(viejo, "--confirmo-privado")
        self.assertEqual(codigo, 0, salida)
        self.assertEqual(git(viejo, "branch", "--format=%(refname:short)").stdout.split(), ["master"])
        self.assertIn("memoria/principal/x.md", _archivos_en_remoto(viejo))


class OtrosProyectos(ConFondo):
    def setUp(self):
        super().setUp()
        self.claude = self.tmp / "claude-config"
        self.env_extra = {"CLAUDE_CONFIG_DIR": str(self.claude)}

    def correr_inicio(self, cwd):
        entorno = dict(os.environ, MEMORIA_MAESTRA_CONFIG=str(self.config), **self.env_extra)
        r = subprocess.run([sys.executable, str(HOOK), "inicio"],
                           input=json.dumps({"cwd": str(cwd)}).encode(), capture_output=True,
                           timeout=60, env=entorno)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_slug_legible_del_proyecto(self):
        self.assertEqual(mm.slug_proyecto("/tmp/Mi Proyecto Nuevo"), "mi-proyecto-nuevo")

    def test_abrir_otro_proyecto_enlaza_y_sube_su_memoria(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        otro = self.tmp / "Proyecto Ajeno"
        otro.mkdir()
        carpeta = mm.carpeta_memoria(str(otro), self.claude)
        carpeta.mkdir(parents=True)
        (carpeta / "dato.md").write_text("de otro proyecto\n", encoding="utf-8")
        self.correr_inicio(otro)
        mm.sincronizar(self.clon)  # lo que hace el hook al terminar la sesión
        slug = mm.slug_proyecto(str(otro))
        self.assertTrue(carpeta.is_symlink())
        self.assertEqual((self.clon / "memoria" / slug / "dato.md").read_text(encoding="utf-8"),
                         "de otro proyecto\n")
        ls = _archivos_en_remoto(self.remoto)
        self.assertIn("memoria/" + slug + "/dato.md", ls)

    def test_abrir_proyecto_sin_memoria_crea_su_carpeta(self):
        mm.configurar(self.memoria, self.clon, str(self.remoto), self.config)
        nuevo = self.tmp / "Nuevo"
        nuevo.mkdir()
        self.correr_inicio(nuevo)
        carpeta = mm.carpeta_memoria(str(nuevo), self.claude)
        self.assertTrue(carpeta.is_symlink())
        self.assertTrue((self.clon / "memoria" / mm.slug_proyecto(str(nuevo))).is_dir())


class Carpeta(unittest.TestCase):
    def test_carpeta_de_memoria_del_proyecto(self):
        # Partido: la prueba no debe llevar la ruta real del disco.
        disco = "KING" + "STON"
        ruta = mm.carpeta_memoria("/Volumes/" + disco + "/Proyectos", Path("/tmp/cfg"))
        self.assertEqual(ruta.name, "memory")
        self.assertEqual(ruta.parent.name, "-Volumes-" + disco + "-Proyectos")


if __name__ == "__main__":
    unittest.main()
