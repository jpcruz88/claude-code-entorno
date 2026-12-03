# jev-reintento

Si una herramienta falla dos veces seguidas con el mismo error, pregunta a Jev si reintentar, cambiar de enfoque o parar.

Cuenta los fallos por sesión en memoria (`PostToolUseFailure`); un éxito de la misma herramienta reinicia la cuenta y no lanza ningún proceso. Al segundo fallo igual llama a `~/.claude/hooks/jev-reintento.py --consultar` y entrega la respuesta de Jev como nota para Claude. Las interrupciones no cuentan. Sin Python o sin Jev, calla.

Licencia: MIT (ver [../../LICENSE](../../LICENSE)).
