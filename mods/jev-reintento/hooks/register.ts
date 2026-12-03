import type { EngineInterface, Register } from 'claude-code'
import { type Cuentas, normalizarError, registrarFallo, reiniciar } from './cuenta'

const INTERPRETES = [['python3'], ['py', '-3'], ['python']]
const TIMEOUT_MS = 10_000

// El estado vive en cada registro (uno por carga del mod), no en el módulo: las pruebas no se arrastran.
type Estado = { cuentas: Cuentas; funciono?: string[] }

// Solo se pasa al siguiente intérprete si este no arrancó: no se pudo lanzar (un rechazo rápido) o salió
// con código != 0 y sin stdout. Salida vacía con código 0, JSON inválido o timeout: null, sin reintentar.
// `process.run` rechaza igual por «no existe» que por timeout, sin tipo que los distinga: se mide el tiempo.
const consultar = async ($: EngineInterface, estado: Estado, sesion: string, herramienta: string, error: string) => {
  try {
    const home = (await $.env.get('HOME')) || (await $.env.get('USERPROFILE'))
    if (!home) return null
    const script = `${home}/.claude/hooks/jev-reintento.py`
    await $.fs.stat(script)
    const stdin = JSON.stringify({ session_id: sesion, tool_name: herramienta, error })
    const previo = estado.funciono
    const orden = previo ? [previo, ...INTERPRETES.filter(i => i !== previo)] : INTERPRETES
    for (const interp of orden) {
      const inicio = await $.clock.now()
      let r
      try {
        r = await $.process.run([...interp, script, '--consultar'], { stdin, timeoutMs: TIMEOUT_MS })
      } catch {
        if ((await $.clock.now()) - inicio >= TIMEOUT_MS - 500) return null
        continue
      }
      const salida = r.stdout.trim()
      if (r.exitCode !== 0 && !salida) continue
      estado.funciono = interp
      if (!salida) return null
      const nota = JSON.parse(salida).hookSpecificOutput?.additionalContext
      return typeof nota === 'string' && nota ? nota : null
    }
  } catch {
    // sin Jev el hook calla
  }
  return null
}

export const register: Register = on => {
  const estado: Estado = { cuentas: new Map() }

  on('classic.PostToolUse', (_$, e, next) => {
    reiniciar(estado.cuentas, e.session_id, e.tool_name)
    return next(e)
  }).catch(($, e, next) => next(e))

  on('classic.PostToolUseFailure', async ($, e, next) => {
    const r = await next(e)
    if (e.is_interrupt) return r
    if (registrarFallo(estado.cuentas, e.session_id, e.tool_name, normalizarError(e.error)) !== 2) return r
    const nota = await consultar($, estado, e.session_id, e.tool_name, e.error)
    if (!nota) return r
    return { ...r, additionalContext: [...(r.additionalContext ?? []), nota] }
  }).catch(($, e, next) => next(e))
}
