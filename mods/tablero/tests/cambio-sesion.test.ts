import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import { COMPACTACIONES_MAX, avisoCambio, rutaHandoff } from '../hooks/cambio-sesion'
import { bannerDe } from '../hooks/situacion'

// Una sesión compactada muchas veces arranca llena y pierde detalle: el tablero dice cuándo conviene abrir otra.

const H = 3_600_000
const AHORA = 100 * H

test('por debajo del umbral no hay aviso', () => {
  expect(COMPACTACIONES_MAX).toBe(5)
  expect(avisoCambio(4, AHORA, AHORA)).toBeNull()
})

test('con el handoff reciente dice de cuándo es y que escribas /clear', () => {
  expect(avisoCambio(5, AHORA - 2 * H, AHORA)).toBe('5 compactaciones · handoff de hace 2 h · escribe /clear')
  expect(avisoCambio(7, AHORA - 5 * 60_000, AHORA)).toBe('7 compactaciones · handoff de hace 5 min · escribe /clear')
})

test('con el handoff viejo o sin él, primero hay que guardarlo', () => {
  const texto = '6 compactaciones · pide guardar el handoff y luego /clear'
  expect(avisoCambio(6, AHORA - 13 * H, AHORA)).toBe(texto)
  expect(avisoCambio(6, null, AHORA)).toBe(texto)
})

test('la ruta del handoff es la de la carpeta de memoria que usa Claude Code', () => {
  expect(rutaHandoff('/h', '/x/Mis cosas/app_1')).toBe('/h/.claude/projects/-x-Mis-cosas-app-1/memory/handoff.md')
})

test('en reposo la franja lo dice en grande; trabajando o esperándote no estorba', () => {
  const cambio = avisoCambio(5, null, AHORA)!
  expect(bannerDe('inactivo', { cambio })).toEqual({ rotulo: 'SESIÓN CARGADA', glifo: '▲', tinta: 'amb', detalle: cambio })
  expect(bannerDe('trabajando', { cambio }).rotulo).toBe('TRABAJANDO')
  expect(bannerDe('espera', { cambio, permisos: 1 }).rotulo).toBe('TE ESPERA')
})

const motor = (on: On, conHandoff = false) => {
  const avisos: string[] = []
  mock.clock(on)
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.id', () => ({ value: 'abc' }))
  on('session.cwd', () => ({ value: '/x/p' }))
  on('env.get', (_$, e) => ({ value: e.name === 'HOME' ? '/h' : undefined }))
  on('fs.stat', (_$, e) => {
    if (conHandoff && String(e.path).replace(/\\/g, '/').endsWith('/h/.claude/projects/-x-p/memory/handoff.md')) {
      return { value: { kind: 'file', size: 10, mtimeMs: 0, isLink: false } } as never
    }
    throw new Error('ENOENT')
  })
  on('ui.status', () => ({ value: undefined }))
  on('ui.toast', (_$, e) => {
    avisos.push(String((e as unknown as { text: string }).text))
    return { value: undefined } as never
  })
  on('tool.register', () => ({ value: { tool: 'mcp__tablero__plan_progress' } }))
  on('command.register', () => ({ value: { command: 'tablero' } }))
  on('turn.start', (_$, e) => ({ turnId: e.turnId }))
  on('turn.complete', () => ({ text: '' }) as never)
  on('session.compact', (_$, e) => ({ messages: e.messages }) as never)
  on('session.end', () => ({ sessionId: 'abc' }) as never)
  return avisos
}
const compactar = async ($: any, n: number) => {
  for (let i = 0; i < n; i++) await $.session.compact({ trigger: 'auto', messages: [{ role: 'user', text: 'hola', toolUses: [] }] } as never)
}
const turno = async ($: any, id: string) => {
  await $.turn.start({ text: 'go', turnId: id })
  await $.turn.complete({ answer: '', durationMs: 10, isAborted: false, turnId: id, agentId: null, reason: 'answer' } as never)
}

test('al terminar el turno avisa una vez, y otra solo tras cinco compactaciones más', async ($, on) => {
  const avisos = motor(on)
  await $.session.start({ cwd: '/x/p', surface: 'terminal', isInteractive: true } as never)
  const delCambio = () => avisos.filter(t => t.includes('compactaciones'))
  await compactar($, 4)
  await turno($, 'T1')
  expect(delCambio()).toHaveLength(0)
  await compactar($, 1)
  await turno($, 'T2')
  await turno($, 'T3')
  expect(delCambio()).toEqual(['Sesión cargada: 5 compactaciones · pide guardar el handoff y luego /clear'])
  await compactar($, 5)
  await turno($, 'T4')
  expect(delCambio()).toHaveLength(2)
})

test('tras /clear vuelve a contar y a avisar', async ($, on) => {
  const avisos = motor(on)
  await $.session.start({ cwd: '/x/p', surface: 'terminal', isInteractive: true } as never)
  await compactar($, 5)
  await turno($, 'T1')
  await $.session.end({ reason: 'clear' } as never)
  await compactar($, 5)
  await turno($, 'T2')
  expect(avisos.filter(t => t.includes('compactaciones'))).toHaveLength(2)
})

const panel = {
  plugin: 'tablero',
  component: 'Pane' as const,
  requestId: 'tablero',
  surface: 'terminal' as const,
  props: { title: 'Tablero', isFocused: true, bodyColumns: 100, placement: 'dock' as const, scroll: { offset: 0, bodyRows: 70 }, view: {} },
}

test('la vista de lista, la de siempre, lleva el aviso arriba y solo cuando toca', async ($, on) => {
  motor(on)
  await $.session.start({ cwd: '/x/p', surface: 'terminal', isInteractive: true } as never)
  await compactar($, 4)
  const antes = await $.ui.mount(panel)
  expect(await antes.find({ text: /Sesión cargada/ })).toBeUndefined()
  await antes.unmount()
  await compactar($, 1)
  const ui = await $.ui.mount(panel)
  expect(await ui.find({ text: /Sesión cargada: 5 compactaciones · pide guardar el handoff y luego \/clear/ })).toBeDefined()
  await ui.unmount()
})

test('a mitad de un turno largo ya sabe si el handoff es reciente', async ($, on) => {
  motor(on, true)
  await $.session.start({ cwd: '/x/p', surface: 'terminal', isInteractive: true } as never)
  await compactar($, 5)
  const ui = await $.ui.mount(panel)
  expect(await ui.find({ text: /handoff de hace \d+ min · escribe \/clear/ })).toBeDefined()
  await ui.unmount()
})
