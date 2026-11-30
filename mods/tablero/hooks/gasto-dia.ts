// El costo frente al tiempo y al presupuesto del día. Solo cálculo.
import type { RegistroSesion } from '../types'
import { fmtUsd } from './core'

/** Con menos de un minuto de trabajo la cifra baila demasiado: no se muestra. */
const MIN_TRABAJO_MS = 60_000

/** Dólares por hora de trabajo real (turnos en marcha), o null con menos de un minuto. */
export const porHora = (costoUsd: number, msTrabajo: number): number | null =>
  msTrabajo < MIN_TRABAJO_MS ? null : costoUsd / (msTrabajo / 3_600_000)

/**
 * Lo gastado hoy entre todas las sesiones: por sesión, su costo menos el que tenía al empezar el día (`base`).
 * La propia va con su dato vivo, y no se cuenta dos veces si su archivo también está entre `otros`.
 */
export const gastoDelDia = (
  propio: { id: string; costo: number; base: number; dia: string },
  otros: RegistroSesion[],
  hoy: string,
): number =>
  [propio, ...otros.filter(o => o.id !== propio.id)]
    .filter(r => r.dia === hoy)
    .reduce((suma, r) => suma + Math.max(0, r.costo - r.base), 0)

/**
 * Aviso de que la sesión principal gasta mucho por hora, para que la persona decida si baja el modelo con /model.
 * Solo avisa: el tablero no cambia el modelo. `umbral` 0 lo apaga.
 */
export const avisoGasto = (modelo: string, esfuerzo: string | null | undefined, usdHora: number | null, umbral: number): string | null =>
  umbral > 0 && usdHora !== null && usdHora >= umbral
    ? `${modelo}${esfuerzo ? ` · ${esfuerzo}` : ''} gasta ${fmtUsd(usdHora)}/h · si no hace falta, bájalo con /model`
    : null
