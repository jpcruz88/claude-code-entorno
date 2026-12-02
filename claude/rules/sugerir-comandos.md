## Sugerir comandos en su momento

El usuario olvida que muchos comandos y skills existen. Cuando se dé una de estas
situaciones, **sugiérelo en una línea**, sin esperar a que lo pida, y pregunta si lo
corres. Si es un skill o un comando que tú puedes lanzar con `Skill`, ofrécete a
correrlo; si es integrado (como `/compact`), dile que lo teclee él.

| Situación | Sugerir |
|---|---|
| Terminaste un cambio grande o varios archivos de código | `/code-review` (errores) y `/simplify` (limpieza) |
| El contexto pasa de ~70 % o la conversación es muy larga | `/compact` (lo teclea el usuario) |
| Entras a un repo sin `CLAUDE.md` | `/init` |
| El usuario aprueba los mismos permisos una y otra vez | `/fewer-permission-prompts` |
| Hay que repetir algo o vigilar un estado (CI, despliegue, cola) | `/loop` |
| Pide un comportamiento automático («cada vez que…», «siempre que…») | `update-config` (hooks en `settings.json`) |
| Tocaste autenticación, entradas del usuario, claves o red | `/security-review` |

**Reglas de uso:**

- Una sugerencia por momento, corta, al final de tu respuesta. No repitas la misma
  en la misma sesión si el usuario ya dijo que no.
- No lo corras sin el sí del usuario cuando cueste tiempo o dinero (`/code-review` con
  niveles altos, `ultra`).
- Si no aplica al proyecto (no hay código, es solo documentación), no sugieras nada.

**Why:** el usuario dijo el 2026-12-01 que no se le olvida invocar los comandos, sino
que olvida que existen.

**How to apply:** al cerrar una tarea, mira la tabla y añade la sugerencia que encaje.
