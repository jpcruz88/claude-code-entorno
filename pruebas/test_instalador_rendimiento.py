"""Piezas del instalador pensadas para equipos Windows de empresa y para instalaciones viejas.

- gomodel: si Windows no deja crear el enlace simbólico (WinError 1314), se copia el archivo.
- ~/.claude/jev: carpeta privada (0700); el tablero no puede crearla así porque la API de
  mods no acepta permisos.
- Caché de plugins: se borran las versiones viejas de cada mod (había 7 del tablero).
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import instalar_comun  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.inst = instalar_comun.Instalador.__new__(instalar_comun.Instalador)
        self.inst.simular = False
        self.inst.home = self.dir
        self.inst.claude_dir = self.dir / ".claude"
        self.avisos = []
        self.inst.info = lambda *a, **k: None
        self.inst.aviso = self.avisos.append


class EnlaceOCopia(Base):
    def setUp(self):
        super().setUp()
        self.origen = self.dir / "origen" / "gomodel"
        self.origen.parent.mkdir()
        self.origen.write_text("#!/bin/sh\necho hola\n")
        self.enlace = self.dir / ".local" / "bin" / "gomodel"

    @unittest.skipIf(os.name == "nt", "crear enlaces en Windows pide permisos")
    def test_enlaza_cuando_se_puede(self):
        self.inst.enlazar_o_copiar(self.origen, self.enlace)
        self.assertTrue(self.enlace.is_symlink())
        self.assertEqual(self.avisos, [])

    def test_copia_cuando_el_sistema_no_deja_enlazar(self):
        with mock.patch.object(Path, "symlink_to", side_effect=OSError(1314, "sin privilegio")):
            self.inst.enlazar_o_copiar(self.origen, self.enlace)
        self.assertFalse(self.enlace.is_symlink())
        self.assertEqual(self.enlace.read_text(), self.origen.read_text())
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("copi", self.avisos[0].lower())

    def test_sustituye_un_enlace_o_copia_anterior(self):
        self.enlace.parent.mkdir(parents=True)
        self.enlace.write_text("viejo")
        self.inst.enlazar_o_copiar(self.origen, self.enlace)
        self.assertEqual(self.enlace.read_text(), self.origen.read_text())


@unittest.skipIf(os.name == "nt", "los permisos 0700 son de POSIX")
class CarpetaJev(Base):
    def test_se_crea_con_0700(self):
        self.inst.carpeta_jev()
        self.assertEqual((self.dir / ".claude" / "jev").stat().st_mode & 0o777, 0o700)

    def test_endurece_una_carpeta_existente(self):
        jev = self.dir / ".claude" / "jev"
        jev.mkdir(parents=True)
        jev.chmod(0o755)
        self.inst.carpeta_jev()
        self.assertEqual(jev.stat().st_mode & 0o777, 0o700)

    def test_en_simulacion_no_crea_nada(self):
        self.inst.simular = True
        self.inst.carpeta_jev()
        self.assertFalse((self.dir / ".claude" / "jev").exists())


class CacheDeMods(Base):
    def preparar(self, version_actual, viejas):
        repo = self.dir / "repo"
        meta = repo / "mods" / "tablero" / ".claude-plugin"
        meta.mkdir(parents=True)
        (meta / "plugin.json").write_text(json.dumps({"name": "tablero", "version": version_actual}))
        cache = self.dir / ".claude" / "plugins" / "cache" / "claude-code-entorno" / "tablero"
        for v in [version_actual] + viejas:
            (cache / v).mkdir(parents=True)
            (cache / v / "x.txt").write_text(v)
        return repo, cache

    def test_borra_las_versiones_viejas_y_deja_la_actual(self):
        repo, cache = self.preparar("1.11.0", ["1.9.0", "1.10.0"])
        with mock.patch.object(instalar_comun, "REPO", repo):
            self.inst.limpiar_cache_mods()
        self.assertEqual([p.name for p in cache.iterdir()], ["1.11.0"])

    def test_si_falta_la_actual_no_borra_nada(self):
        repo, cache = self.preparar("1.11.0", ["1.9.0"])
        import shutil
        shutil.rmtree(str(cache / "1.11.0"))
        with mock.patch.object(instalar_comun, "REPO", repo):
            self.inst.limpiar_cache_mods()
        self.assertEqual([p.name for p in cache.iterdir()], ["1.9.0"])

    def test_sin_cache_no_falla(self):
        repo = self.dir / "repo"
        (repo / "mods").mkdir(parents=True)
        with mock.patch.object(instalar_comun, "REPO", repo):
            self.inst.limpiar_cache_mods()

    def test_en_simulacion_no_borra(self):
        repo, cache = self.preparar("1.11.0", ["1.9.0"])
        self.inst.simular = True
        with mock.patch.object(instalar_comun, "REPO", repo):
            self.inst.limpiar_cache_mods()
        self.assertEqual(len(list(cache.iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
