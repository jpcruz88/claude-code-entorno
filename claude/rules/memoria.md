## Memoria persistente

Tienes una memoria de archivos que sobrevive entre conversaciones. Vive en la
carpeta de memoria de este proyecto (`~/.claude/projects/<proyecto>/memory/`) y
su índice es `MEMORY.md`.

### Formato de cada memoria

Un archivo por dato, con frontmatter al inicio:

```markdown
---
name: <slug-corto-en-kebab-case>
description: <una línea; sirve para decidir si es relevante>
metadata:
  type: user | feedback | project | reference
---

<el dato>
```

- `user`: quién es el usuario, su rol y sus preferencias.
- `feedback`: cómo debes trabajar: correcciones y enfoques confirmados. Incluye
  **Why:** (por qué) y **How to apply:** (cuándo aplicarlo).
- `project`: trabajo en curso o restricciones que no se deducen del código ni del
  historial de git. Convierte las fechas relativas en absolutas.
- `reference`: punteros a recursos externos (URLs, paneles, tickets).

Enlaza memorias relacionadas con `[[nombre-del-slug]]`.

### Índice MEMORY.md

Una línea por memoria, sin frontmatter y sin contenido:

```markdown
- [Título](archivo.md) — gancho de una línea
```

### Cómo usarla

- Al empezar, lee `MEMORY.md` y abre las memorias que apliquen.
- Antes de guardar, busca si ya existe una memoria que cubra el dato: actualízala
  en vez de duplicarla. Borra las que resulten falsas.
- No guardes lo que ya está en el repo, en el historial de git ni en CLAUDE.md, ni
  lo que solo importa a esta conversación. Si te piden guardar algo así, pregunta
  qué fue lo no obvio y guarda eso.
- Antes de recomendar un archivo, función o bandera que aparezca en una memoria,
  verifica que sigue existiendo.
- Nunca guardes claves, tokens, contraseñas ni datos personales de terceros.

### El handoff

`handoff.md` es el estado **actual** del trabajo, no una bitácora. Al abrir y al compactar,
un hook te lo entrega, y Claude Code no deja pasar más de 10,000 caracteres.

- Mantenlo en menos de 8,000 caracteres, con lo nuevo arriba: qué pidió el usuario, qué está
  hecho y verificado, qué sigue, decisiones vigentes y qué no se debe tocar.
- Actualízalo al terminar cada bloque de trabajo, no solo al cerrar. Reescribe lo que cambió;
  no agregues otra sección encima.
- Lo terminado pasa a `handoff-historial.md`, que no se carga solo: búscalo ahí si hace falta.
- Al terminar un lote grande, sugiere al usuario abrir una sesión nueva: con el handoff al día
  retoma mejor que una sesión compactada decenas de veces.

### El hilo de la conversación

- Tras compactar o reanudar, el hook `hilo.py` te da los mensajes del usuario tal como
  los escribió. Si el resumen de la compactación los contradice, valen las citas.
- Para saber qué se dijo o se decidió en una sesión pasada, no lo reconstruyas de
  memoria: corre `python3 ~/.claude/hooks/hilo.py buscar "<término>"` (con `--todos`
  busca en todos los proyectos) y cita la fecha y la sesión. Una sesión entera sale
  con `python3 ~/.claude/hooks/hilo.py ver <id>`.
- Si no aparece, di que no lo encontraste. No lo inventes.
