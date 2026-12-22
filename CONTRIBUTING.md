# Cómo contribuir

Gracias por tu interés. Este repo es configuración personal publicada para que
otros la reusen: los cambios se revisan para que no entre nada privado.

## Antes de empezar

1. Activa los hooks de git una vez en tu clon:
   ```bash
   git config core.hooksPath .githooks
   ```
   Sin este paso no corren la revisión de privacidad ni `gitleaks` en tus commits
   y pushes. Una prueba (`pruebas/test_githooks_activos.py`) falla con este mismo
   comando si en tu clon no está activado; en CI se salta.
2. Instala `gitleaks` (`brew install gitleaks`) y Python 3.
3. Crea la lista de términos privados en
   `../claude-code-entorno-privado/terminos-privados.txt`, junto al clon (o di
   dónde está con `ENTORNO_TERMINOS_PRIVADOS`): un nombre de cliente, empresa o
   teléfono por línea. Sin ese archivo los hooks no dejan hacer commit ni push.
   Si no tienes nada que proteger, basta un archivo vacío.

## Flujo

1. **Prueba primero.** Todo cambio de comportamiento lleva una prueba que falla
   antes del cambio (`pruebas/`). Los cambios solo de documentación no la necesitan.
2. **Corre las pruebas:**
   ```bash
   python3 -m unittest discover -s pruebas
   ```
3. **Revisa privacidad y secretos:** `./exportar.sh` (sin `--aplicar` no escribe
   nada). Si todo está en orden, los hooks y el CI hacen lo mismo en cada commit,
   push y pull request.
4. **Versión:** sube el número en `VERSION` (parche para arreglos, menor para algo
   nuevo, mayor si obliga a quien lo usa a hacer algo) y anota el cambio arriba de
   `CHANGELOG.md` con `## x.y.z — AAAA-MM-DD`. Si cambias un mod, sube también la suya.
5. **Commit:** convenciones de `claude/rules/git.md` (Conventional Commits en español,
   con la línea `Co-Authored-By` si lo escribe Claude Code).
6. **Pull request:** describe qué cambia y cómo lo probaste. El CI debe quedar en
   verde (Linux y Windows).

## Qué no se acepta

- Datos personales, rutas de usuario, claves, correos o nombres de clientes.
- Skills, plugins o hooks sin revisar su código.
- Cambios que obliguen a un Mac específico (las pruebas deben pasar en cualquier Mac).

## Hooks y procesos

En Windows de empresa cada proceso nuevo cuesta cerca de 1 s por los antivirus (en Linux,
menos de 0,05 s), y Claude Code lanza los hooks cientos de veces por hora en cada sesión.
Diseña pensando en eso (medición en [la guía de uso](docs/GUIA-DE-USO.md#10-rendimiento-en-windows)):

1. **Presupuesto: como máximo 1 proceso por llamada a herramienta**, sumando todos los
   hooks. Antes de agregar uno, cuenta los procesos que lanza (también intérpretes y
   lanzadores) y anótalo en el PR. Lo vigila `pruebas/test_presupuesto_procesos.py`.
2. **Nada con matcher `*`** salvo que sea indispensable.
3. **Prefiere un mod a un hook de comando.** Un mod corre dentro de Claude y no lanza
   procesos (`jev-reintento` pasó de hook de Python a mod).
4. **Un solo intérprete por evento.** Varios guardias del mismo evento se juntan en un
   despachador: `guardias.py` (PreToolUse) y `contexto-sesion.py` (cada mensaje y al abrir
   la sesión).
5. **Nada de `py -3`** si se puede evitar: el lanzador de Windows abre dos procesos.
6. **Tope de tiempo propio** en todo lo que lance programas: `subprocess.run(..., timeout=...)`
   en Python y `/usr/bin/timeout -k 1 N` en bash (ruta fija, para no tomar el `timeout.exe`
   de Windows). Con git, además `GIT_TERMINAL_PROMPT=0` y `GIT_OPTIONAL_LOCKS=0`.
7. **Salida a archivos temporales, no a tuberías**, en procesos hijos que pueden tardar.
8. **Si quitas un hook o lo conviertes en mod**, agrégalo a `HOOKS_RETIRADOS` (o a
   `HOOKS_RETIRADOS_EN`, si es solo de algunos eventos) en `herramientas/fusionar_settings.py`:
   así las instalaciones existentes dejan de correrlo.
9. **Archivos temporales:** nunca `mktemp` + `mv` sin limpieza; si el proceso se corta, el
   temporal queda para siempre.

En cuentas de organización, el plugin de seguridad de la organización se salta los hooks
`classic.*`, `prompt.compose` y `session.append` de los mods de usuario; sí corren
`tool.call`, `prompt.submit`, `turn.*`, `agent.spawn`, `session.start` y `session.measure`.
Diseña sobre los que sí corren y documenta lo que se pierde.

## Mods

Cada mod vive en `mods/<nombre>/` con su propio README, sus pruebas y su
`.claude-plugin/plugin.json`. Pruébalo con `claude plugin test mods/<nombre>`.
