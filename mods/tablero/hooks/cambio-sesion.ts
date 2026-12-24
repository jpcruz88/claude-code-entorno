// Cuándo conviene abrir una sesión nueva. Medido el 2026-12-23 en una sesión de un mes: nueva arranca con
// 68 mil tokens; recién compactada, con 210 mil. Aquí solo se decide y se redacta.

/** Compactaciones desde las que se avisa, y cada cuántas más se repite el aviso emergente. */
export const COMPACTACIONES_MAX = 5
const HANDOFF_RECIENTE_MS = 12 * 3_600_000

/** El handoff del proyecto en la carpeta de memoria de Claude Code (la ruta, con guiones). */
export const rutaHandoff = (casa: string, cwd: string) =>
  `${casa}/.claude/projects/${cwd.replace(/[^A-Za-z0-9]/g, '-')}/memory/handoff.md`

/** El aviso, o null si aún no toca. `handoffAt` es la última escritura del handoff, en ms. */
export const avisoCambio = (compactaciones: number, handoffAt: number | null, ahora: number): string | null => {
  if (compactaciones < COMPACTACIONES_MAX) return null
  const edad = handoffAt === null ? Infinity : Math.max(ahora - handoffAt, 0)
  if (edad > HANDOFF_RECIENTE_MS) return `${compactaciones} compactaciones · pide guardar el handoff y luego /clear`
  const hace = edad < 3_600_000 ? `${Math.floor(edad / 60_000)} min` : `${Math.floor(edad / 3_600_000)} h`
  return `${compactaciones} compactaciones · handoff de hace ${hace} · escribe /clear`
}
