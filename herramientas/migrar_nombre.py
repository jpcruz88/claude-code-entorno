"""Pasa una instalación del nombre anterior del entorno al actual: exoesqueleto.

Mueve ~/.config y los registros, corrige las rutas en los perfiles de la terminal y cambia la
etiqueta de las tareas programadas. Lo corre el instalador; sin nada viejo, no hace nada.
El marketplace de los mods lo migra `instalar_comun.py`.
"""
import os
import plistlib
import shutil
from pathlib import Path

VIEJO, NUEVO = "claude-code-entorno", "exoesqueleto"
# Solo se cambian estas formas: el resto de las líneas del usuario no se toca.
FRASES = (".config/", ".config\\", "Herramientas de terminal de ", "permisos (")
CARPETAS = ((".config",), ("Library", "Logs"))


def _mover(origen, destino, simular, informar):
    """Mueve el contenido de `origen` a `destino` sin pisar lo que ya esté allí."""
    if not origen.is_dir():
        return
    informar("%s %s → %s" % ("[simular] movería" if simular else "movido:", origen, destino))
    if simular:
        return
    destino.mkdir(parents=True, exist_ok=True)
    for archivo in origen.iterdir():
        if not (destino / archivo.name).exists():
            shutil.move(str(archivo), str(destino / archivo.name))
    if not any(origen.iterdir()):
        origen.rmdir()


def _perfil(ruta, simular, informar):
    if not ruta.is_file():
        return
    datos = ruta.read_bytes()
    nuevos = datos
    for frase in FRASES:
        nuevos = nuevos.replace((frase + VIEJO).encode(), (frase + NUEVO).encode())
    if nuevos == datos:
        return
    informar("%s %s" % ("[simular] corregiría" if simular else "corregido:", ruta))
    if not simular:
        ruta.write_bytes(nuevos)


def _ruta_nueva(texto, repo):
    for guion in ("herramientas/auditoria.py", "universal-control.sh"):
        if texto.endswith("/" + guion):
            return str(Path(repo) / guion)
    return texto.replace(VIEJO, NUEVO)


def _cambiar(valor, repo):
    if isinstance(valor, str):
        return _ruta_nueva(valor, repo)
    if isinstance(valor, list):
        return [_cambiar(v, repo) for v in valor]
    if isinstance(valor, dict):
        return {k: _cambiar(v, repo) for k, v in valor.items()}
    return valor


def _tareas(home, repo, simular, launchctl, correr, informar):
    for plist in sorted((home / "Library" / "LaunchAgents").glob("*%s*.plist" % VIEJO)):
        if plist.name.startswith("._"):
            continue
        destino = plist.with_name(plist.name.replace(VIEJO, NUEVO))
        informar("%s la tarea %s → %s" % ("[simular] cambiaría" if simular else "cambiada",
                                          plist.stem, destino.stem))
        if simular:
            continue
        datos = _cambiar(plistlib.loads(plist.read_bytes()), repo)
        destino.write_bytes(plistlib.dumps(datos))
        if launchctl:
            dominio = "gui/%d" % os.getuid()
            correr([launchctl, "bootout", "%s/%s" % (dominio, plist.stem)])
            correr([launchctl, "bootstrap", dominio, str(destino)])
        plist.unlink()


def migrar(home, repo, perfiles=(), simular=False, launchctl=None, correr=None, informar=print):
    home = Path(home)
    for partes in CARPETAS:
        base = home.joinpath(*partes)
        _mover(base / VIEJO, base / NUEVO, simular, informar)
    for perfil in [home / ".zshrc", home / ".bashrc", *map(Path, perfiles)]:
        _perfil(perfil, simular, informar)
    _tareas(home, repo, simular, launchctl, correr, informar)
