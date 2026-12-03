import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

// El tablero escribe ~/.claude/jev/limites.json con el uso de la cuenta, para quien no tiene statusline.

// En Windows el motor resuelve las rutas con unidad y barras invertidas: se comparan en forma POSIX.
const posix = (ruta: unknown) => String(ruta).replace(/^[A-Za-z]:/, '').replaceAll('\\', '/')

const motor = (on: On, o: { escrituraFalla?: boolean; sinCasa?: boolean } = {}) => {
  const reloj = mock.clock(on)
  const escritos: { ruta: string; texto: string }[] = []
  const LIMITES = '/h/.claude/jev/limites.json'
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.id', () => ({ value: 'abc' }))
  on('ui.status', () => ({ value: undefined }))
  on('tool.register', () => ({ value: { tool: 'mcp__tablero__plan_progress' } }))
  on('command.register', () => ({ value: { command: 'tablero' } }))
  on('env.get', (_$, e) => ({ value: e.name === 'HOME' && !o.sinCasa ? '/h' : undefined }))
  on('fs.read', () => {
    throw new Error('ENOENT')
  })
  on('fs.write', (_$, e) => {
    if (o.escrituraFalla) throw new Error('disco lleno')
    escritos.push({ ruta: posix(e.path), texto: String(e.text) })
    return { value: undefined }
  })
  on('session.measure', (_$, e) => ({ changed: e.changed }))
  return { reloj, escritos, aLimites: () => escritos.filter(x => x.ruta === LIMITES) }
}

const cupo = { kind: 'five_hour', percentUsed: 19, resetsAt: '2030-03-17T12:00:00Z' }
// La escritura va en segundo plano (`void`): se deja correr el reloj un poco para que termine.
const medir = async ($: any, reloj: { advance: (ms: number) => Promise<unknown> }, changed: string[]) => {
  const r = await $.session.measure({ context: { window: 200_000 }, rateLimits: [cupo], changed })
  await reloj.advance(1)
  return r
}

// Sin rename: ese evento de fs no existe en Claude Code 2.1.331, y nombrarlo (también aquí) impide cargar el módulo.
test('un cambio en los cupos escribe limites.json directo, sin temporal', async ($, on) => {
  const { escritos, reloj } = motor(on)
  await medir($, reloj, ['rateLimits'])
  expect(escritos.map(x => x.ruta)).toEqual(['/h/.claude/jev/limites.json'])
  expect(JSON.parse(escritos[0]!.texto).five_hour.usado).toBe(19)
})

test('una medición solo de contexto antes de 60 s no vuelve a escribir', async ($, on) => {
  const { aLimites, reloj } = motor(on)
  await medir($, reloj, ['rateLimits'])
  await reloj.advance(10_000)
  await medir($, reloj, ['context'])
  expect(aLimites()).toHaveLength(1)
})

test('una medición solo de contexto pasados 60 s sí escribe', async ($, on) => {
  const { aLimites, reloj } = motor(on)
  await medir($, reloj, ['rateLimits'])
  await reloj.advance(61_000)
  await medir($, reloj, ['context'])
  expect(aLimites()).toHaveLength(2)
})

test('si la escritura falla, la medición resuelve igual', async ($, on) => {
  const { reloj } = motor(on, { escrituraFalla: true })
  await expect(medir($, reloj, ['rateLimits'])).resolves.toBeDefined()
})

test('sin HOME ni USERPROFILE no escribe nada (ni «undefined/.claude/jev»)', async ($, on) => {
  const { escritos, reloj } = motor(on, { sinCasa: true })
  await medir($, reloj, ['rateLimits'])
  expect(escritos).toEqual([])
})
