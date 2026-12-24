#!/usr/bin/env python3
"""La memoria de Claude Code vive en un repo privado tuyo: GitHub, Azure DevOps, GitLab u otro git.

Modos (los llama la configuración de hooks):
- inicio  (SessionStart): si esta computadora no tiene memoria maestra, pide a Claude
  que pregunte al usuario si la crea. Si ya la tiene, trae los últimos cambios.
- fin     (Stop): lanza `subir` en segundo plano y vuelve al instante, sin correr git. Si
  la última subida dejó un aviso, lo enseña una vez (systemMessage).
- subir   (segundo plano): anota el estado de git, espera ESPERA_SUBIDA segundos para juntar
  los cambios de varios turnos y sesiones, y si la memoria cambió, la comitea y la sube.
  Antes aparta los archivos que parecen tener una clave (no los sube). Si el rebase choca,
  lo aborta y no empuja. Cualquier problema queda como aviso para el usuario: al terminar un
  turno y otra vez al abrir la siguiente sesión.
- configurar: crea (o enlaza) la memoria maestra. Sin --aplicar solo muestra el plan. Con
  --remoto <URL> usa un repo que ya existe en cualquier servidor git.

Cómo queda: la carpeta de memoria del proyecto se vuelve un enlace a
~/memoria-maestra/memoria, que es un clon del repo privado. Así cada cambio de Claude
queda en el clon y el hook de fin lo sube. Si el usuario no quiere memoria maestra,
no pasa nada: el hook de inicio solo pregunta, y Claude sigue normal.

Funciona con python3 (3.6 o más nuevo), sin dependencias. Un error propio nunca debe
frenar el trabajo: en los modos inicio y fin se ignora.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

NOMBRE_REPO = "memoria-maestra"
CLON_POR_OMISION = Path.home() / NOMBRE_REPO
# No afirma un modelo concreto: el hook no sabe con cuál se trabajó.
TRAILER = "Co-Authored-By: Claude <noreply@anthropic.com>"
TIEMPO_LOCAL = 5  # segundos para un git local
TIEMPO_RED = 15  # segundos para pull, push y fetch
TIEMPO_ACCESO = 120  # al configurar, el gestor de credenciales puede abrir el navegador
ESPERA_SUBIDA = 120  # segundos que `subir` espera para juntar varios turnos en un commit
TOPE_ESCANEO = 2 * 1024 * 1024  # bytes que se leen de cada archivo al buscar claves
# Patrones de claves y tokens. El nombre es lo único que se muestra: nunca el secreto.
SECRETOS = [
    ("clave sk-", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("clave sk_live_", re.compile(r"\bsk_live_[A-Za-z0-9]{16,}")),
    ("token ghp_ de GitHub", re.compile(r"\bghp_[A-Za-z0-9]{30,}")),
    ("token github_pat_", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}")),
    ("token glpat- de GitLab", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("clave AKIA de AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("token xox de Slack", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("clave AIza de Google", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("llave privada PEM", re.compile(r"-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}")),
    ("token JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("URL de base de datos con clave", re.compile(r"\bpostgres(?:ql)?://[^\s:/@]+:[^\s@/]+@")),
    ("token de bot de Telegram", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")),
]
PREGUNTA = (
    "Memoria maestra: esta computadora todavía no tiene una memoria maestra privada. "
    "Antes de seguir, pregúntale al usuario, en una frase, si quiere crearla: un repo "
    "PRIVADO en su cuenta de GitHub donde se guarda su memoria de Claude (lo que no puede "
    "ir al repo público). Si dice que sí, corre: "
    "python3 ~/.claude/hooks/memoria-maestra.py configurar --aplicar . Si la quiere en Azure "
    "DevOps, GitLab u otro servidor, pídele la URL de un repo privado vacío (sin tokens), que "
    "confirme que es privado, y agrega: --remoto <URL> --confirmo-privado . Si dice que no, no lo "
    "vuelvas a preguntar en esta sesión y sigue normal."
)


def config_path():
    return Path(os.environ.get("MEMORIA_MAESTRA_CONFIG",
                               str(Path.home() / ".claude" / "memoria-maestra.json")))


def carpeta_memoria(cwd, base=None):
    """Carpeta de memoria que Claude Code usa para un proyecto (ruta codificada)."""
    if base is None:
        base = Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude")))
    codificado = re.sub(r"[^A-Za-z0-9]", "-", str(cwd))
    return Path(base) / "projects" / codificado / "memory"


def slug_proyecto(cwd):
    """Nombre legible y estable del proyecto: la última carpeta, en minúsculas y con guiones.

    Riesgo conocido: dos proyectos con la misma última carpeta (por ejemplo ~/a/app y
    ~/b/app) comparten la misma carpeta en el repo privado. No se cambia el cálculo porque
    rompería el enlace de las memorias que ya existen.
    """
    nombre = Path(str(cwd)).name or "proyecto"
    limpio = re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")
    return limpio or "proyecto"


def _correr(cmd, timeout):
    """Corre `cmd` con tope de tiempo; devuelve returncode 124 si se agota, sin lanzar.

    La salida va a archivos temporales y no a tuberías: al agotarse el tiempo, run() mata
    solo el proceso hijo, y si los nietos (git-remote-https, ssh) siguen vivos con las
    tuberías heredadas, communicate() esperaría a que las cierren y el hook se colgaría.
    """
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            codigo = subprocess.run(cmd, stdout=out, stderr=err, timeout=timeout, env=env).returncode
        except subprocess.TimeoutExpired:
            codigo = 124
        textos = []
        for f in (out, err):
            f.seek(0)
            textos.append(f.read().decode("utf-8", "replace"))
    return subprocess.CompletedProcess(cmd, codigo, textos[0], textos[1])


def git(cwd, *args, timeout=TIEMPO_LOCAL):
    """Corre git con tope de tiempo. Si se agota devuelve returncode 124 (como timeout(1)), sin lanzar."""
    return _correr(["git", "-C", str(cwd)] + list(args), timeout)


def _identidad(cwd):
    """Identidad para commit: la de git del usuario, o una de respaldo si no hay."""
    if git(cwd, "config", "user.email").stdout.strip():
        return []
    return ["-c", "user.name=Memoria maestra", "-c", "user.email=memoria@localhost"]


def buscar_secreto(contenido):
    """Nombre del tipo de clave que aparece en el texto, o None si no hay ninguna."""
    for tipo, patron in SECRETOS:
        if patron.search(contenido):
            return tipo
    return None


def _apartar_secretos(clon):
    """Saca del commit los archivos preparados que parecen tener una clave. Devuelve avisos."""
    r = git(clon, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR")
    avisos = []
    for ruta in [x for x in r.stdout.split("\0") if x]:
        try:
            with open(os.path.join(str(clon), ruta), "rb") as f:
                contenido = f.read(TOPE_ESCANEO).decode("utf-8", "replace")
        except OSError:
            continue
        tipo = buscar_secreto(contenido)
        if tipo:
            git(clon, "reset", "-q", "--", ruta)
            avisos.append("no subí %s porque parece tener un secreto (%s). Quítalo de ese "
                          "archivo y se subirá en la próxima sesión." % (ruta, tipo))
    return avisos


def _rebase_en_curso(clon):
    for nombre in ("rebase-merge", "rebase-apply"):
        ruta = git(clon, "rev-parse", "--git-path", nombre).stdout.strip()
        if ruta and Path(clon, ruta).exists():
            return True
    return False


def _commit_y_subir(clon, mensaje):
    """Comitea y sube la memoria. Devuelve la lista de avisos para el usuario ([] si todo bien)."""
    if git(clon, "add", "-A", "--", "memoria", timeout=TIEMPO_RED).returncode != 0:
        return ["no pude preparar los cambios. Revisa la carpeta %s (git status)." % clon]
    avisos = _apartar_secretos(clon)
    if git(clon, "diff", "--cached", "--quiet").returncode == 0:
        # Sin cambios nuevos solo queda subir lo que un intento anterior no pudo.
        if not git(clon, "rev-list", "-1", "HEAD", "--not", "--remotes=origin").stdout.strip():
            return avisos
    elif git(clon, *_identidad(clon), "commit", "-q", "-m", mensaje, "-m", TRAILER, timeout=TIEMPO_RED).returncode != 0:
        return avisos + ["no pude hacer commit. Revisa la carpeta %s (git status)." % clon]
    if git(clon, "pull", "-q", "--rebase", "origin", "HEAD", timeout=TIEMPO_RED).returncode != 0:
        if _rebase_en_curso(clon):
            git(clon, "rebase", "--abort")
            return avisos + ["tus cambios chocan con los del repo privado y no subí nada. "
                             "Revisa la carpeta %s: resuelve con `git pull --rebase` y "
                             "luego `git push`." % clon]
        # Otro fallo (por ejemplo, el remoto aún vacío): se intenta subir igual.
    if git(clon, "push", "-q", "origin", "HEAD", timeout=TIEMPO_RED).returncode != 0:
        return avisos + ["no pude subir la memoria al repo privado. Revisa la carpeta %s "
                         "(git status y git push)." % clon]
    return avisos


def _enlazar(memoria, destino):
    """Enlaza la carpeta de memoria a `destino`, mezclando lo local sin pisar el remoto."""
    memoria = Path(memoria)
    if memoria.is_symlink() and memoria.resolve() == destino.resolve():
        return
    destino.mkdir(parents=True, exist_ok=True)
    if memoria.is_symlink():
        memoria.unlink()
    elif memoria.exists():
        for archivo in memoria.glob("*.md"):
            if not (destino / archivo.name).exists():
                shutil.copy2(str(archivo), str(destino / archivo.name))
        respaldo = memoria.with_name(memoria.name + ".bak-" +
                                     datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        memoria.rename(respaldo)
    memoria.parent.mkdir(parents=True, exist_ok=True)
    memoria.symlink_to(destino, target_is_directory=True)


def url_con_clave(url):
    """True si la URL lleva una contraseña, un token o parámetros (donde también puede ir un
    token): quedaría en texto plano en .git/config."""
    if "://" not in url:
        return False  # git@servidor:ruta o una carpeta local
    partes = urllib.parse.urlsplit(url)
    usuario, arroba, _ = partes.netloc.rpartition("@")
    return bool(partes.query) or bool(arroba) and (":" in usuario or len(usuario) >= 30
                             or buscar_secreto(usuario) is not None)


def rama_principal(remoto):
    """La rama por defecto del remoto; `main` si está vacío."""
    r = _correr(["git", "ls-remote", "--symref", remoto, "HEAD"], TIEMPO_RED)
    m = re.search(r"^ref: refs/heads/(\S+)\s+HEAD", r.stdout, re.M)
    return m.group(1) if m else "main"


def _todo_subido(clon):
    """True si el commit local ya está en el remoto."""
    local = git(clon, "rev-parse", "HEAD").stdout.strip()
    remoto = git(clon, "ls-remote", "origin", timeout=TIEMPO_RED).stdout
    return bool(local) and local in remoto


def configurar(memoria, clon, remoto, config, proyecto="principal"):
    """Clona el repo privado, mezcla la memoria local y enlaza la carpeta de memoria.

    Es idempotente: una segunda corrida no repite ni rompe nada.
    """
    memoria, clon, config = Path(memoria), Path(clon), Path(config)
    if not clon.exists():
        rama = rama_principal(remoto)
        clon.mkdir(parents=True)
        git(clon, "init", "-q")
        git(clon, "symbolic-ref", "HEAD", "refs/heads/" + rama)
        git(clon, "remote", "add", "origin", remoto)
        git(clon, "fetch", "-q", "origin", timeout=TIEMPO_RED)
        if git(clon, "rev-parse", "--verify", "-q", "origin/" + rama).returncode == 0:
            git(clon, "checkout", "-q", "-B", rama, "origin/" + rama)
    elif git(clon, "remote", "get-url", "origin").stdout.strip() != remoto:
        # remove + add (no set-url): olvida lo que ya estaba subido al repo anterior.
        git(clon, "remote", "remove", "origin")
        git(clon, "remote", "add", "origin", remoto)
        git(clon, "branch", "-M", rama_principal(remoto))
    _enlazar(memoria, clon / "memoria" / proyecto)
    avisos = _commit_y_subir(clon, "memoria: configura la memoria maestra")
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps({"remoto": remoto, "clon": str(clon),
                                  "memoria": str(memoria)}, indent=2) + "\n", encoding="utf-8")
    return avisos


def enlazar_proyecto(cwd, clon, base=None):
    """Enlaza la memoria del proyecto `cwd` con el repo privado (crea su carpeta si falta)."""
    destino = Path(clon) / "memoria" / slug_proyecto(cwd)
    _enlazar(carpeta_memoria(cwd, base), destino)


def sincronizar(clon):
    """Sube los cambios de la memoria al repo privado (si los hay). Devuelve los avisos."""
    clon = Path(clon)
    if not (clon / ".git").exists():
        return []
    return _commit_y_subir(clon, "memoria: actualiza")


def ruta_aviso():
    """Aviso pendiente para el usuario, junto a la configuración."""
    return config_path().with_name("memoria-maestra-aviso.txt")


def texto_aviso(avisos):
    return "Memoria maestra: " + " ".join(avisos)


def guardar_aviso(avisos):
    """Guarda el aviso para repetirlo al abrir la próxima sesión; sin avisos, lo borra."""
    ruta = ruta_aviso()
    if avisos:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto_aviso(avisos) + "\n", encoding="utf-8")
    else:
        for archivo in (ruta, ruta.with_suffix(".visto")):
            if archivo.exists():
                archivo.unlink()


def tomar_aviso():
    """Lee y borra el aviso pendiente. '' si no hay."""
    ruta = ruta_aviso()
    try:
        texto = ruta.read_text(encoding="utf-8").strip()
        ruta.unlink()
    except OSError:
        return ""
    return ("Dile esto al usuario al empezar, tal cual y en una frase: " + texto) if texto else ""


def traer(clon):
    """Trae los últimos cambios del repo privado al empezar."""
    clon = Path(clon)
    if (clon / ".git").exists():
        git(clon, "pull", "-q", "--ff-only", "origin", "HEAD", timeout=TIEMPO_RED)


# Claude Code entrega como mucho 10,000 caracteres por hook: si te pasas, el modelo solo ve
# los primeros 2,000 y la ruta de un archivo, y nadie le pide que lo lea.
TOPE_CONTEXTO = 9500
TOPE_GIT = 1500
HORAS_VIEJO = 12  # al compactar, un handoff sin tocar en este tiempo se pide de nuevo
PIDE_HANDOFF = (
    "Actualiza handoff.md, en la carpeta de memoria de este proyecto, al terminar cada bloque "
    "de trabajo y al cerrar la sesión: qué pidió el usuario, qué se hizo, qué quedó verificado, "
    "decisiones y qué sigue. Guarda solo el estado actual, con lo nuevo arriba y menos de 8,000 "
    "caracteres; lo terminado pasa a handoff-historial.md."
)
ACTUALIZA_YA = (
    "ANTES DE SEGUIR: la conversación se acaba de compactar y el handoff no está al día. "
    "Escribe ahora handoff.md con lo que sabes por el resumen y por el hilo literal, y después "
    "continúa con lo que estabas haciendo, sin pedir permiso."
)


def ruta_handoff(cwd, base=None):
    return carpeta_memoria(cwd, base) / "handoff.md"


def resumen_git(cwd):
    """Estado de git del proyecto: rama, últimos commits y cambios sin commitear. '' si no hay git."""
    if git(cwd, "rev-parse", "--is-inside-work-tree").returncode != 0:
        return ""
    rama = git(cwd, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    commits = git(cwd, "log", "-5", "--format=- %h %s").stdout.strip()
    cambios = git(cwd, "status", "--short").stdout.strip()
    partes = ["Rama: %s" % rama, "", "Últimos commits:", commits or "(ninguno)"]
    if cambios:
        partes += ["", "Cambios sin commitear:", cambios]
    return "\n".join(partes) + "\n"


def escribir_handoff_auto(cwd, base=None):
    """Guarda el estado de git en handoff-auto.md. Sin cambios no reescribe el archivo."""
    texto = resumen_git(cwd)
    if not texto:
        return
    destino = carpeta_memoria(cwd, base) / "handoff-auto.md"
    if destino.exists() and destino.read_text(encoding="utf-8") == texto:
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")


def _largo(texto):
    """Caracteres como los cuenta Claude Code (UTF-16: un emoji vale dos)."""
    return len(texto.encode("utf-16-le")) // 2


def _principio(texto, tope):
    return texto.encode("utf-16-le")[:max(tope, 0) * 2].decode("utf-16-le", "ignore")


def _final(texto, tope):
    datos = texto.encode("utf-16-le")
    return datos[max(len(datos) - max(tope, 0) * 2, 0):].decode("utf-16-le", "ignore")


def extracto(texto, tope):
    """`texto` si cabe; si no, su principio y su final, y qué líneas faltan en medio.

    Van los dos extremos porque unos proyectos anotan lo nuevo arriba y otros abajo.
    """
    if _largo(texto) <= tope:
        return texto
    libre = tope - 100  # lo que ocupa la marca de en medio
    cabeza = _principio(texto, libre * 6 // 10)
    cabeza = cabeza.rpartition("\n")[0] or cabeza
    cola = _final(texto, libre * 4 // 10)
    cola = cola.partition("\n")[2] or cola
    desde = min(cabeza.count("\n") + 2, texto.count("\n") + 1)
    hasta = max(texto.count("\n") - cola.count("\n"), desde)
    return "%s\n\n[… faltan las líneas %d a %d de handoff.md …]\n\n%s" % (cabeza, desde, hasta, cola)


def horas_sin_actualizar(ruta):
    """Horas desde el último cambio. En un clon la fecha del archivo es la de la descarga: manda git."""
    cuando = ruta.stat().st_mtime
    if git(ruta.parent, "status", "--porcelain", "--", ruta.name).stdout.strip() == "":
        fecha = git(ruta.parent, "log", "-1", "--format=%ct", "--", ruta.name).stdout.strip()
        if fecha.isdigit():
            cuando = int(fecha)
    return max(time.time() - cuando, 0) / 3600


def texto_inicio(cwd, base=None, compactado=False, tope=TOPE_CONTEXTO):
    """Lo que Claude lee al abrir o tras compactar: handoff y estado de git, siempre bajo `tope`."""
    manual = ruta_handoff(cwd, base)
    auto = carpeta_memoria(cwd, base) / "handoff-auto.md"
    escrito = manual.read_text(encoding="utf-8") if manual.exists() else ""
    estado = auto.read_text(encoding="utf-8") if auto.exists() else ""
    if not (escrito or estado or compactado):
        return ""
    avisos = []
    horas = horas_sin_actualizar(manual) if escrito else None
    largo = _largo(escrito)
    if compactado and (horas is None or horas >= HORAS_VIEJO or largo > TOPE_CONTEXTO):
        avisos.append(ACTUALIZA_YA)
    if horas is not None and horas >= 48:
        avisos.append("Ojo: handoff.md lleva %d días sin actualizarse; comprueba con git y con el "
                      "código antes de fiarte de él." % (horas // 24))
    if largo > TOPE_CONTEXTO - 2500:
        avisos.append("handoff.md mide %d caracteres y aquí puede no caber entero. Está en %s : lee "
                      "las líneas que falten si tu tarea depende de ellas, y déjalo en menos de 8,000 "
                      "pasando lo terminado a handoff-historial.md, sin borrar nada." % (largo, manual))
    avisos.append(PIDE_HANDOFF)
    partes = ["\n\n".join(avisos)]
    if estado:
        if _largo(estado) > TOPE_GIT:
            estado = _principio(estado, TOPE_GIT) + "\n[… recortado; usa git status]"
        partes.append("Estado de git al cierre (handoff-auto.md):\n" + estado)
    if escrito:
        titulo = "Handoff de la sesión anterior (handoff.md):\n"
        usado = sum(_largo(p) + 2 for p in partes) + len(titulo)
        partes.insert(1, titulo + extracto(escrito, tope - usado))
    return "\n\n".join(partes)


def leer_config():
    try:
        return json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _leer_datos():
    try:
        return json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return {}


def _emitir(contexto):
    if contexto:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": contexto}}))


def modo_inicio():
    datos = _leer_datos()
    cwd = datos.get("cwd") or os.getcwd()
    cfg = leer_config()
    if cfg is None:
        previo = PREGUNTA
    else:
        traer(cfg.get("clon", ""))
        enlazar_proyecto(cwd, cfg.get("clon", ""))
        previo = _principio(tomar_aviso() or "", 2000)
    texto = texto_inicio(cwd, compactado=datos.get("source") == "compact",
                         tope=TOPE_CONTEXTO - _largo(previo) - 2)
    _emitir("\n\n".join(x for x in [previo, texto] if x))


def aviso_sin_ver():
    """El aviso que dejó la última subida, solo la primera vez. '' si no hay o ya se enseñó."""
    visto = ruta_aviso().with_suffix(".visto")
    try:
        texto = ruta_aviso().read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    if visto.exists() and visto.read_text(encoding="utf-8").strip() == texto:
        return ""
    visto.write_text(texto + "\n", encoding="utf-8")
    return texto


def lanzar_separado(cmd):
    """Lanza `cmd` desligado de esta sesión y sin esperarlo."""
    if os.environ.get("MEMORIA_MAESTRA_NO_LANZAR"):  # solo para las pruebas
        return
    opciones = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL, "close_fds": True, "cwd": str(Path.home())}
    if os.name == "nt":
        opciones["creationflags"] = (getattr(subprocess, "DETACHED_PROCESS", 0x8)
                                     | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
    else:
        opciones["start_new_session"] = True
    subprocess.Popen(cmd, **opciones)


def modo_fin(datos=None):
    datos = _leer_datos() if datos is None else datos
    cwd = datos.get("cwd") or os.getcwd()
    texto = aviso_sin_ver()
    if texto:
        print(json.dumps({"systemMessage": texto}))
    lanzar_separado([sys.executable, os.path.abspath(__file__), "subir", "--cwd", cwd])


def modo_subir(cwd, espera=ESPERA_SUBIDA, dormir=time.sleep):
    """Anota el estado de git y sube la memoria. Con otra subida en marcha solo deja la marca
    `pendiente`: la que está en marcha da otra vuelta y se lleva también estos cambios."""
    escribir_handoff_auto(cwd)
    cfg = leer_config()
    if cfg is None:
        return
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import al_dia  # su cerrojo ya sirve para Windows y se da por muerto solo

    carpeta = config_path().with_name("memoria-maestra-subida")
    carpeta.mkdir(parents=True, exist_ok=True)
    pendiente = carpeta / "pendiente"
    pendiente.touch()
    if not al_dia.tomar_cerrojo(carpeta, time.time()):
        return
    try:
        while pendiente.exists():
            dormir(espera)
            (carpeta / "cerrojo").write_text(str(time.time()))  # sigue vivo: no darlo por muerto
            pendiente.unlink()
            guardar_aviso(sincronizar(cfg.get("clon", "")))
    finally:
        al_dia.soltar_cerrojo(carpeta)


def modo_configurar(argumentos):
    cwd = os.getcwd()
    memoria = Path(argumentos.memoria) if argumentos.memoria else carpeta_memoria(cwd)
    clon = CLON_POR_OMISION
    if not argumentos.aplicar:
        print("Plan (no se cambia nada sin --aplicar):")
        if argumentos.remoto:
            print("  1. Usar el repo que indicaste (tiene que existir y ser privado).")
        else:
            print("  1. Crear el repo privado %s en tu cuenta de GitHub (si no existe). Para "
                  "Azure DevOps, GitLab u otro: --remoto <URL> --confirmo-privado." % NOMBRE_REPO)
        print("  2. Clonarlo en %s." % clon)
        print("  3. Mezclar la memoria de %s y enlazar la carpeta." % memoria)
        print("  4. Subir la memoria al repo privado.")
        return 0
    remoto = argumentos.remoto
    if remoto:
        if url_con_clave(remoto):
            print("Error: la URL lleva una contraseña, un token o parámetros y quedaría "
                  "guardada en texto plano. Quítala y deja que git pida el acceso (gestor de credenciales o SSH).")
            return 1
        if not argumentos.confirmo_privado:
            print("Error: no puedo comprobar si ese repo es privado. Revísalo y repite el "
                  "comando con --confirmo-privado.")
            return 1
    else:
        login = subprocess.run(["gh", "api", "user", "-q", ".login"], capture_output=True,
                               text=True).stdout.strip()
        if not login:
            print("Falta iniciar sesión en GitHub: corre `gh auth login` y vuelve a intentar.")
            return 1
        slug = "%s/%s" % (login, NOMBRE_REPO)
        if subprocess.run(["gh", "repo", "view", slug], capture_output=True).returncode != 0:
            r = subprocess.run(["gh", "repo", "create", slug, "--private", "--description",
                                "Memoria de Claude Code (privada)"], capture_output=True, text=True)
            if r.returncode != 0:
                print("No pude crear el repo privado: " + r.stderr.strip())
                return 1
        remoto = "https://github.com/%s.git" % slug
    acceso = _correr(["git", "ls-remote", remoto], TIEMPO_ACCESO)
    if acceso.returncode != 0:
        print("Error: no pude entrar al repo; no cambié nada. Revisa la URL y tu acceso con "
              "`git ls-remote <URL>`. " + acceso.stderr.strip()[:300])
        return 1
    for aviso in configurar(memoria, clon, remoto, config_path()):
        print("Aviso: " + aviso)
    if not _todo_subido(clon):
        print("Memoria maestra sin terminar: la carpeta quedó enlazada, pero falta subir.")
        return 1
    print("Memoria maestra lista: %s (privado). Carpeta enlazada: %s" % (clon, memoria))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Memoria maestra privada de Claude Code.")
    sub = p.add_subparsers(dest="modo", required=True)
    sub.add_parser("inicio")
    sub.add_parser("fin")
    s = sub.add_parser("subir")
    s.add_argument("--cwd", default=None)
    s.add_argument("--espera", type=float, default=ESPERA_SUBIDA)
    c = sub.add_parser("configurar")
    c.add_argument("--aplicar", action="store_true")
    c.add_argument("--memoria", default=None, help="carpeta de memoria a enlazar")
    c.add_argument("--remoto", default=None, help="URL de un repo privado ya existente (GitHub, Azure DevOps, GitLab…)")
    c.add_argument("--confirmo-privado", action="store_true",
                   help="confirmas que el repo de --remoto es privado")
    a = p.parse_args(argv)
    try:
        if a.modo == "inicio":
            modo_inicio()
        elif a.modo == "fin":
            modo_fin()
        elif a.modo == "subir":
            modo_subir(a.cwd or os.getcwd(), a.espera)
        else:
            return modo_configurar(a)
    except SystemExit:
        raise
    except Exception as e:  # nunca frenar el trabajo por un fallo propio
        if a.modo == "configurar":
            print("Error: %s" % e)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
