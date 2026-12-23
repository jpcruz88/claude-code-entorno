import { expect, test } from 'claude-code/testing'

import { mezclarLimites, type CupoMotor } from '../hooks/limites-escritura'

// La misma mezcla que hace la statusline (GuardaUso en pruebas/test_statusline.py).
const R = 1_900_000_000
const AHORA = 1_899_990_000
const iso = (s: number) => new Date(s * 1000).toISOString()
const cinco = (usado: number, s: number): CupoMotor => ({ kind: 'five_hour', percentUsed: usado, resetsAt: iso(s) })
const semana = (usado: number, s: number): CupoMotor => ({ kind: 'seven_day', percentUsed: usado, resetsAt: iso(s) })
const previo = (cinco_: unknown) => JSON.stringify({ actualizado: 1, five_hour: cinco_ })
const salida = (p: string | null, cupos: CupoMotor[], fresco = false) =>
  JSON.parse(mezclarLimites(p, cupos, AHORA, fresco) ?? 'null')

test('sin previo escribe las dos ventanas con el ahora', () => {
  expect(salida(null, [cinco(23.5, R), semana(41.2, R + 86400)])).toEqual({
    actualizado: AHORA,
    five_hour: { usado: 23.5, reinicio: R },
    seven_day: { usado: 41.2, reinicio: R + 86400 },
  })
})

test('mismo reinicio con tolerancia de 60 s: el uso y el reinicio mayores', () => {
  const r = salida(previo({ usado: 50, reinicio: R }), [cinco(30, R + 40)])
  expect(r.five_hour).toEqual({ usado: 50, reinicio: R + 40 })
})

test('una lectura fresca con el mismo reinicio sube el uso', () => {
  expect(salida(previo({ usado: 30, reinicio: R }), [cinco(55, R)], true).five_hour.usado).toBe(55)
})

test('una lectura fresca baja el uso aunque el reinicio no cambie (cupo puesto a cero)', () => {
  expect(salida(previo({ usado: 90, reinicio: R }), [cinco(4, R)], true).five_hour).toEqual({ usado: 4, reinicio: R })
})

test('un dato sin novedad no vuelve a subir el uso', () => {
  expect(salida(previo({ usado: 4, reinicio: R }), [cinco(90, R)]).five_hour.usado).toBe(4)
})

test('conserva lo que la statusline anotó de cada sesión', () => {
  const p = JSON.stringify({ actualizado: 1, five_hour: { usado: 4, reinicio: R }, visto: { a: { five_hour: 4 } } })
  expect(salida(p, [cinco(5, R)], true).visto).toEqual({ a: { five_hour: 4 } })
})

test('reinicio posterior en más de 60 s: gana el nuevo', () => {
  expect(salida(previo({ usado: 80, reinicio: R }), [cinco(5, R + 3600)]).five_hour).toEqual({ usado: 5, reinicio: R + 3600 })
})

test('reinicio anterior en más de 60 s: se conserva el previo', () => {
  expect(salida(previo({ usado: 5, reinicio: R }), [cinco(80, R - 3600)]).five_hour).toEqual({ usado: 5, reinicio: R })
})

test('un previo roto se ignora y se escribe el nuevo', () => {
  expect(salida('{roto', [cinco(30, R)]).five_hour).toEqual({ usado: 30, reinicio: R })
})

test('un previo con ventana mal formada se ignora', () => {
  expect(salida(previo({ usado: 'x' }), [cinco(30, R)]).five_hour).toEqual({ usado: 30, reinicio: R })
})

test('cada ventana se mezcla por separado', () => {
  const p = JSON.stringify({ actualizado: 1, five_hour: { usado: 60, reinicio: R }, seven_day: { usado: 80, reinicio: R + 86400 } })
  const r = salida(p, [cinco(10, R), semana(5, R + 86400 + 7 * 86400)])
  expect(r.five_hour.usado).toBe(60)
  expect(r.seven_day).toEqual({ usado: 5, reinicio: R + 86400 + 7 * 86400 })
})

test('sin resetsAt la ventana no se escribe y la otra sí', () => {
  const r = salida(null, [cinco(23.5, R), { kind: 'seven_day', percentUsed: 41.2 }])
  expect(Object.keys(r)).toEqual(['actualizado', 'five_hour'])
})

test('un resetsAt que no es fecha deja fuera esa ventana', () => {
  const r = salida(null, [cinco(23.5, R), { kind: 'seven_day', percentUsed: 41.2, resetsAt: 'mañana' }])
  expect(Object.keys(r)).toEqual(['actualizado', 'five_hour'])
})

test('sin ventanas válidas devuelve null', () => {
  expect(mezclarLimites(null, [{ kind: 'spend_limit', percentUsed: 5, resetsAt: iso(R) }], AHORA)).toBeNull()
  expect(mezclarLimites(null, [], AHORA)).toBeNull()
  expect(mezclarLimites(null, [{ kind: 'five_hour', percentUsed: 5 }], AHORA)).toBeNull()
})

test('un resetsAt con offset se guarda como epoch UTC', () => {
  const r = salida(null, [{ kind: 'five_hour', percentUsed: 1, resetsAt: '2030-03-17T12:00:00-06:00' }])
  expect(r.five_hour.reinicio).toBe(Date.UTC(2030, 2, 17, 18) / 1000)
})
