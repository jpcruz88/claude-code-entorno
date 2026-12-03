import type { EngineInterface, Register } from 'claude-code'
import { type Cuentas, normalizarError, registrarFallo, reiniciar } from './cuenta'

const INTERPRETES = [['python3'], ['py', '-3'], ['python']]
const cuentas: Cuentas = new Map()
let funciono: string[] | undefined

const consultar = async ($: EngineInterface, sesion: string, herramienta: string, error: string) => {
  try {
    const home = (await $.env.get('HOME')) || (await $.env.get('USERPROFILE'))
    if (!home) return null
    const script = `${home}/.claude/hooks/jev-reintento.py`
    await $.fs.stat(script)
    const stdin = JSON.stringify({ session_id: sesion, tool_name: herramienta, error })
    const orden = funciono ? [funciono, ...INTERPRETES.filter(i => i !== funciono)] : INTERPRETES
    for (const interp of orden) {
      try {
        const r = await $.process.run([...interp, script, '--consultar'], { stdin, timeoutMs: 10_000 })
        if (r.exitCode !== 0 && !r.stdout) continue
        funciono = interp
        const nota = JSON.parse(r.stdout).hookSpecificOutput?.additionalContext
        return typeof nota === 'string' && nota ? nota : null
      } catch {
        continue
      }
    }
  } catch {
    // sin Jev el hook calla
  }
  return null
}

export const register: Register = on => {
  on('classic.PostToolUse', (_$, e, next) => {
    reiniciar(cuentas, e.session_id, e.tool_name)
    return next(e)
  }).catch(($, e, next) => next(e))

  on('classic.PostToolUseFailure', async ($, e, next) => {
    const r = await next(e)
    if (e.is_interrupt) return r
    if (registrarFallo(cuentas, e.session_id, e.tool_name, normalizarError(e.error)) !== 2) return r
    const nota = await consultar($, e.session_id, e.tool_name, e.error)
    if (!nota) return r
    return { ...r, additionalContext: [...(r.additionalContext ?? []), nota] }
  }).catch(($, e, next) => next(e))
}
