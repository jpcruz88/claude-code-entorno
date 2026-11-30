// En qué se va el tiempo de los turnos del lead: esperando a la persona, en herramientas, en Claude o en lo demás.
// Solo cálculo: cada instante se cuenta una vez, aunque haya varias cosas en curso.
import type { ClaseTiempo, Tiempo } from '../types'

export const DEFAULT_TIEMPO: Tiempo = {
  ms: { espera: 0, herramienta: 0, modelo: 0, otro: 0 },
  nombres: { espera: {}, herramienta: {}, modelo: {}, otro: {} },
  activos: [],
  desde: 0,
}

/** De mayor a menor prioridad: si la persona debe responder, la herramienta que la espera no está trabajando. */
const CLASES: ClaseTiempo[] = ['espera', 'herramienta', 'modelo', 'otro']

/** Suma lo transcurrido desde el último cambio a lo que estaba en curso. */
const avanzar = (t: Tiempo, ahora: number): Tiempo => {
  const hasta = Math.max(t.desde, ahora)
  const paso = t.activos.length > 0 ? hasta - t.desde : 0
  if (paso === 0) return { ...t, desde: hasta }
  const clase = CLASES.find(c => t.activos.some(a => a.clase === c))!
  const nombre = t.activos.find(a => a.clase === clase)!.nombre
  const nombres = nombre
    ? { ...t.nombres, [clase]: { ...t.nombres[clase], [nombre]: (t.nombres[clase][nombre] ?? 0) + paso } }
    : t.nombres
  return { ...t, ms: { ...t.ms, [clase]: t.ms[clase] + paso }, nombres, desde: hasta }
}

export const abrir = (t: Tiempo, id: string, clase: ClaseTiempo, nombre: string, ahora: number): Tiempo =>
  t.activos.some(a => a.id === id) ? t : { ...avanzar(t, ahora), activos: [...t.activos, { id, clase, nombre }] }

export const cerrar = (t: Tiempo, id: string, ahora: number): Tiempo =>
  t.activos.some(a => a.id === id) ? { ...avanzar(t, ahora), activos: t.activos.filter(a => a.id !== id) } : t

export const terminarTurno = (t: Tiempo, ahora: number): Tiempo => ({ ...avanzar(t, ahora), activos: [] })

export type FilaTiempo = { clase: ClaseTiempo; ms: number; detalle: [string, number][] }

/** Las filas con tiempo, en orden fijo, contando lo que sigue en curso; el detalle, de mayor a menor. */
export const resumenTiempo = (t: Tiempo, ahora: number): { total: number; filas: FilaTiempo[] } => {
  const x = avanzar(t, ahora)
  const filas = CLASES.filter(c => x.ms[c] > 0).map(c => ({
    clase: c,
    ms: x.ms[c],
    detalle: Object.entries(x.nombres[c]).filter(n => n[1] >= 1000).sort((a, b) => b[1] - a[1]).slice(0, 3),
  }))
  return { total: filas.reduce((s, f) => s + f.ms, 0), filas }
}
