import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

// En cuentas de organización el plugin de seguridad se salta `classic.UserPromptSubmit` y `prompt.compose`:
// el modo de permisos y las reglas de planes tienen que llegar por `prompt.submit`.

const motor = (on: On) => {
  mock.clock(on)
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('ui.status', () => ({ value: undefined }))
  on('command.register', () => ({ value: { command: 'tablero' } }))
  on('prompt.submit', (_$, e) => ({ text: e.text, context: e.context }))
}

const modoDelMotor = (on: On, modo: string) =>
  on('state.get', { plugin: 'engine', key: 'mode' }, () => ({ value: { value: modo, version: 1 } }))

const compose = { sections: [], model: 'claude-opus-5-5', promptModel: 'claude-opus-5-5', surfaces: ['terminal'], tools: [], outputStyle: null, traits: [] } as never

const pane = {
  plugin: 'tablero',
  component: 'Pane' as const,
  requestId: 'tablero',
  surface: 'terminal' as const,
  props: { title: 'Tablero', isFocused: true, bodyColumns: 100, placement: 'dock' as const, scroll: { offset: 0, bodyRows: 90 }, view: {} },
}

/** El texto de un árbol dibujado, sin colores. */
const plano = (n: unknown): string =>
  typeof n === 'string' || typeof n === 'number'
    ? String(n)
    : n && typeof n === 'object' && Array.isArray((n as { children?: unknown[] }).children)
      ? (n as { children: unknown[] }).children.map(plano).join('')
      : ''

const texto = async ($: { ui: { mount: (p: never) => Promise<{ drawn: () => Promise<unknown>; unmount: () => Promise<void> }> } }) => {
  const ui = await $.ui.mount(pane as never)
  const s = plano(await ui.drawn())
  await ui.unmount()
  return s
}

// En modo automático un `ask` lo responde el clasificador, no la persona: la franja no dice TE ESPERA. Aquí el
// modo llega solo por `engine/mode` en prompt.submit (sin classic.UserPromptSubmit ni agent.spawn).
const preguntarConModo = async ($: any, on: On, modo: string) => {
  motor(on)
  on('ui.open', () => ({ value: { isPlaced: true as const } }))
  on('session.cwd', () => ({ value: '/work' }))
  on('session.model', () => ({ value: 'claude-sonnet-5-5' }))
  on('session.id', () => ({ value: 's' }))
  on('env.get', () => ({ value: '/casa' }))
  on('fs.read', () => {
    throw new Error('ENOENT')
  })
  on('turn.start', (_$, e) => ({ turnId: e.turnId }))
  on('tool.check', () => ({ decision: 'ask' }))
  modoDelMotor(on, modo)
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true } as never)
  await $.prompt.submit({ text: 'hola' })
  await $.turn.start({ text: 'hola', turnId: 'T1' })
  await $.tool.check({ tool: 'Bash', input: { command: 'ls' }, tool_use_id: 'k1' } as never)
  return texto($)
}

test('el modo auto de engine/mode se anota en prompt.submit: el ask no deja la franja en TE ESPERA', { options: { layout: 'mapa' } }, async ($, on) => {
  expect(await preguntarConModo($, on, 'auto')).not.toContain('T E   E S P E R A')
})

test('con el modo default de engine/mode, el mismo ask sí deja la franja en TE ESPERA', { options: { layout: 'mapa' } }, async ($, on) => {
  expect(await preguntarConModo($, on, 'default')).toContain('T E   E S P E R A')
})

test('sin prompt.compose, el primer prompt.submit lleva las reglas de planes en context', async ($, on) => {
  motor(on)
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true } as never)
  const r = await $.prompt.submit({ text: 'hola' })
  expect(r.context).toHaveLength(1)
  expect(r.context?.[0]).toContain('mcp__tablero__plan_progress')
})

test('las reglas de planes conservan el context que ya traía el prompt', async ($, on) => {
  motor(on)
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true } as never)
  const r = await $.prompt.submit({ text: 'hola', context: ['otra nota'] } as never)
  expect(r.context).toHaveLength(2)
  expect(r.context?.[0]).toBe('otra nota')
})

test('después de un prompt.compose las reglas ya no viajan en context', async ($, on) => {
  motor(on)
  on('prompt.compose', () => ({ sections: [] }))
  await $.session.start({ cwd: '/work', surface: 'terminal', isInteractive: true } as never)
  await $.prompt.compose(compose)
  const r = await $.prompt.submit({ text: 'hola' })
  expect(r.context ?? []).toEqual([])
})
