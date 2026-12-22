## Comandos que Claude Code pueda leer

Aun con `--dangerously-skip-permissions`, Claude Code pide confirmación cuando no puede leer
bien un comando y no puede descartar que borre algo. La sesión se queda detenida hasta que el
usuario contesta.

- Para editar archivos usa `Edit` o `Write`, no un script metido en el comando.
- Si hace falta un script, créalo con `Write` en la carpeta temporal y córrelo con un comando
  corto (`python3 /ruta/al/script.py`). No uses heredocs (`<<EOF`) para escribir scripts ni
  archivos.
- No juntes en un solo comando la edición, las pruebas y la revisión de git: un paso por comando.
- Evita expansiones propias de zsh (`${M:#*.md}`, llaves para armar listas de archivos);
  escribe las rutas completas.
- En los borrados usa rutas literales, nunca `rm` sobre una variable o un `$(…)`.

No rodees el aviso ni lo apagues (`CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS`): es lo
que detiene un borrado equivocado.

**Why:** el usuario tenía que aceptar a cada rato comandos largos con un script dentro.
