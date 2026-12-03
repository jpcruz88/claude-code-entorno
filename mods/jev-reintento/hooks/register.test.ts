import { expect, mock, test } from 'claude-code/testing'

const NOTA =
  'Jev (p=0.88): parar y preguntar al usuario. Mismo error dos veces en Bash.'
const SALIDA = JSON.stringify({
  hookSpecificOutput: { hookEventName: 'PostToolUseFailure', additionalContext: NOTA },
})

type Opciones = { fallan?: number; todosFallan?: boolean; stdout?: string; exitCode?: number; timeout?: boolean }
type Resultado = { isError?: true; result: unknown; text?: string } | { deny: string }

const ERROR: Resultado = { isError: true, result: 'No existe /a/b 12', text: 'No existe /a/b 12' }
const EXITO: Resultado = { result: {} }

// `resultado` es lo que contesta la herramienta; la prueba lo cambia entre llamadas.
function preparar(on: any, o: Opciones = {}) {
  const reloj = mock.clock(on)
  const llamadas: { argv: string[]; stdin?: string }[] = []
  const herramienta: { resultado: Resultado | (($: any) => Promise<Resultado>) } = { resultado: ERROR }
  on('tool.call', ($: any) => (typeof herramienta.resultado === 'function' ? herramienta.resultado($) : herramienta.resultado))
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
  return { llamadas, herramienta }
}

const bash = (extra: object = {}) => ({ tool: 'Bash', command: 'ls /a/b', ...extra }) as const

test('el segundo fallo igual consulta a Jev y devuelve la nota', async ($, on) => {
  const { llamadas } = preparar(on)

  const r1 = await $.tool.call(bash())
  const r2 = await $.tool.call(bash())

  expect(r1.context).toBeUndefined()
  expect(r2.context).toEqual([NOTA])
  expect(llamadas).toHaveLength(1)
  expect(llamadas[0].argv.slice(-2)).toEqual(['/h/.claude/hooks/jev-reintento.py', '--consultar'])
  const entrada = JSON.parse(llamadas[0].stdin ?? '{}')
  expect(entrada.tool_name).toBe('Bash')
  expect(entrada.error).toBe('No existe /a/b 12')
})

test('un éxito no lanza procesos y reinicia la cuenta', async ($, on) => {
  const { llamadas, herramienta } = preparar(on)

  await $.tool.call(bash())
  herramienta.resultado = EXITO
  await $.tool.call(bash())
  herramienta.resultado = ERROR
  await $.tool.call(bash())

  expect(llamadas).toHaveLength(0)
})

test('un deny no cuenta', async ($, on) => {
  const { llamadas, herramienta } = preparar(on)
  herramienta.resultado = { deny: 'no' }

  await $.tool.call(bash())
  await $.tool.call(bash())

  expect(llamadas).toHaveLength(0)
})

test('cada subagente cuenta aparte', async ($, on) => {
  const { llamadas } = preparar(on)

  await $.tool.call(bash())
  await $.tool.call(bash({ agentId: 'a1' }))
  expect(llamadas).toHaveLength(0)

  const r = await $.tool.call(bash({ agentId: 'a1' }))
  expect(llamadas).toHaveLength(1)
  expect(r.context).toEqual([NOTA])
})

test('si python3 no arranca prueba py -3', async ($, on) => {
  const { llamadas } = preparar(on, { fallan: 1 })

  await $.tool.call(bash())
  const r = await $.tool.call(bash())

  expect(llamadas).toHaveLength(2)
  expect(llamadas[0].argv[0]).toBe('python3')
  expect(llamadas[1].argv.slice(0, 2)).toEqual(['py', '-3'])
  expect(r.context).toEqual([NOTA])
})

test('sin intérprete calla', async ($, on) => {
  preparar(on, { todosFallan: true })

  await $.tool.call(bash())
  const r = await $.tool.call(bash())

  expect(r.context).toBeUndefined()
})

test('código 0 con stdout vacío: una sola consulta y sin nota', async ($, on) => {
  const { llamadas } = preparar(on, { stdout: '' })

  await $.tool.call(bash())
  const r = await $.tool.call(bash())

  expect(llamadas).toHaveLength(1)
  expect(r.context).toBeUndefined()
})

test('un timeout no prueba otro intérprete', async ($, on) => {
  const { llamadas } = preparar(on, { timeout: true })

  await $.tool.call(bash())
  const r = await $.tool.call(bash())

  expect(llamadas).toHaveLength(1)
  expect(r.context).toBeUndefined()
})

test('un código distinto de 0 sin stdout sí prueba el siguiente intérprete', async ($, on) => {
  const { llamadas } = preparar(on, { stdout: '', exitCode: 9009 })

  await $.tool.call(bash())
  await $.tool.call(bash())

  expect(llamadas.map(l => l.argv[0])).toEqual(['python3', 'py', 'python'])
})

test('un JSON inválido no prueba otro intérprete', async ($, on) => {
  const { llamadas } = preparar(on, { stdout: 'no es json' })

  await $.tool.call(bash())
  const r = await $.tool.call(bash())

  expect(llamadas).toHaveLength(1)
  expect(r.context).toBeUndefined()
})
