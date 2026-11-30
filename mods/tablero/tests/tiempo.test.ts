import { expect, test } from 'claude-code/testing'
import { DEFAULT_TIEMPO, abrir, cerrar, resumenTiempo, terminarTurno } from '../hooks/tiempo'

const S = 1000
const turno = () => abrir(DEFAULT_TIEMPO, 'turno', 'otro', '', 0)

test('reparte el turno entre Claude, herramientas, espera y lo demás', () => {
  let t = turno()
  t = abrir(t, 'p', 'modelo', 'claude-opus-5-5', 1 * S)
  t = cerrar(t, 'p', 6 * S)
  t = abrir(t, 'b', 'herramienta', 'Bash', 7 * S)
  t = cerrar(t, 'b', 10 * S)
  t = abrir(t, 'q', 'espera', '', 10 * S)
  t = cerrar(t, 'q', 60 * S)
  t = terminarTurno(t, 61 * S)
  const r = resumenTiempo(t, 99 * S)
  expect(r.total).toBe(61 * S)
  expect(r.filas.map(f => [f.clase, f.ms])).toEqual([
    ['espera', 50 * S],
    ['herramienta', 3 * S],
    ['modelo', 5 * S],
    ['otro', 3 * S],
  ])
})

test('una pregunta dentro de una herramienta cuenta como espera, no como herramienta', () => {
  let t = abrir(turno(), 'e', 'herramienta', 'Edit', 0)
  t = abrir(t, 'q', 'espera', '', 1 * S)
  t = cerrar(t, 'q', 5881 * S)
  t = terminarTurno(cerrar(t, 'e', 5882 * S), 5882 * S)
  const r = resumenTiempo(t, 0)
  expect(r.filas.find(f => f.clase === 'espera')?.ms).toBe(5880 * S)
  expect(r.filas.find(f => f.clase === 'herramienta')?.detalle).toEqual([['Edit', 2 * S]])
})

test('las herramientas en paralelo no se cuentan dos veces', () => {
  let t = abrir(turno(), 'a', 'herramienta', 'Read', 0)
  t = abrir(t, 'b', 'herramienta', 'Bash', 0)
  t = cerrar(t, 'a', 4 * S)
  t = cerrar(t, 'b', 10 * S)
  const fila = resumenTiempo(terminarTurno(t, 10 * S), 0).filas[0]!
  expect(fila.ms).toBe(10 * S)
  expect(fila.detalle).toEqual([['Bash', 6 * S], ['Read', 4 * S]])
})

test('lo que sigue en curso cuenta hasta ahora, sin escribir nada', () => {
  const t = abrir(turno(), 'q', 'espera', '', 2 * S)
  expect(resumenTiempo(t, 62 * S).filas[0]).toEqual({ clase: 'espera', ms: 60 * S, detalle: [] })
  expect(t.ms.espera).toBe(0)
})

test('el tiempo entre turnos no cuenta y lo que quedó abierto se cierra con el turno', () => {
  let t = terminarTurno(abrir(turno(), 'b', 'herramienta', 'Bash', 0), 5 * S)
  t = abrir(t, 'turno', 'otro', '', 1000 * S)
  t = terminarTurno(t, 1001 * S)
  expect(resumenTiempo(t, 9999 * S).total).toBe(6 * S)
})

test('cerrar lo que no está abierto no cambia nada, y un reloj que retrocede no resta', () => {
  const t = turno()
  expect(cerrar(t, 'nada', 5 * S)).toBe(t)
  expect(resumenTiempo(abrir(abrir(t, 'x', 'otro', '', 9 * S), 'y', 'otro', '', 3 * S), 3 * S).total).toBe(9 * S)
})

test('abrir dos veces el mismo id no lo duplica', () => {
  const t = abrir(abrir(turno(), 'q', 'espera', '', 0), 'q', 'espera', '', 1 * S)
  expect(resumenTiempo(cerrar(t, 'q', 2 * S), 9 * S).filas.find(f => f.clase === 'espera')?.ms).toBe(2 * S)
})

test('sin turnos no hay filas', () => {
  expect(resumenTiempo(DEFAULT_TIEMPO, 5 * S)).toEqual({ total: 0, filas: [] })
})

test('el detalle deja fuera lo que no llega a un segundo', () => {
  let t = cerrar(abrir(turno(), 'w', 'herramienta', 'Write', 0), 'w', 400)
  t = cerrar(abrir(t, 'b', 'herramienta', 'Bash', 400), 'b', 5 * S)
  expect(resumenTiempo(terminarTurno(t, 5 * S), 0).filas[0]?.detalle.map(d => d[0])).toEqual(['Bash'])
})
