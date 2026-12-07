## Subagentes rápidos

Medido el 2026-12-06 en una sesión de informes: 354 subagentes en serie, cada tarea con
implementador y dos revisores (especificación y calidad) en Sonnet `high`. La sesión
principal pasó más de 2,5 h esperando en bucles `sleep` a que escribieran sus informes.
El modelo no era lento: lo lento era el método.

Al usar `superpowers:subagent-driven-development` o cualquier flujo con subagentes,
en todos los proyectos:

- **Una sola revisión por lote.** No lances revisor de especificación y revisor de
  calidad por cada tarea. Agrupa las tareas en un lote (3 a 5, o las que toquen los mismos
  archivos) y haz una sola revisión al final del lote, que cubra especificación y calidad
  a la vez. Revisa por tarea solo si es de riesgo alto (seguridad, dinero, datos).
- **Sonnet `medium` por omisión** para implementación y revisión rutinarias: implementadores y
  revisores van en `sonnet` con esfuerzo `medium`. Sube a `high` solo con una causa concreta y
  dilo en una línea. Ojo: el hook `guard-subagentes.py` baja a `medium` cualquier subagente
  Sonnet o Haiku que pida `high` o `xhigh`; si la tarea de verdad lo necesita, usa `opus`. Todo lo demás (causa raíz poco clara, arquitectura, riesgo alto, `xhigh`)
  sigue `modelo.md`, que manda.
- **Tareas independientes en paralelo.** Si no comparten archivos, lánzalas en el mismo
  mensaje; no las encadenes.
- **No esperes con bucles `sleep`.** Lanza el subagente en segundo plano y deja que te
  avise al terminar (`avisos.md` dice cómo esperar sin cerrar el turno). Un bucle de 10 minutos
  es un turno parado y gasta contexto.
- **Contexto pequeño.** Pasa a cada subagente solo lo que necesita; en la sesión principal,
  compacta o abre una sesión nueva cuando el contexto pase de unos 200 mil tokens.

**Why:** la espera de subagentes en serie fue el 95 % del tiempo muerto medido.

**How to apply:** al planear un flujo con subagentes, agrupa en lotes y fija modelo y
esfuerzo en cada lanzamiento.
