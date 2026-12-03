const RUTA_WINDOWS = /\b[A-Za-z]:\\[^\s'"`<>|]*/g
const RUTA_UNIX = /(?<![\w.])\/[^\s'"`<>|]*/g
const MARCA_DE_TIEMPO = /\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?)?(?:Z|[+-]\d{2}:?\d{2})?/g
const HORA = /\d{1,2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?/g
const NUMERO = /\d+/g
const ERROR_NORMAL_MAX = 200

/** Quita rutas, marcas de tiempo y números; colapsa espacios; recorta a 200 caracteres. */
export const normalizarError = (texto: string): string => {
  let limpio = String(texto ?? '')
  for (const patron of [RUTA_WINDOWS, RUTA_UNIX, MARCA_DE_TIEMPO, HORA, NUMERO]) limpio = limpio.replace(patron, ' ')
  return limpio.split(/\s+/).filter(Boolean).join(' ').slice(0, ERROR_NORMAL_MAX).trimEnd()
}

export type Cuentas = Map<string, { herramienta: string; error: string; cuenta: number }>

/** Anota un fallo de la sesión y devuelve cuántos seguidos van con la misma herramienta y el mismo error. */
export const registrarFallo = (c: Cuentas, sesion: string, herramienta: string, errorNormal: string): number => {
  const previo = c.get(sesion)
  const igual = previo?.herramienta === herramienta && previo.error === errorNormal
  const cuenta = igual ? previo.cuenta + 1 : 1
  c.set(sesion, { herramienta, error: errorNormal, cuenta })
  return cuenta
}

/** Un éxito de la misma herramienta pone la cuenta a 0; el de otra no toca nada. */
export const reiniciar = (c: Cuentas, sesion: string, herramienta: string): void => {
  const previo = c.get(sesion)
  if (previo?.herramienta === herramienta) previo.cuenta = 0
}
