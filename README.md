<div align="center">

# Exoesqueleto

**Claude pone la inteligencia; esto le da fuerza, protección y sensores.**

**Mi entorno completo de [Claude Code](https://code.claude.com), listo para instalar en cualquier computadora con un solo comando.**

Reglas · hooks · mods · línea de estado · skills · servidores MCP · terminal · memoria

[![CI](https://github.com/jpcruz88/claude-code-entorno/actions/workflows/ci.yml/badge.svg)](https://github.com/jpcruz88/claude-code-entorno/actions/workflows/ci.yml)
[![Versión](https://img.shields.io/github/v/release/jpcruz88/claude-code-entorno?label=versi%C3%B3n)](CHANGELOG.md)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)
![Plataformas](https://img.shields.io/badge/plataformas-macOS%20%C2%B7%20Linux%20%C2%B7%20Windows-lightgrey)
![Pruebas](https://img.shields.io/badge/pruebas-944%20del%20repo%20%2B%20%E2%89%88776%20de%20mods-brightgreen)
![Privacidad](https://img.shields.io/badge/gitleaks-limpio-success)

[Arranque rápido](#arranque-rápido) ·
[Qué incluye](#qué-incluye) ·
[En números](#el-repo-en-números) ·
[Guías](#guías) ·
[Contribuir](CONTRIBUTING.md)

</div>

---

## Qué es

Es mi configuración de Claude Code, empaquetada para llevarla a otra máquina sin repetir
trabajo. Un instalador (`instalar.sh` en Mac y Linux, `instalar.ps1` en Windows) deja
instalado lo mismo que uso en mi Mac principal y se puede correr las veces que haga
falta: lo que ya está se salta.

| Sirve para… | Cómo |
|---|---|
| **Gastar menos** | Tope de uso por ritmo semanal: baja modelo y esfuerzo de los subagentes y de la sesión principal, y avisa con 🚨 si una sesión corre en `xhigh`. |
| **No romper nada** | Hooks que bloquean matar procesos por nombre, `rm` peligrosos y escribir secretos. |
| **Ver qué pasa** | El `tablero`: un panel junto al chat con contexto, cache, costo, cupos, git y CI, subagentes y más. |
| **No perder el hilo** | Memoria persistente, hilo literal de la conversación y reanudar sesiones con un comando. |
| **Trabajar igual en todas partes** | Mismas reglas, mismos atajos y misma terminal en Mac, Linux y Windows. |

Solo trae lo **genérico**: nada de proyectos, clientes, claves ni rutas personales
(ver [Privacidad](docs/mantenimiento.md#privacidad)).

## Arranque rápido

**Mac o Linux**

```bash
git clone https://github.com/jpcruz88/claude-code-entorno.git && cd claude-code-entorno
./instalar.sh --simular   # ver qué haría, sin cambiar nada
./instalar.sh             # instalar
```

**Windows** (PowerShell, sin administrador)

```powershell
git clone https://github.com/jpcruz88/claude-code-entorno.git; cd claude-code-entorno
powershell -ExecutionPolicy Bypass -File .\instalar.ps1 -Simular   # ver qué haría
powershell -ExecutionPolicy Bypass -File .\instalar.ps1            # instalar
```

Después, cierra Claude Code y ábrelo de nuevo: esta sesión no tiene lo recién instalado.
Si vas a **contribuir**, activa una vez por clon los hooks de privacidad:
`git config core.hooksPath .githooks`.

> [!TIP]
> **¿Prefieres que lo haga Claude?** Abre Claude Code en tu carpeta de usuario y pega:
>
> ```text
> Instala mi entorno de Claude Code. Si no está git, instálalo (en Windows con winget; en Mac con xcode-select --install). Luego clona https://github.com/jpcruz88/claude-code-entorno en mi carpeta de usuario (o haz git pull si ya está) y sigue su AGENTS.md al pie de la letra.
> ```
>
> Sigue [AGENTS.md](AGENTS.md): primero te enseña lo que va a hacer, te pregunta lo
> necesario y solo instala cuando le dices que sí.

> [!WARNING]
> No le des tus claves (Context7, OpenCode, OpenRouter, DeepSeek) a Claude por el chat.
> Van como variables de entorno en cada computadora; nunca en el repo.

![Instalación en cinco pasos](docs/img/instalacion.svg)

---

## Qué incluye

### Núcleo

| Pieza | Dónde | Qué hace |
|---|---|---|
| **Ajustes** | `claude/settings.base.json` | Modelo, esfuerzo, tema, hooks y línea de estado. Se **suma** a tu `settings.json` sin borrar lo tuyo. |
| **Reglas** (13) | `claude/rules/` | Instrucciones que Claude lee en todos los proyectos: git (commit y push siempre), TDD, memoria, modelo y esfuerzo, Fable solo en subagentes, matar procesos solo por PID, código mínimo, subagentes rápidos y respuestas en modo `caveman`. |
| **Hooks** (16) | `claude/hooks/` | `guardias.py` (kill, rm, Fable), `guard-subagentes.py`, `aviso-modelo.py`, `al-dia.py`, `hilo.py`, `caveman-activo.py`, `memoria-maestra.py`, `jev-sesion.py`… |
| **Línea de estado** | `claude/statusline.sh` | Modelo, carpeta, rama, contexto, costo, cupos de uso y hora. Mac, Linux y Git Bash. |
| **Skills** (49) | `skills/lista.json` | De repositorios públicos de terceros. Opcionales: `--sin-skills`. |
| **MCP** | `mcp/` | `context7` (documentación al día) y `codebase-memory-mcp` (mapa del código). |
| **Plugin** | `plugins.txt` | `superpowers`, del marketplace de su autor para recibir cada versión. |

### Mods (8)

Cada mod es un plugin propio con sus pruebas; el repo es su propio marketplace
(`.claude-plugin/marketplace.json`).

| Mod | Versión | Qué hace |
|---|:-:|---|
| `tablero` | 1.12.2 | Panel en español: modelo, contexto, cache, costo, cupos, git y CI, planes, subagentes, gasto por modelo y alarma 🚨 de extra high. |
| `secret-guard` | 0.2.0 | Bloquea escribir secretos; pregunta antes de leer archivos sensibles. |
| `tdd-gate` | 0.1.1 | Pregunta si se edita código de producción sin haber tocado una prueba. |
| `spec-gate` | 0.1.1 | Pregunta si se edita código de producción sin una spec reciente. |
| `ctx-budget` | 0.2.0 | Avisa al 70 % y 85 % de contexto y pide guardar el handoff. |
| `sound-notify` | 0.2.0 | Suena al terminar un turno largo o al pedir permiso. |
| `jev-reintento` | 0.1.0 | Si un fallo se repite, consulta a Jev y pasa su sugerencia a Claude. |
| `guard-kill-visible` | 0.1.0 | Avisa cuando un comando mata procesos por nombre. |

### Terminal y extras

| Pieza | Dónde | Plataforma |
|---|---|:-:|
| **herdr** (agentes en paneles, avisos, Telegram) y **Ghostty** (paleta Kanagawa) | `herdr/`, `ghostty/` | Mac · Linux |
| **Neovim** (LazyVim con Kanagawa) | `nvim/` | Mac · Linux |
| **Terminal**: `eza`, `bat`, `zoxide`, `fzf`, `atuin` y el atajo `cl` | `terminal/` | Mac · Linux · `cl` en Windows |
| **OpenCode como respaldo**: `cl-go`, `cl-or`, `cl-ds` (DeepSeek) | `opencode/` | Mac · Linux · Windows |
| **Conectar dos Macs** por SSH y revisar **Universal Control** | `conectar.sh`, `universal-control.sh` | Mac |
| **Panel de servicios locales** (Docker y procesos, en `localhost:8790`) | `local-services-panel/` | Cualquiera con Node 18+ |
| **Stats** en la barra de menú y **modo servidor** | `instalar.sh` | Mac |

### Lo que no trae

- Proyectos, memorias de proyecto, historial ni conversaciones.
- Claves, tokens o contraseñas (el verificador de privacidad las rechaza si alguna se cuela).
- Hooks y skills de trabajos privados, ni permisos de herramientas concretas.

---

## Cómo controla el gasto

La parte más medida del entorno. Cada subagente que lanza Claude, y desde la versión
de diciembre también la sesión principal, pasa por un tope que depende de cuánto lleva
gastado la cuenta en la semana y en la ventana de 5 horas.

![Cómo se controla el gasto](docs/img/tope-de-gasto.svg)

| Mecanismo | Qué hace |
|---|---|
| `guard-subagentes.py` | Solo deja `haiku`, `sonnet`, `opus` o `fable` con esfuerzo definido; recorta según el ritmo. Sonnet y Haiku con `high` o `xhigh` bajan a `medium`. |
| `aviso-modelo.py` | Avisa en cada mensaje si la sesión usa `xhigh`/`max` o pasa del tope; frena `/model` por encima del ritmo; arranca en Sonnet `medium` si vas pasado. |
| `subagentes-rapidos.md` | Una sola revisión por lote, Sonnet `medium` por omisión, tareas en paralelo y sin bucles `sleep`. Salió de medir **354 subagentes en serie** que dejaron una sesión más de **2,5 h** esperando. |
| `CLAUDE_SIN_TOPE=1` | Salta el tope a propósito. |

Detalles en [Configuración](docs/configuracion.md#modelo-de-la-sesión) y en la
[guía de uso](docs/GUIA-DE-USO.md).

---

## El repo en números

> Datos medidos el 2026-12-07 sobre `main` (362 commits, 74 pull requests fusionados).

![Líneas por carpeta](docs/img/lineas-por-carpeta.svg)

![Commits por mes](docs/img/commits-por-mes.svg)

![Pruebas de cada mod](docs/img/pruebas-por-mod.svg)

| | |
|---|--:|
| Líneas de Python | 17 761 |
| Líneas de TypeScript y TSX | 17 499 |
| Líneas de shell y PowerShell | 2 580 |
| Pruebas del repo (`pruebas/`) | 944 |
| Pruebas de los mods (aprox.) | 776 |
| Mods · reglas · hooks · skills | 8 · 13 · 15 · 49 |

Cada cambio pasa por TDD, `./exportar.sh` (pruebas, revisión de privacidad y gitleaks
sobre todo el historial) y el CI en Linux y Windows antes de fusionarse.

---

## Guías

| Quiero… | Lee |
|---|---|
| Instalar a mano en Windows, Mac o Linux; ver las opciones y qué hace cada paso | [**Instalación**](docs/instalacion.md) |
| Entender los ajustes, el modelo, la memoria, los hooks, los mods, MCP y skills; o resolver bloqueos de una empresa | [**Configuración**](docs/configuracion.md) |
| Usar herdr, Telegram, Neovim, la terminal, OpenCode, `/evaluar` o el panel de servicios | [**Herramientas**](docs/herramientas.md) |
| Controlar una Mac desde otra o arreglar Universal Control | [**Dos Macs**](docs/dos-macs.md) |
| Mantener el repo, exportar desde la Mac principal, ver privacidad, pruebas y CI | [**Mantenimiento**](docs/mantenimiento.md) |
| Trabajar bien con el entorno día a día | [**Guía de uso**](docs/GUIA-DE-USO.md) |
| Instalarlo con un agente | [**AGENTS.md**](AGENTS.md) |
| Contribuir o reportar una vulnerabilidad | [CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md) |
| Ver qué cambió | [CHANGELOG](CHANGELOG.md) |

## Estructura

```text
├── instalar.sh / instalar.ps1      instaladores (Mac-Linux / Windows)
├── exportar.sh                     exporta desde la Mac principal (--aplicar)
├── conectar.sh · universal-control.sh
├── claude/                         ajustes, hooks, reglas, comandos, tema y línea de estado
├── mods/                           8 mods (plugins propios, con pruebas)
├── skills/ · mcp/ · plugins.txt    skills, servidores MCP y plugins
├── herdr/ · ghostty/ · nvim/       terminal y editor (Kanagawa)
├── terminal/ · opencode/           eza, bat, zoxide, fzf, atuin, cl, cl-go, cl-or, cl-ds
├── local-services-panel/           panel de servicios locales
├── herramientas/                   scripts de apoyo (fusión, exportación, privacidad)
├── pruebas/                        944 pruebas automáticas
├── docs/                           guías
└── .github/ · .githooks/           CI y hooks de git (privacidad y gitleaks)
```

## Licencia

[MIT](LICENSE). `tablero` conserva el aviso de Flightdeck (MIT).
