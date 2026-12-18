import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

// Cada escritura del estado pide un redibujo. En reposo, los relojes de 5 y 10 s leen archivos que casi nunca
// cambian: si lo leído es igual, no se escribe.

const otra = (actualizado: number, costo: number) =>
  JSON.stringify({ id: 'otra', nombre: 'Otra', carpeta: 'web', estado: 'inactiva', desde: 1, costo, base: 0, dia: '2026-12-17', actualizado })

const motor = (on: On) => {
  const reloj = mock.clock(on)
  const escrituras: string[] = []
  const m = { reloj, escrituras, costo: 1, viva: true, visto: 0 }
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('ui.status', () => ({ value: undefined }))
  on('ui.open', () => ({ value: { isPlaced: true as const } }))
  on('ui.invalidate', () => ({ value: undefined }))
  on('session.cwd', () => ({ value: '/work' }))
  on('session.model', () => ({ value: 'claude-sonnet-5-5' }))
  on('session.id', () => ({ value: 's' }))
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  on('env.get', () => ({ value: '/casa' }))
  on('command.register', () => ({ value: { command: 'tablero' } }))
  on('tool.register', () => ({ value: undefined }))
  on('fs.write', () => ({ value: undefined }))
  const ruta = (e: unknown) => String((e as { path: string }).path).replace(/\\/g, '/')
  on('fs.list', (_$, e) => {
    if (!ruta(e).endsWith('/sesiones')) throw new Error('ENOENT')
    return { value: [{ name: 'otra.json', kind: 'file', size: 10, mtimeMs: 0, isLink: false }] } as never
  })
  on('fs.read', (_$, e) => {
    if (!ruta(e).endsWith('/sesiones/otra.json')) throw new Error('ENOENT')
    // Como una sesión abierta de verdad: cada lectura trae una hora nueva.
    if (m.viva) m.visto = reloj.now()
    return { value: otra(m.visto, m.costo) }
  })
  on('process.run', () => {
    throw new Error('ENOENT: git')
  })
  on('http.fetch', () => {
    throw new Error('sin red')
  })
  on('state.set', (_$, e, next) => {
    escrituras.push(String((e as { key?: string }).key))
    return next(e)
  })
  return m
}

const PERIODICOS = ['extra', 'aduana', 'otras', 'fuentes']
const periodicas = (m: { escrituras: string[] }) => m.escrituras.filter(k => PERIODICOS.includes(k))

test('en reposo y sin cambios, los relojes no escriben estado (salvo la hora de las otras sesiones)', async ($, on) => {
  const m = motor(on)
  await m.reloj.advance(1_000)
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true } as never)
  await m.reloj.advance(20_000)
  m.escrituras.length = 0
  await m.reloj.advance(60_000)
  const vistas = periodicas(m)
  expect(vistas.filter(k => k !== 'otras')).toEqual([])
  // Sin refrescar la hora, la otra sesión dejaría de contar como abierta (30 s): se renueva, pero no cada 10 s.
  expect(vistas.length).toBeGreaterThan(0)
  expect(vistas.length).toBeLessThanOrEqual(4)
})

test('un cambio en otra sesión se escribe en la siguiente vuelta', async ($, on) => {
  const m = motor(on)
  await m.reloj.advance(1_000)
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true } as never)
  await m.reloj.advance(20_000)
  m.escrituras.length = 0
  m.costo = 2
  await m.reloj.advance(10_000)
  expect(periodicas(m)).toContain('otras')
})
