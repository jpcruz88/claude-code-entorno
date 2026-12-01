import { expect, test } from 'claude-code/testing'

import { MAX_PECES, animada, aBase64, avanzarPecera, cuadroPecera, modeloDe, pecesDe, type Nadador, type Pez } from '../hooks/pecera'
import { normalizeCard } from '../hooks/core'

// La pecera: un pez por la sesión principal y uno por subagente. El color es el modelo; nada si trabaja, se queda
// quieto si espera a la persona y se va cuando termina.

const tarjeta = (id: string, extra: object = {}) => normalizeCard({ id, description: `tarea ${id}`, model: 'claude-haiku-5-5', status: 'running', ...extra })
const lead = { modelo: 'claude-opus-5-5', trabaja: true, espera: false }
const pez = (id: string, extra: Partial<Pez> = {}): Pez => ({ id, nombre: id, modelo: 'haiku', estado: 'trabaja', ...extra })
/** Los nadadores después de `s` segundos, en pasos de 100 ms. */
const tras = (ns: Nadador[], ps: Pez[], s: number) => {
  for (let i = 0; i < Math.round(s * 10); i++) ns = avanzarPecera(ns, ps, 0.1)
  return ns
}
const texto = (c: Uint32Array, W: number) => {
  let s = ''
  for (let i = 0; i < c.length / 3; i++) s += (i > 0 && i % W === 0 ? '\n' : '') + String.fromCharCode(c[i * 3]!)
  return s
}

test('modeloDe reconoce la familia por el id o por el alias', () => {
  expect(['claude-haiku-5-5', 'sonnet', 'claude-opus-5-5[1m]', 'gpt', ''].map(modeloDe)).toEqual(['haiku', 'sonnet', 'opus', 'otro', 'otro'])
})

test('hay un pez por la sesión y uno por cada subagente en curso', () => {
  const ps = pecesDe({ lead, cards: [tarjeta('a'), tarjeta('b', { status: 'done' })], pendientes: [] })
  expect(ps.map(p => [p.id, p.nombre, p.modelo, p.estado])).toEqual([
    ['lead', 'Principal', 'opus', 'trabaja'],
    ['a', 'tarea a', 'haiku', 'trabaja'],
  ])
})

test('el que espera a la persona lo dice, y la sesión sin trabajo descansa', () => {
  const ps = pecesDe({ lead: { ...lead, espera: true }, cards: [tarjeta('a'), tarjeta('b')], pendientes: ['b'] })
  expect(ps.map(p => p.estado)).toEqual(['espera', 'trabaja', 'espera'])
  expect(pecesDe({ lead: { ...lead, trabaja: false }, cards: [], pendientes: [] })[0]!.estado).toBe('descansa')
})

test('el que trabaja avanza; el que espera o descansa se queda quieto', () => {
  const ps = [pez('a'), pez('b', { estado: 'espera' }), pez('c', { estado: 'descansa' })]
  const antes = tras([], ps, 2)
  const luego = tras(antes, ps, 2)
  expect(luego.map((n, i) => n.fase > antes[i]!.fase)).toEqual([true, false, false])
})

test('el que termina se va de la pantalla y después desaparece', () => {
  const dos = tras([], [pez('lead'), pez('a')], 2)
  const saliendo = tras(dos, [pez('lead')], 0.5)
  expect(saliendo.map(n => [n.id, n.estado])).toEqual([['lead', 'trabaja'], ['a', 'sale']])
  expect(tras(saliendo, [pez('lead')], 4).map(n => n.id)).toEqual(['lead'])
})

test('un pez conserva su sitio aunque otro se vaya, y el sitio libre se reutiliza', () => {
  const tres = tras([], [pez('lead'), pez('a'), pez('b')], 1)
  const sinA = tras(tres, [pez('lead'), pez('b')], 5)
  expect(sinA.find(n => n.id === 'b')!.sitio).toBe(tres.find(n => n.id === 'b')!.sitio)
  const conC = tras(sinA, [pez('lead'), pez('b'), pez('c')], 1)
  expect(conC.find(n => n.id === 'c')!.sitio).toBe(tres.find(n => n.id === 'a')!.sitio)
})

test('no dibuja más peces que sitios', () => {
  const ps = [pez('lead'), ...Array.from({ length: 30 }, (_, i) => pez(`x${i}`))]
  expect(tras([], ps, 1)).toHaveLength(MAX_PECES)
})

test('con sitios ocupados por peces que se van, los nuevos esperan su turno', () => {
  const llenos = tras([], [pez('lead'), ...Array.from({ length: 30 }, (_, i) => pez(`x${i}`))], 1)
  const nuevos = [pez('lead'), pez('z')]
  expect(avanzarPecera(llenos, nuevos, 0.1).some(n => n.id === 'z')).toBe(false)
  expect(tras(llenos, nuevos, 5).map(n => n.id)).toEqual(['lead', 'z'])
})

test('solo se anima con alguien trabajando, entrando o saliendo', () => {
  expect(animada([])).toBe(false)
  expect(animada(tras([], [pez('a')], 3))).toBe(true)
  const quietos = [pez('a', { estado: 'espera' }), pez('lead', { estado: 'descansa' })]
  expect(animada(tras([], quietos, 0.1))).toBe(true)
  expect(animada(tras([], quietos, 3))).toBe(false)
  expect(animada(tras(tras([], quietos, 3), [quietos[1]!], 0.2))).toBe(true)
})

test('cada celda es dibujable: un carácter imprimible de ancho 1 y colores válidos', () => {
  const ns = tras([], [pez('lead', { nombre: 'árbol \u{1F41F} 漢́\u001b[31m' }), pez('a', { estado: 'espera' })], 2)
  for (const [W, H] of [[24, 8], [66, 24], [120, 50]] as const) {
    const c = cuadroPecera(ns, 3, W, H)
    expect(c).toHaveLength(W * H * 3)
    for (let i = 0; i < c.length; i += 3) {
      const g = c[i]!
      expect((g >= 0x20 && g <= 0x7e) || (g >= 0xa1 && g <= 0x17f && g !== 0xad)).toBe(true)
      expect(c[i + 1]! <= 0xffffff && c[i + 2]! <= 0xffffff).toBe(true)
    }
  }
})

test('usa menos pares de color que los 1024 que pinta la terminal', () => {
  const ms = ['haiku', 'sonnet', 'opus', 'fable', 'otro'] as const
  const ns = tras([], [pez('lead', { modelo: 'opus' }), ...Array.from({ length: 8 }, (_, i) => pez(`x${i}`, { modelo: ms[i % 5]!, estado: i % 3 ? 'trabaja' : 'espera' }))], 2)
  for (let t = 0; t < 12; t++) {
    const c = cuadroPecera(tras(ns, ns.map(n => ({ ...n })), t), t, 120, 50)
    const pares = new Set<string>()
    for (let i = 0; i < c.length; i += 3) pares.add(`${c[i + 1]}/${c[i + 2]}`)
    expect(pares.size <= 1024).toBe(true)
  }
})

test('cada pez lleva su nombre, y el que espera un ! delante', () => {
  const ns = tras([], [pez('lead', { nombre: 'Principal' }), pez('a', { nombre: 'pruebas', estado: 'espera' })], 2)
  const t = texto(cuadroPecera(ns, 2, 90, 36), 90)
  expect(t).toContain('Principal')
  expect(t).toContain('! pruebas')
})

test('el nombre no se sale por los bordes de la pecera', () => {
  const ns = tras([], [pez('a', { nombre: 'un nombre larguísimo que no cabe entero' })], 2)
  for (let s = 0; s < 20; s++) {
    const filas = texto(cuadroPecera(tras(ns, ns.map(n => ({ ...n })), s), s, 40, 16), 40).split('\n')
    expect(filas.some(f => f.includes('un nombre larguí~'))).toBe(true)
  }
})

test('el color del pez es el de su modelo', () => {
  const azules = (modelo: Pez['modelo']) => {
    const c = cuadroPecera(tras([], [pez('lead', { modelo, nombre: '' })], 2), 2, 66, 24)
    let n = 0
    for (let i = 0; i < c.length; i += 3) {
      const r = c[i + 1]! >> 16, b = c[i + 1]! & 255
      if (b > r + 60 && b > 120) n++
    }
    return n
  }
  expect(azules('sonnet') > azules('opus') + 20).toBe(true)
})

test('el mismo instante da el mismo cuadro, y otro instante, otro', () => {
  const ns = tras([], [pez('lead')], 2)
  expect(Array.from(cuadroPecera(ns, 2, 40, 16))).toEqual(Array.from(cuadroPecera(ns, 2, 40, 16)))
  const luego = tras(ns, [pez('lead')], 1)
  expect(Array.from(cuadroPecera(luego, 3, 40, 16)).join() === Array.from(cuadroPecera(ns, 2, 40, 16)).join()).toBe(false)
})

test('aBase64 codifica los bytes tal cual', () => {
  expect(aBase64(Uint32Array.of(0x2588, 0xff8800, 0x01000000))).toBe('iCUAAACI/wAAAAAB')
})
