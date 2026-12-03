# Hooks que el plugin de seguridad de la organización se salta

Fecha: 2026-12-03. Aprobada por el usuario («adelante, tú encárgate de todo», tras la propuesta de pasar el tablero a eventos que sí corren).

## Problema

En cuentas de organización, el plugin de seguridad de la organización se monta por fuera (tier prepend) y se salta los hooks de los mods de usuario en `classic.*`, `prompt.compose` y `session.append`. El log de depuración lo dice así: `tablero: prompt.compose bypassed by <plugin> (tier user)`. Sí corren `prompt.submit`, `tool.call`, `turn.start`, `turn.complete`, `agent.spawn`, `session.start` y `session.measure`.

Lo que se pierde hoy:

| Mod | Hook saltado | Para qué sirve |
|---|---|---|
| tablero | `classic.UserPromptSubmit` | anota el modo de permisos (`noteMode`) que trae cada prompt |
| sound-notify | `classic.UserPromptSubmit` | guarda el modo de permisos para decidir si suena |
| tablero | `prompt.compose` | añade al system prompt las reglas de `plan_progress` (`REGLAS_PLANES`) |
| tablero | `session.append` | detecta consultas a un asesor que corre del lado del servidor (`server_tool_use`) |

## Diseño

1. **Modo de permisos (tablero y sound-notify).** El motor publica el modo como estado de solo lectura: `$.state` con `{ plugin: "engine", key: "mode" }` (`EngineState.mode`). En `prompt.submit` se lee ese estado y se usa igual que hoy se usa `e.permission_mode`. Se quita el hook `classic.UserPromptSubmit`. Si el estado no existe (host sin él), no cambia nada: se queda el último modo conocido, y `agent.spawn` sigue anotándolo como hoy.
2. **Reglas de planes (tablero).** `prompt.compose` se queda. Además, en `prompt.submit`, mientras `prompt.compose` no haya corrido nunca en la sesión, las reglas viajan como `context` del prompt (`next({ ...e, context: [...(e.context ?? []), REGLAS_PLANES] })`). En cuentas donde `prompt.compose` sí corre, las reglas pueden llegar una vez por las dos vías en el primer prompt; es aceptable (534 caracteres, una vez).
3. **Asesor del lado del servidor (`session.append`).** No hay un evento alternativo que vea las filas del asistente. Se deja como está y se documenta en el README del tablero como limitación en cuentas de organización.

## Fuera de alcance

- Cambiar el comportamiento cuando los hooks sí corren.
- `ctx-budget` (usa `prompt.submit`, que corre).

## Pruebas

- tablero: con `engine/mode` en `plan`, un `prompt.submit` anota el modo `plan` (lo que hoy anota `classic.UserPromptSubmit`).
- tablero: sin que haya corrido `prompt.compose`, el `prompt.submit` lleva `REGLAS_PLANES` en `context`; después de un `prompt.compose`, ya no.
- sound-notify: el modo de `engine/mode` decide igual que antes decidía `permission_mode`.
- De punta a punta con `--plugin-dir`: en el log de depuración ya no salen líneas `bypassed` para `classic.UserPromptSubmit` de estos mods.

## Versiones

tablero 1.10.0 y sound-notify con la versión menor siguiente, con su CHANGELOG, según `mods-version`.
