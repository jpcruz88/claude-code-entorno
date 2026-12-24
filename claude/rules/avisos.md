## Avisos de fin de turno: solo cuando de verdad terminaste

Herdr (y cualquier aviso de «Claude terminó») salta en cuanto tu turno acaba. Si
cierras el turno con trabajo tuyo pendiente («te aviso cuando termine»), el usuario
recibe un aviso de «terminado» que es falso y lo confunde.

- Lanza en segundo plano lo que tarde (`run_in_background`, subagentes) y sigue con otra
  parte de la tarea. Claude Code te despierta solo cuando termina.
- Si ya no queda nada más que hacer y falta menos de 10 min, espera con **un solo** comando
  que acabe cuando acabe lo que esperas (`gh run watch`, `herdr agent wait`, `Bash` con
  `timeout` de hasta 600000 ms). Sin bucles de `sleep` que miran un archivo cada rato:
  cada vuelta relee todo el contexto.
- Si falta más, o depende de otra pestaña o de otra persona, no te quedes esperando: cierra
  el turno con **⏳ En espera de …** como primera línea, y di qué falta y qué te despertará.
  A otra pestaña pídele que te avise al terminar; no la vigiles.
- Sin ese ⏳, cerrar el turno significa que terminaste o que necesitas una respuesta del
  usuario. Nunca digas «listo» con algo pendiente.

**Why:** medido el 2026-12-23: dos sesiones pasaron 86 h y 35 h en esperas en primer plano;
en la segunda, 31 h fueron vigilando otra pestaña.
