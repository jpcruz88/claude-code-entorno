# Changelog

## 0.1.0

- Sustituye al hook `jev-reintento.py` de settings. Mismo comportamiento; sin procesos en los éxitos. La cuenta vive en memoria de la sesión.
- Usa `tool.call` y no `classic.PostToolUseFailure`: el plugin de organización salta los hooks classic de los mods de usuario.
