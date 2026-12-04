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

/** Lo gastado hoy por esta sesión, por modelo y esfuerzo (`clave`, p. ej. «Opus 5.5 · xhigh»). */
export type PorModelo = Record<string, number>

/**
 * Suma a `clave` (el modelo y esfuerzo de ahora) lo que subió el costo desde el registro anterior.
 * Sin registro anterior, o de otro día, lo gastado hoy hasta ahora va entero a `clave`. Con `clave` null
 * (aún no se sabe el modelo) no se carga nada.
 */
export const acumularPorModelo = (
  prev: { dia: string; costo: number; porModelo?: PorModelo } | null,
  actual: { dia: string; costo: number; base: number; clave: string | null },
): PorModelo => {
  // Sin modelo todavía (el panel acaba de cargar): no se sabe a quién cargarlo, y no se inventa.
  if (actual.clave === null) return prev && prev.dia === actual.dia ? { ...prev.porModelo } : {}
  if (!prev || prev.dia !== actual.dia) return { [actual.clave]: Math.max(0, actual.costo - actual.base) }
  const sube = Math.max(0, actual.costo - prev.costo)
  const porModelo = { ...prev.porModelo }
  porModelo[actual.clave] = (porModelo[actual.clave] ?? 0) + sube
  return porModelo
}

/** Lo gastado hoy entre todas las sesiones por modelo y esfuerzo, de mayor a menor. La propia va con su dato vivo. */
export const gastoPorModelo = (
  propio: { id: string; dia: string; porModelo?: PorModelo },
  otros: { id: string; dia: string; porModelo?: PorModelo }[],
  hoy: string,
): { clave: string; usd: number }[] => {
  const suma = new Map<string, number>()
  for (const r of [propio, ...otros.filter(o => o.id !== propio.id)]) {
    if (r.dia !== hoy) continue
    for (const [clave, usd] of Object.entries(r.porModelo ?? {})) suma.set(clave, (suma.get(clave) ?? 0) + usd)
  }
  return [...suma].map(([clave, usd]) => ({ clave, usd })).filter(f => f.usd >= 0.01).sort((a, b) => b.usd - a.usd)
}

/** «Opus 5.5 · xhigh $7.50 (75 %) · Sonnet 5.5 · medium $2.50 (25 %)». */
export const textoPorModelo = (filas: { clave: string; usd: number }[]): string => {
  const total = filas.reduce((s, f) => s + f.usd, 0)
  return filas.map(f => `${f.clave} ${fmtUsd(f.usd)} (${Math.round((f.usd / total) * 100)} %)`).join(' · ')
}

/**
 * Alarma llamativa cuando la sesión principal usa esfuerzo xhigh o max, para que la persona lo baje con /effort.
 * Sale aunque el gasto por hora aún sea bajo: un turno en xhigh ya gasta varias veces más.
 */
export const alarmaEsfuerzo = (modelo: string, esfuerzo: string | null | undefined): string | null =>
  esfuerzo === 'xhigh' || esfuerzo === 'max' ? `🚨 EXTRA HIGH · ${modelo} · ${esfuerzo} · bájalo con /effort medium` : null
