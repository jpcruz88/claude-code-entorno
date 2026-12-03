# Changelog

## 0.2.0

- El modo de permisos se lee de `engine/mode` (`$.state`) en `prompt.submit` y no de `classic.UserPromptSubmit`: el plugin de seguridad de la organización se salta los hooks `classic.*` de los mods de usuario, y sin el modo el aviso de permiso sonaba también en modo automático.
