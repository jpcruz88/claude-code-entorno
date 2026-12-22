# Mantenimiento y contribución

> Exportar desde la Mac principal, privacidad, pruebas y CI.

[← Volver al README](../README.md)

## Mantenerlo al día

En la **Mac principal**, cuando cambie algo de la configuración:

```bash
cd claude-code-entorno
./exportar.sh            # muestra qué cambiaría; no escribe nada en el repo
./exportar.sh --aplicar  # escribe los cambios y corre pruebas, privacidad y gitleaks
git diff                 # revisar qué cambió
git add -A && git commit -m "Actualiza la configuración" && git push
```

Sin `--aplicar`, la exportación corre en una copia temporal y solo te enseña las
diferencias. Así no se pisa un cambio hecho a mano sin revisarlo.

En las **otras computadoras**:

```bash
git pull
./instalar.sh                                   # Mac / Linux
powershell -ExecutionPolicy Bypass -File .\instalar.ps1   # Windows
```

(o pedirle a Claude Code: «Actualiza mi entorno de Claude Code siguiendo el
AGENTS.md de ~/claude-code-entorno»).

### Qué hace `exportar.sh`

Sin `--aplicar` hace solo los pasos 1 y 2 en una copia y muestra las diferencias.
Con `--aplicar` hace todo lo siguiente sobre el repo real.

1. Lee (sin modificar nada) `~/.claude/settings.json`, las reglas, la lista de
   skills usadas (solo la clave `skillUsage` de `~/.claude.json`) y
   `~/.agents/.skill-lock.json`.
2. Aplica las **listas de permitidos** de `herramientas/filtros.json` (claves y
   hooks de settings, reglas y skills) y reescribe `claude/settings.base.json`,
   `claude/rules/` y `skills/lista.json`. Lo que no esté en esas listas no sale, y
   las reglas o skills nuevas solo se avisan. No borra nada ni toca el resto del
   repo (README, `AGENTS.md`, `CLAUDE.md`, instaladores, pruebas).
3. Comprueba **sin credenciales** que cada repositorio de origen de las skills sea
   público y conserve su nombre; si no, termina con error.
4. Compara el hook y la línea de estado de la Mac con los del repo y avisa si
   difieren. El repo guarda versiones **portables** (funcionan en Windows), así que
   esos dos no se sobrescriben: un cambio en ellos se hace en el repo.
5. Corre las pruebas, **gitleaks** (archivos actuales y todo el historial, con
   `--log-opts=--all`) y una búsqueda propia de datos privados
   (`herramientas/revisar_privacidad.py`) en el contenido y los nombres de los
   archivos, el historial y los mensajes de commit: rutas personales, discos,
   claves (`sk-`, `ghp_`…), `CONTEXT7_API_KEY=` con valor, IPs, correos,
   teléfonos y la lista de términos privados. También exige que el autor y el
   committer de cada commit sean la identidad acordada (la de
   `git config --local user.name/user.email` del repo). Si encuentra algo,
   **termina con error**.

La lista de términos privados (nombres de clientes, teléfono…) **no está en el
repo**, porque sería publicarlos: vive en
`../claude-code-entorno-privado/terminos-privados.txt`, junto al repo, o donde
diga la variable `ENTORNO_TERMINOS_PRIVADOS`. Un término por línea.
Los hooks de git (`pre-commit` y `pre-push`) **no dejan hacer commit ni push sin
ella**: una copia del repo sin la lista solo revisaba patrones genéricos y así se
publicó un nombre privado. Si tienes varias copias, enlaza la carpeta junto a
cada una (`ln -s`) en vez de duplicar la lista.


## Privacidad

Este repo es **público**. Nunca debe tener claves, tokens, rutas con nombres de
usuario, IPs, nombres de equipos o clientes, ni contenido de memorias de
proyecto. Para cuidarlo:

- La exportación usa **listas de lo permitido** para todo lo que sale de la Mac:
  claves y hooks de settings, plugins (`plugins.txt`), reglas y skills. Lo que no
  esté en esas listas se queda fuera; las reglas y skills nuevas solo se avisan.
- Las skills solo se aceptan si su repositorio es público sin credenciales.
- `exportar.sh` no deja terminar si gitleaks o la revisión propia encuentran algo
  (contenido, nombres de archivo, historial, mensajes, autor y committer).
- Las claves van como variables de entorno en cada computadora
  (`${CONTEXT7_API_KEY}` en la plantilla).
- La revisión de autor y committer acepta el correo acordado aunque el nombre de
  usuario de git sea otro (commits viejos hechos desde otra computadora).
- Los hooks de `.githooks/` revisan privacidad y gitleaks antes de cada commit y
  push. Actívalos una vez por clon:

  ```bash
  git config core.hooksPath .githooks
  ```

- Ver también `SECURITY.md` (cómo reportar una vulnerabilidad).

## Pruebas y CI

```bash
python3 -m unittest discover -s pruebas -v
```

En cada push a `main` y en cada pull request, GitHub Actions (`.github/workflows/ci.yml`) corre:

- **Linux:** las pruebas, la revisión de datos privados, gitleaks sobre el historial
  y el árbol de trabajo, y `claude plugin validate` del marketplace y de cada mod.
- **Windows:** PSScriptAnalyzer sobre `instalar.ps1` y las pruebas que aplican a
  Windows.

Guía de uso del día a día: [`docs/GUIA-DE-USO.md`](GUIA-DE-USO.md). Cómo
contribuir: [`CONTRIBUTING.md`](../CONTRIBUTING.md). Cambios: [`CHANGELOG.md`](../CHANGELOG.md).

Prueban el hook (casos permitidos y bloqueados en Bash y PowerShell), la línea de
estado (con un JSON como el que manda Claude Code), la fusión de settings, la
exportación, la revisión de privacidad y los instaladores en modo no interactivo:
`instalar.sh` se corre de verdad con `HOME` en una carpeta temporal y un `claude`
de mentira (sin internet ni tocar tu configuración); el paso de herdr se prueba
igual, con `herdr` y `npx` de mentira (`pruebas/test_herdr.py`); el paso de Stats,
con `brew`, `defaults`, `osascript` y `open` de mentira (así no tocan tus
preferencias); `terminal/terminal.sh` se carga en zsh y bash con herramientas de
mentira (`pruebas/test_terminal.py`); `conectar.sh` y su asistente, con `ssh`,
`ssh-keygen`, `ssh-copy-id`, `dns-sd` y `herdr` de mentira (no se conecta a
ninguna Mac ni crea llaves reales, `pruebas/test_conectar.py`); `universal-control.sh`,
con `ssh`, `log`, `defaults`, `osascript`, `launchctl` y otros comandos de mentira (no
toca tu configuración ni se conecta a ninguna Mac, `pruebas/test_universal_control.py`);
en los `.sh` se revisa que ninguna variable quede pegada a «», tildes o eñes, que el bash de
macOS lee mal en una terminal con UTF-8 (`pruebas/test_scripts_shell.py`); y de
`instalar.ps1` se revisa que conserve el BOM y los finales CRLF. No necesitan
instalar nada; las de la línea de estado necesitan `bash` y `jq`, y las de
`instalar.sh` se omiten en Windows o si falta alguno de los programas que
instalaría.

## Estructura

```
├── AGENTS.md / CLAUDE.md          instrucciones para el agente que instala
├── instalar.sh / instalar.ps1     instaladores (Mac-Linux / Windows)
├── exportar.sh                    muestra o aplica la exportación desde la Mac principal (--aplicar)
├── .githooks/                     hooks de git: privacidad y gitleaks antes de commit y push
├── .github/workflows/ci.yml       CI: pruebas, privacidad, gitleaks y PSScriptAnalyzer
├── docs/GUIA-DE-USO.md            cómo usar el entorno día a día
├── SECURITY.md / CONTRIBUTING.md  seguridad y cómo contribuir
├── CHANGELOG.md                   cambios del repo
├── conectar.sh                    asistente para controlar el herdr de otra Mac (SSH)
├── universal-control.sh           revisa si dos Mac pueden usar Universal Control y avisa si falla
├── plugins.txt                    plugins a instalar
├── mods/                          mods de Claude Code (plugins propios, con pruebas)
├── .claude-plugin/marketplace.json marketplace de este repo (lista los mods)
├── claude/
│   ├── settings.base.json         ajustes genéricos
│   ├── statusline.sh              línea de estado
│   ├── hooks/guardias.py          corre guard-kill, guard-rm y guard-fable
│   ├── themes/kanagawa.json       tema de Claude Code
│   ├── rules/                     reglas globales
│   └── commands/                  comandos propios (por ejemplo /go-modelos)
├── skills/lista.json              skills y su origen
├── mcp/                           plantillas de servidores MCP
├── git/gitignore_global           gitignore global
├── herdr/                         config de herdr y plugins de herdr (Telegram)
├── ghostty/config                 config de Ghostty (con {{RUTA_HERDR}})
├── nvim/                          config de Neovim (LazyVim con el tema Kanagawa)
├── terminal/terminal.sh           eza, bat, zoxide, fzf y atuin para zsh y bash
├── terminal/cl                    atajo cl: Claude Code sin pedir permisos
├── opencode/                      OpenCode como respaldo: aliases cl-go/cl-or y su script
├── local-services-panel/          página que muestra todo lo que corre en la máquina
├── herramientas/                  scripts de apoyo (fusión, exportación, privacidad)
└── pruebas/                       pruebas automáticas
```

## Auditoría quincenal

`python3 herramientas/auditoria.py` junta el estado del repo y del entorno y pide a Claude
(Sonnet, sin herramientas) un informe de lo que falta. Queda en `~/.claude/auditoria/` y
gasta cupo de tu cuenta. No viene activada. En Mac, `--programar` la corre los días 1 y 15
y avisa al terminar.

Cuando sale una versión nueva, la elección de modelo sigue sola porque va por familia
(`haiku`, `sonnet`, `opus`, `fable`). El esfuerzo no: `modelSettings` lo fija por versión.
La auditoría avisa de los modelos usados sin esfuerzo configurado y de familias que el
guardián no conoce.
