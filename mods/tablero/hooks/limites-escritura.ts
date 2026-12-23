// El uso de la cuenta (5 h y semana) para ~/.claude/jev/limites.json: lo que lee el guardián de subagentes.
// Varias sesiones escriben el mismo archivo y una inactiva trae datos viejos, así que se mezcla con lo que ya hay
// (la misma mezcla que la statusline).

export type CupoMotor = { kind: string; percentUsed: number; resetsAt?: string }

type Ventana = { usado: number; reinicio: number }

const esNumero = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x)

const ventanaValida = (x: unknown): x is Ventana => {
  const v = x as Partial<Ventana> | null
  return typeof x === 'object' && v !== null && esNumero(v.usado) && esNumero(v.reinicio)
}

const deCupo = (c: CupoMotor | undefined): Ventana | null => {
  if (!c || !esNumero(c.percentUsed) || !c.resetsAt) return null
  const reinicio = Math.floor(Date.parse(c.resetsAt) / 1000)
  return Number.isFinite(reinicio) ? { usado: c.percentUsed, reinicio } : null
}

/**
 * Mismo reinicio (±60 s): una lectura fresca manda, también si baja (Anthropic puede poner el cupo a cero sin mover
 * la fecha); un dato sin novedad no toca el uso guardado. Reinicio posterior: gana el nuevo; anterior: el actual.
 */
const mezcla = (actual: unknown, nueva: Ventana | null, fresco: boolean): Ventana | null => {
  if (!nueva) return null
  if (!ventanaValida(actual)) return nueva
  if (nueva.reinicio - actual.reinicio > 60) return nueva
  if (actual.reinicio - nueva.reinicio > 60) return actual
  return { usado: fresco ? nueva.usado : actual.usado, reinicio: Math.max(nueva.reinicio, actual.reinicio) }
}

/** JSON de limites.json mezclado con el previo, o null si no hay ventanas válidas. */
export const mezclarLimites = (
  previo: string | null,
  cupos: readonly CupoMotor[],
  ahoraS: number,
  fresco = false,
): string | null => {
  let p: Record<string, unknown> = {}
  try {
    const x: unknown = JSON.parse(previo ?? '')
    if (typeof x === 'object' && x !== null) p = x as Record<string, unknown>
  } catch {
    // un archivo previo roto o ausente se ignora
  }
  const cinco = mezcla(p.five_hour, deCupo(cupos.find(c => c.kind === 'five_hour')), fresco)
  const semana = mezcla(p.seven_day, deCupo(cupos.find(c => c.kind === 'seven_day')), fresco)
  if (!cinco && !semana) return null
  // `visto` es de la statusline (lo último que leyó cada sesión): se conserva tal cual.
  return JSON.stringify({
    actualizado: ahoraS,
    ...(cinco && { five_hour: cinco }),
    ...(semana && { seven_day: semana }),
    ...(p.visto !== undefined && { visto: p.visto }),
  })
}
