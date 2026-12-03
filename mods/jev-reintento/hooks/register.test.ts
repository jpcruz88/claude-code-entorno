import { expect, mock, test } from 'claude-code/testing'

const NOTA =
  'Jev (p=0.88): parar y preguntar al usuario. Mismo error dos veces en Bash.'
const SALIDA = JSON.stringify({
  hookSpecificOutput: { hookEventName: 'PostToolUseFailure', additionalContext: NOTA },
})

type Opciones = { fallan?: number; todosFallan?: boolean; stdout?: string; exitCode?: number; timeout?: boolean }

function preparar(on: any, o: Opciones = {}) {
  const reloj = mock.clock(on)
  const llamadas: { argv: string[]; stdin?: string }[] = []
  on('classic.PostToolUseFailure', () => ({ value: {} }))
  on('classic.PostToolUse', () => ({ value: {} }))
  on('env.get', () => ({ value: '/h' }))
  on('fs.stat', () => ({ value: { size: 1, mtimeMs: 0, kind: 'file', isLink: false } }))
  on('process.run', async (_$: unknown, e: { argv: string[]; init?: { stdin?: string } }) => {
    llamadas.push({ argv: [...e.argv], stdin: e.init?.stdin })
    if (o.timeout) {
      await reloj.advance(10_000)
      throw new Error('timed out')
    }
    if (o.todosFallan || llamadas.length <= (o.fallan ?? 0)) throw new Error('ENOENT')
    return { value: { exitCode: o.exitCode ?? 0, stdout: o.stdout ?? SALIDA, stderr: '' } }
  })
  return llamadas
}

const fallo = (sesion: string, extra: object = {}) => ({
  session_id: sesion,
  tool_name: 'Bash',
  tool_input: { command: 'ls /a/b' },
  tool_use_id: 't1',
  error: 'No existe /a/b 12',
  ...extra,
})

test('el segundo fallo igual consulta a Jev y devuelve la nota', async ($, on) => {
  const llamadas = preparar(on)

  const r1 = await $.classic.PostToolUseFailure(fallo('s1'))
  const r2 = await $.classic.PostToolUseFailure(fallo('s1'))

  expect(r1.additionalContext).toBeUndefined()
  expect(r2.additionalContext).toEqual([NOTA])
  expect(llamadas).toHaveLength(1)
  expect(llamadas[0].argv.slice(-2)).toEqual(['/h/.claude/hooks/jev-reintento.py', '--consultar'])
  expect(JSON.parse(llamadas[0].stdin ?? '{}').tool_name).toBe('Bash')
})

test('un éxito no lanza procesos y reinicia la cuenta', async ($, on) => {
  const llamadas = preparar(on)

  await $.classic.PostToolUseFailure(fallo('s2'))
  await $.classic.PostToolUse({
    session_id: 's2',
    tool_name: 'Bash',
    tool_input: {},
    tool_response: {},
    tool_use_id: 't2',
  })
  await $.classic.PostToolUseFailure(fallo('s2'))

  expect(llamadas).toHaveLength(0)
})

test('una interrupción no cuenta', async ($, on) => {
  const llamadas = preparar(on)

  await $.classic.PostToolUseFailure(fallo('s3', { is_interrupt: true }))
  await $.classic.PostToolUseFailure(fallo('s3', { is_interrupt: true }))

  expect(llamadas).toHaveLength(0)
})

test('si python3 no arranca prueba py -3', async ($, on) => {
  const llamadas = preparar(on, { fallan: 1 })

  await $.classic.PostToolUseFailure(fallo('s4'))
  const r = await $.classic.PostToolUseFailure(fallo('s4'))

  expect(llamadas).toHaveLength(2)
  expect(llamadas[0].argv[0]).toBe('python3')
  expect(llamadas[1].argv.slice(0, 2)).toEqual(['py', '-3'])
  expect(r.additionalContext).toEqual([NOTA])
})

test('sin intérprete calla', async ($, on) => {
  preparar(on, { todosFallan: true })

  await $.classic.PostToolUseFailure(fallo('s5'))
  const r = await $.classic.PostToolUseFailure(fallo('s5'))

  expect(r.additionalContext).toBeUndefined()
})

test('código 0 con stdout vacío: una sola consulta y sin nota', async ($, on) => {
  const llamadas = preparar(on, { stdout: '' })

  await $.classic.PostToolUseFailure(fallo('s6'))
  const r = await $.classic.PostToolUseFailure(fallo('s6'))

  expect(llamadas).toHaveLength(1)
  expect(r.additionalContext).toBeUndefined()
})

test('un timeout no prueba otro intérprete', async ($, on) => {
  const llamadas = preparar(on, { timeout: true })

  await $.classic.PostToolUseFailure(fallo('s7'))
  const r = await $.classic.PostToolUseFailure(fallo('s7'))

  expect(llamadas).toHaveLength(1)
  expect(r.additionalContext).toBeUndefined()
})

test('un código distinto de 0 sin stdout sí prueba el siguiente intérprete', async ($, on) => {
  const llamadas = preparar(on, { stdout: '', exitCode: 9009 })

  await $.classic.PostToolUseFailure(fallo('s8'))
  await $.classic.PostToolUseFailure(fallo('s8'))

  expect(llamadas.map(l => l.argv[0])).toEqual(['python3', 'py', 'python'])
})

test('un JSON inválido no prueba otro intérprete', async ($, on) => {
  const llamadas = preparar(on, { stdout: 'no es json' })

  await $.classic.PostToolUseFailure(fallo('s9'))
  const r = await $.classic.PostToolUseFailure(fallo('s9'))

  expect(llamadas).toHaveLength(1)
  expect(r.additionalContext).toBeUndefined()
})
