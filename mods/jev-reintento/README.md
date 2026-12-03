# jev-reintento

Si una herramienta falla dos veces seguidas con el mismo error, pregunta a Jev si reintentar, cambiar de enfoque o parar.

Escucha `tool.call` (los hooks `classic.*` de un mod de usuario los salta el plugin de organización) y cuenta en memoria los fallos seguidos de cada herramienta, por sesión y por subagente. Un éxito de la misma herramienta reinicia la cuenta y no lanza ningún proceso. Al segundo fallo igual llama a `~/.claude/hooks/jev-reintento.py --consultar` y entrega la respuesta de Jev a Claude como contexto. No cuentan las llamadas denegadas, las interrumpidas ni las que hace otro plugin con `$.tool.call`. Sin Python o sin Jev, calla.

Licencia: MIT (ver [../../LICENSE](../../LICENSE)).
