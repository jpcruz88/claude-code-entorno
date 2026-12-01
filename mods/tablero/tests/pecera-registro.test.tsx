import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

// La pecera dentro del panel: `p` alterna entre la lista y la pecera. Se abre a petición, se anima solo con trabajo y a la vista, y se para al cerrarla.

const pane = (bodyColumns = 66, bodyRows = 30, surface: 'terminal' | 'desktop' = 'terminal') =>
  ({
    plugin: 'tablero',
    component: 'Pane' as const,
    requestId: 'tablero',
    surface,
    props: { title: 'x', isFocused: true, bodyColumns, placement: 'dock' as const, scroll: { offset: 0, bodyRows }, view: {} },
  }) as never

const motor = (on: On) => {
  const reloj = mock.clock(on)
  const m = { reloj, blits: [] as string[], abiertos: [] as string[], montado: true, invalidaciones: 0 }
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.end', (_$, e) => ({ sessionId: e.sessionId }))
  on('session.id', () => ({ value: 'abc' }))
  on('session.cwd', () => ({ value: '/x/p' }))
  on('session.model', () => ({ value: 'claude-opus-5-5' }))
  on('ui.status', () => ({ value: undefined }))
  on('ui.invalidate', (_$, e, next) => {
    m.invalidaciones += 1
    return next(e)
  })
  on('ui.open', (_$, e) => {
    m.abiertos.push(String((e as { id: string }).id))
    return { value: { isPlaced: true as const } }
  })
  on('ui.close', () => ({ value: undefined }))
  on('ui.blit', (_$, e) => {
    m.blits.push((e as { cells: string }).cells)
    return { value: m.montado ? {} : { deny: 'no Raster of its own is mounted' } } as never
  })
  on('tool.register', () => ({ value: { tool: 'mcp__tablero__plan_progress' } }))
  on('command.register', () => ({ value: { command: 'tablero' } }))
  on('turn.start', (_$, e) => ({ turnId: e.turnId }))
  on('turn.complete', () => ({ text: '' }) as never)
  return m
}

const iniciar = ($: any) => $.session.start({ cwd: '/x/p', surface: 'terminal', isInteractive: true })
const trabajar = ($: any) => $.turn.start({ text: 'go', turnId: 'T1' })
const acabar = ($: any) => $.turn.complete({ answer: '', durationMs: 10, isAborted: false, turnId: 'T1', agentId: null, reason: 'answer' })
/** Cuadros que se pintan mientras corre `ms` de reloj. */
const durante = async (m: ReturnType<typeof motor>, ms: number) => {
  const antes = m.blits.length
  await m.reloj.advance(ms)
  return m.blits.length - antes
}

/** El panel con la pecera puesta. */
const conPecera = async ($: any, bodyColumns = 66, bodyRows = 30) => {
  await $.command.run({ command: 'tablero', args: 'pecera' } as never)
  return $.ui.mount(pane(bodyColumns, bodyRows))
}

test('al iniciar se ve la lista; /tablero pecera pone la pecera y la quita', async ($, on) => {
  motor(on)
  await iniciar($)
  const ui = await $.ui.mount(pane(100, 70))
  expect(await ui.find({ key: 'agua' })).toBeUndefined()
  const r = await $.command.run({ command: 'tablero', args: 'pecera' } as never)
  expect((r as { text: string }).text).toContain('Pecera abierta')
  expect(await ui.find({ key: 'agua' })).toBeDefined()
  await $.command.run({ command: 'tablero', args: 'pecera' } as never)
  expect(await ui.find({ key: 'agua' })).toBeUndefined()
  await ui.unmount()
})

test('la tecla p pone la pecera y la quita', async ($, on) => {
  motor(on)
  await iniciar($)
  const ui = await $.ui.mount(pane(100, 70))
  await ui.press({ key: 'pecera-abrir' })
  expect(await ui.find({ key: 'agua' })).toBeDefined()
  await ui.press({ key: 'pecera-cerrar' })
  expect(await ui.find({ key: 'agua' })).toBeUndefined()
  expect(await ui.find({ text: /^TABLERO/ })).toBeDefined()
  await ui.unmount()
})

test('con la pecera puesta, el reloj de la lista no redibuja el panel', async ($, on) => {
  const m = motor(on)
  await iniciar($)
  await trabajar($)
  const ui = await conPecera($)
  await m.reloj.advance(1_000)
  const antes = m.invalidaciones
  await m.reloj.advance(3_000)
  expect(m.invalidaciones - antes).toBe(0)
  await ui.unmount()
})

test('con la sesión trabajando se anima a unos 8 cuadros por segundo', async ($, on) => {
  const m = motor(on)
  await iniciar($)
  await trabajar($)
  const ui = await conPecera($)
  await m.reloj.advance(1_000)
  const n = await durante(m, 1_000)
  expect(n >= 6 && n <= 10).toBe(true)
  await ui.unmount()
})

test('en reposo se queda quieta, y vuelve a nadar cuando hay trabajo', async ($, on) => {
  const m = motor(on)
  await iniciar($)
  const ui = await conPecera($)
  await m.reloj.advance(3_000)
  expect(await durante(m, 5_000)).toBe(0)
  await trabajar($)
  await m.reloj.advance(1_500)
  expect((await durante(m, 1_000)) >= 6).toBe(true)
  await acabar($)
  await m.reloj.advance(2_000)
  expect(await durante(m, 3_000)).toBe(0)
  await ui.unmount()
})

test('detrás de otra pestaña (blit rechazado) baja a un intento por segundo y se recupera al volver', async ($, on) => {
  const m = motor(on)
  await iniciar($)
  await trabajar($)
  const ui = await conPecera($)
  await m.reloj.advance(1_000)
  m.montado = false
  await m.reloj.advance(1_000)
  expect((await durante(m, 3_000)) <= 3).toBe(true)
  m.montado = true
  await m.reloj.advance(2_000)
  expect((await durante(m, 1_000)) >= 6).toBe(true)
  await ui.unmount()
})

test('al volver a la lista o cerrar el panel se para del todo', async ($, on) => {
  const m = motor(on)
  await iniciar($)
  await trabajar($)
  const ui = await conPecera($)
  await m.reloj.advance(1_000)
  await ui.press({ key: 'pecera-cerrar' })
  expect(await durante(m, 3_000)).toBe(0)
  await ui.press({ key: 'pecera-abrir' })
  await m.reloj.advance(1_000)
  await $.command.run({ command: 'tablero', args: 'cerrar' } as never)
  expect(await durante(m, 3_000)).toBe(0)
  await ui.unmount()
})

test('con la animación apagada no se mueve aunque haya trabajo', { options: { animacion: false } }, async ($, on) => {
  const m = motor(on)
  await iniciar($)
  await trabajar($)
  const ui = await conPecera($)
  await m.reloj.advance(3_000)
  expect(await durante(m, 4_000)).toBe(0)
  await ui.unmount()
})

test('una leyenda dice qué es cada cosa', async ($, on) => {
  motor(on)
  await iniciar($)
  const ui = await conPecera($)
  expect(await ui.find({ text: /Haiku/ })).toBeDefined()
  expect(await ui.find({ text: /! te espera/ })).toBeDefined()
  await ui.unmount()
})

test('si no cabe, lo dice en vez de dibujarla', async ($, on) => {
  motor(on)
  await iniciar($)
  const ui = await conPecera($, 30, 8)
  expect(await ui.find({ text: /no cabe/ })).toBeDefined()
  await ui.unmount()
})

test('fuera de la terminal no se ofrece, y con ella puesta se sigue viendo la lista', async ($, on) => {
  motor(on)
  await iniciar($)
  const ui = await $.ui.mount(pane(100, 70, 'desktop'))
  expect(await ui.find({ key: 'pecera-abrir' })).toBeUndefined()
  await $.command.run({ command: 'tablero', args: 'pecera' } as never)
  expect(await ui.find({ key: 'agua' })).toBeUndefined()
  expect(await ui.find({ text: /^TABLERO/ })).toBeDefined()
  await ui.unmount()
})
