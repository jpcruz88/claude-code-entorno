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

  // Los hooks classic.* de un mod de usuario los salta el plugin de organización: se usa tool.call.
  on('tool.call', async ($, e, next) => {
    const r = await next(e)
    // Solo cuentan las llamadas del motor (el modelo o un subagente), no las que hace otro plugin con $.tool.call.
    if (next.origin.plugin !== 'engine' || r.deny !== undefined) return r
    // Una llamada que el usuario interrumpió llega con la señal abortada: no es un fallo repetido.
    if (next.signal.aborted) return r
    const sesion = await $.session.id().catch(() => 'sin-sesion')
    // Cada subagente cuenta aparte del lead.
    const clave = `${sesion}/${e.agentId ?? ''}`
    if (!r.isError) {
      reiniciar(estado.cuentas, clave, e.tool)
      return r
    }
    const error = r.text ?? ''
    if (registrarFallo(estado.cuentas, clave, e.tool, normalizarError(error)) !== 2) return r
    const nota = await consultar($, estado, sesion, e.tool, error)
    return nota ? { ...r, context: [...(r.context ?? []), nota] } : r
  }).catch(($, e, next) => next(e))
}
