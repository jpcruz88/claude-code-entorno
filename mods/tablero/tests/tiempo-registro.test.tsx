import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

// La sección Tiempo: en qué se va el tiempo de los turnos del lead.

const pane = (bodyColumns: number) => ({
  plugin: 'tablero',
  component: 'Pane' as const,
  requestId: 'tablero',
  surface: 'terminal' as const,
  props: { title: 'Tablero', isFocused: true, bodyColumns, placement: 'dock' as const, scroll: { offset: 0, bodyRows: 70 }, view: {} },
})

const MIN = 60_000
/** Una pregunta tarda 8 min; cualquier otra herramienta, 1. */
const motor = (on: On) => {
  const reloj = mock.clock(on)
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.id', () => ({ value: 'abc' }))
  on('session.cwd', () => ({ value: '/x/p' }))
  on('ui.status', () => ({ value: undefined }))
  on('tool.register', () => ({ value: { tool: 'mcp__tablero__plan_progress' } }))
  on('command.register', () => ({ value: { command: 'tablero' } }))
  on('turn.start', (_$, e) => ({ turnId: e.turnId }))
  on('turn.complete', () => ({ text: '' }) as never)
  on('tool.call', async (_$, e) => {
    await reloj.advance((String(e.tool) === 'AskUserQuestion' ? 8 : 1) * MIN)
    return { result: {}, text: 'ok' }
  })
  return reloj
}

const iniciar = async ($: any) => {
  await $.session.start({ cwd: '/x/p', surface: 'terminal', isInteractive: true })
  await $.turn.start({ text: 'go', turnId: 'T1' })
}
const acabar = ($: any) => $.turn.complete({ answer: '', durationMs: 10, isAborted: false, turnId: 'T1', agentId: null, reason: 'answer' } as never)
const abrirSeccion = async (ui: any) => {
  await ui.press({ key: 'tiempo-plegar' })
}

test('plegada, una línea dice el total y en qué se fue más', async ($, on) => {
  const reloj = motor(on)
  await iniciar($)
  await $.tool.call({ tool: 'Bash', command: 'ls', tool_use_id: 'b' } as never)
  await $.tool.call({ tool: 'AskUserQuestion', questions: [], tool_use_id: 'q' } as never)
  await acabar($)
  await reloj.advance(5 * MIN)
  const ui = await $.ui.mount(pane(100))
  expect(await ui.find({ text: /^Tiempo +9m00s en turnos · lo que más: esperando tu respuesta 8m00s/ })).toBeDefined()
  await ui.unmount()
})

test('abierta, una fila por clase con su tiempo y las herramientas que más tardaron', async ($, on) => {
  motor(on)
  await iniciar($)
  await $.tool.call({ tool: 'Bash', command: 'ls', tool_use_id: 'b' } as never)
  await $.tool.call({ tool: 'mcp__servidor__leer', tool_use_id: 'm' } as never)
  await $.tool.call({ tool: 'AskUserQuestion', questions: [], tool_use_id: 'q' } as never)
  await acabar($)
  const ui = await $.ui.mount(pane(100))
  await abrirSeccion(ui)
  expect(await ui.find({ text: /^Esperando tu respuesta +█.* 8m00s/ })).toBeDefined()
  expect(await ui.find({ text: /^Herramientas +█.* 2m00s +Bash 1m00s · leer 1m00s/ })).toBeDefined()
  await ui.unmount()
})

test('mientras espera, el tiempo corre en vivo', async ($, on) => {
  const reloj = motor(on)
  await iniciar($)
  await reloj.advance(7 * MIN)
  const ui = await $.ui.mount(pane(100))
  expect(await ui.find({ text: /^Tiempo +7m00s en turnos/ })).toBeDefined()
  await ui.unmount()
})

test('un permiso que contesta la persona es espera hasta que la herramienta corre', async ($, on) => {
  const reloj = motor(on)
  on('tool.check', () => ({ decision: 'ask' }))
  on('tool.run', () => ({ result: {}, text: 'ok' }) as never)
  await iniciar($)
  await $.tool.check({ tool: 'Bash', input: { command: 'ls' }, tool_use_id: 'b' } as never)
  await reloj.advance(3 * MIN)
  await $.tool.run({ tool: 'Bash', command: 'ls', tool_use_id: 'b' } as never)
  await reloj.advance(1 * MIN)
  await acabar($)
  const ui = await $.ui.mount(pane(100))
  await abrirSeccion(ui)
  expect(await ui.find({ text: /^Esperando tu respuesta +█.* 3m00s/ })).toBeDefined()
  expect(await ui.find({ text: /^Hooks y lo demás +█.* 1m00s/ })).toBeDefined()
  await ui.unmount()
})

test('lo de un subagente no cuenta', async ($, on) => {
  motor(on)
  await iniciar($)
  await $.tool.call({ tool: 'Bash', command: 'ls', tool_use_id: 's', agentId: 'a1' } as never)
  await acabar($)
  const ui = await $.ui.mount(pane(100))
  await abrirSeccion(ui)
  expect(await ui.find({ text: /^Herramientas/ })).toBeUndefined()
  await ui.unmount()
})

test('tras un cierre brusco, lo que quedó abierto no suma las horas que la sesión estuvo cerrada', async ($, on) => {
  const reloj = motor(on)
  await iniciar($)
  await reloj.advance(2 * MIN)
  await $.session.start({ cwd: '/x/p', surface: 'terminal', isInteractive: true })
  await reloj.advance(5 * MIN)
  const ui = await $.ui.mount(pane(100))
  expect(await ui.find({ text: /^Tiempo/ })).toBeUndefined()
  await ui.unmount()
})

test('con extras sin tiempo no hay sección', { options: { extras: 'git' } }, async ($, on) => {
  const reloj = motor(on)
  await iniciar($)
  await reloj.advance(7 * MIN)
  const ui = await $.ui.mount(pane(100))
  expect(await ui.find({ text: /^Tiempo/ })).toBeUndefined()
  await ui.unmount()
})
