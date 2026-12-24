// La franja grande de situación: un color y un rótulo que dicen de lejos si el agente trabaja, te espera,
// está detenido o no hace nada. Solo decide y nombra; el dibujo lo pone mapa.ts y el color, el render.

export type Situacion = 'trabajando' | 'espera' | 'detenido' | 'inactivo'

/** Cuántos errores seguidos dejan al agente «detenido». */
export const UMBRAL_ERRORES = 3

/** `trabajando`: el lead o algún subagente trabajan. `turnoActivo`: el turno del lead sigue abierto. */
export type EntradaSituacion = { trabajando: boolean; turnoActivo: boolean; permisosPendientes: number; rachaErrores: number }

/**
 * Un permiso pendiente manda (lo desbloqueas tú); después, los errores seguidos, el trabajo y, si no hay nada, inactivo.
 * Los errores seguidos solo dicen «detenido» cuando el turno del lead ya terminó: mientras sigue abierto, el lead no paró.
 */
export const situacionDe = (e: EntradaSituacion): Situacion => {
  if (e.permisosPendientes > 0) return 'espera'
  if (e.rachaErrores >= UMBRAL_ERRORES && !e.turnoActivo) return 'detenido'
  return e.trabajando ? 'trabajando' : 'inactivo'
}

/** Cómo se anima el glifo: el spinner gira; el latido va ○ fijo (solo aparece en reposo); el resto es fijo. */
export type GlifoBanner = 'spin' | 'latido' | '▲' | '■'

export type Banner = { rotulo: string; glifo: GlifoBanner; tinta: 'lead' | 'amb' | 'warn' | 'mut'; detalle: string }

/** `cambio`: el aviso de abrir otra sesión (cambio-sesion.ts); solo se enseña en reposo. */
export type DetalleBanner = { turno?: string; permisos?: number; errores?: number; cambio?: string }

export const bannerDe = (s: Situacion, d: DetalleBanner): Banner => {
  if (s === 'trabajando') return { rotulo: 'TRABAJANDO', glifo: 'spin', tinta: 'lead', detalle: d.turno ? `turno ${d.turno}` : 'el lead trabaja' }
  if (s === 'espera') {
    const n = d.permisos ?? 1
    return { rotulo: 'TE ESPERA', glifo: '▲', tinta: 'amb', detalle: `${n} ${n === 1 ? 'permiso pendiente' : 'permisos pendientes'} · responde para seguir` }
  }
  if (s === 'detenido') return { rotulo: 'DETENIDO', glifo: '■', tinta: 'warn', detalle: `${d.errores ?? UMBRAL_ERRORES} errores seguidos · el lead paró` }
  if (d.cambio) return { rotulo: 'SESIÓN CARGADA', glifo: '▲', tinta: 'amb', detalle: d.cambio }
  return { rotulo: 'EN ESPERA', glifo: 'latido', tinta: 'mut', detalle: 'sin trabajo · el lead espera' }
}
