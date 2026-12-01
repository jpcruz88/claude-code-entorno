// La pecera: una escena ASCII con un pez por la sesión principal y uno por subagente en curso. Aquí solo hay datos y
// dibujo (nada toca `$`): `cuadroPecera` devuelve las celdas de un `Raster`, [carácter, color, fondo] por celda.
//
// Cada pez es una nube de puntos en 3D con z-buffer: el cuerpo se ilumina y su luz elige el carácter; las aletas son
// radios cuyo carácter sigue la pendiente. El color es el del modelo.

import type { AgentCard } from '../types'

export type ModeloPez = 'haiku' | 'sonnet' | 'opus' | 'fable' | 'otro'
export type EstadoPez = 'trabaja' | 'descansa' | 'espera' | 'sale'
export type Pez = { id: string; nombre: string; modelo: ModeloPez; estado: EstadoPez }
/** Un pez con su sitio en el agua; `fase` es lo que ha nadado, `edad` y `salida` los segundos desde que entró y desde que se va. */
export type Nadador = Pez & { sitio: number; fase: number; edad: number; salida: number }

/** La sesión principal y ocho subagentes: más no se distinguen. */
export const MAX_PECES = 9
const ENTRADA_S = 1
const SALIDA_S = 3

export const COLOR_PEZ: Record<ModeloPez, readonly [number, number, number]> = {
  haiku: [70, 215, 150],
  sonnet: [80, 150, 255],
  opus: [255, 98, 40],
  fable: [185, 125, 255],
  otro: [160, 160, 160],
}

export const modeloDe = (modelo: string): ModeloPez =>
  (['haiku', 'sonnet', 'opus', 'fable'] as const).find(m => modelo.toLowerCase().includes(m)) ?? 'otro'

/** Los peces que tocan ahora. `pendientes`: ids de los subagentes con un permiso sin contestar. */
export const pecesDe = (d: { lead: { modelo: string; trabaja: boolean; espera: boolean }; cards: readonly AgentCard[]; pendientes: readonly string[] }): Pez[] => [
  { id: 'lead', nombre: 'Principal', modelo: modeloDe(d.lead.modelo), estado: d.lead.espera ? 'espera' : d.lead.trabaja ? 'trabaja' : 'descansa' },
  ...d.cards
    .filter(c => c.status === 'running')
    .map((c): Pez => ({ id: c.id, nombre: c.description || c.type, modelo: modeloDe(c.model), estado: d.pendientes.includes(c.id) ? 'espera' : 'trabaja' })),
]

/** Los nadadores `dt` segundos después, con los peces que hay ahora. El que ya no está se va nadando. */
export const avanzarPecera = (antes: readonly Nadador[], peces: readonly Pez[], dt: number): Nadador[] => {
  const ahora = new Map(peces.map(p => [p.id, p]))
  const siguen = antes
    .map((n): Nadador => {
      const p = ahora.get(n.id)
      if (!p) return { ...n, estado: 'sale', salida: n.salida + dt }
      return { ...n, ...p, salida: 0, edad: n.edad + dt, fase: p.estado === 'trabaja' ? n.fase + dt : n.fase }
    })
    .filter(n => n.salida < SALIDA_S)
  const ocupados = new Set(siguen.map(n => n.sitio))
  for (const p of peces) {
    if (siguen.length >= MAX_PECES) break
    if (siguen.some(n => n.id === p.id)) continue
    let sitio = 0
    while (ocupados.has(sitio)) sitio++
    ocupados.add(sitio)
    siguen.push({ ...p, sitio, fase: 0, edad: dt, salida: 0 })
  }
  return siguen
}

/** En reposo la escena no se mueve: nadie trabaja, entra ni sale. */
export const animada = (ns: readonly Nadador[]) => ns.some(n => n.estado === 'trabaja' || n.estado === 'sale' || n.edad < ENTRADA_S)

/** Las celdas como las pide `Raster`: base64 de los u32 en little-endian. */
export const aBase64 = (celdas: Uint32Array): string => (new Uint8Array(celdas.buffer) as Uint8Array & { toBase64: () => string }).toBase64()

// ---------------------------------------------------------------- dibujo

const RAMPA = ' .,:;i1tfLCG08@'
const LUZ = [-0.342, -0.733, 0.587] as const
// Los colores van a escalones de 17: así hay pocos pares distintos y la terminal no los aproxima.
const tono = (v: number) => Math.max(0, Math.min(15, Math.round(v / 17))) * 17
const rgb = (r: number, g: number, b: number) => (tono(r) << 16) | (tono(g) << 8) | tono(b)
/** El agua, de arriba (más clara) al fondo. */
const FONDO = [0x0a1c2e, 0x091826, 0x08131f, 0x070f18, 0x060c12] as const
const azar = (x: number, y: number) => {
  const r = Math.sin(x * 127.1 + y * 311.7) * 43758.5453
  return r - Math.floor(r)
}
/** Lo que la terminal pinta en una celda; el resto (emoji, letras anchas, controles) se quita. */
const imprimible = (s: string) => [...s.normalize('NFC')].filter(c => /^[\x20-\x7e¡-¬®-ſ]$/.test(c)).join('').replace(/ +/g, ' ').trim()

/** Media altura del cuerpo: `s` va de la boca (0) al pedúnculo de la cola (1). */
const perfil = (s: number) => 0.31 * Math.pow(Math.sin(Math.PI * Math.pow(s, 0.62)), 0.85) * (1 - 0.35 * s) + 0.035
const onda = (s: number, f: number) => (0.012 + 0.13 * s * s) * Math.sin(f * 5 - 3.2 * s)
const mancha = (x: number, y: number) => Math.sin(x * 5.1 + 1.3) * Math.cos(y * 3.7 + x * 2.2) + 0.5 * Math.sin(x * 11 + y * 7)

/** Dónde nada cada sitio: altura (fracción), profundidad (−1 lejos, 1 cerca), vuelta e inicio. El primero es la sesión. */
const SITIOS = [
  { y: 0.45, z: 0.6, giro: 0.5, inicio: 4.4 },
  { y: 0.2, z: -0.3, giro: 0.62, inicio: 5.4 },
  { y: 0.72, z: 0, giro: -0.57, inicio: 1.9 },
  { y: 0.3, z: -0.6, giro: -0.46, inicio: 0.9 },
  { y: 0.62, z: -0.5, giro: 0.7, inicio: 3.7 },
  { y: 0.12, z: -0.8, giro: -0.64, inicio: 2.6 },
  { y: 0.8, z: -0.7, giro: 0.43, inicio: 5.9 },
  { y: 0.52, z: -0.9, giro: -0.75, inicio: 4.9 },
  { y: 0.38, z: -1, giro: 0.55, inicio: 1.3 },
] as const

/** El cuadro de la pecera en el segundo `t`, de `W` columnas por `H` filas. */
export function cuadroPecera(ns: readonly Nadador[], t: number, W: number, H: number): Uint32Array {
  const N = W * H
  const z = new Float32Array(N).fill(-99)
  const glifo = new Uint16Array(N)
  const color = new Uint32Array(N)

  // Un pez llena la pecera; con más, todos se encogen para caber.
  const total = ns.length
  const lleno = Math.min(W / 2.5, (H * 2) / 1.5)
  const letreros: { c: number; f: number; texto: string; color: number }[] = []
  for (const n of ns) {
    const s = SITIOS[n.sitio % SITIOS.length]!
    const crece = Math.min(1, n.edad / ENTRADA_S)
    const base = lleno * (total <= 1 ? 1 : n.id === 'lead' ? Math.max(0.5, 0.8 - 0.04 * total) : Math.max(0.28, 0.52 - 0.03 * total))
    // Va y viene de lado a lado; casi siempre de perfil, solo se le ve de frente el instante en que da la vuelta.
    const a = s.inicio + s.giro * n.fase
    const vx = Math.tanh(-Math.sin(a) * Math.sign(s.giro) * 5)
    const vz = Math.sqrt(1 - vx * vx) * Math.sign(Math.cos(a) * s.giro || 1)
    const huida = n.salida * n.salida * W * 0.16
    const lado = vx < 0 ? -1 : 1
    const prof = s.z + 0.35 * Math.sin(a)
    const esc = base * crece * (1 + 0.12 * prof)
    const margen = Math.max(0, W / 2 - esc * 0.95)
    const cx = W / 2 + margen * Math.cos(a) + lado * huida
    const cy = H * (total <= 1 ? 0.45 : s.y) + Math.sin(n.fase * 1.1 + n.sitio) * Math.min(1, H / 30)
    dibujarPez(n, cx, cy, esc, -vx, vz, prof, W, H, z, glifo, color)
    const marca = n.estado === 'espera' ? '! ' : ''
    const limpio = imprimible(n.nombre)
    const nombre = limpio.length > 16 ? `${limpio.slice(0, 16)}~` : limpio
    const texto = n.estado === 'sale' || !nombre ? '' : marca + nombre
    const c = Math.max(0, Math.min(W - texto.length, Math.round(cx - texto.length / 2)))
    const f = Math.max(0, Math.min(H - 1, Math.round(cy + esc * 0.2 + 1)))
    const [r, g, b] = COLOR_PEZ[n.modelo]
    letreros.push({ c, f, texto, color: n.estado === 'espera' ? 0xffcc33 : rgb(r * 0.75 + 50, g * 0.75 + 50, b * 0.75 + 50) })
  }

  const celdas = new Uint32Array(N * 3)
  agua(celdas, t, W, H)
  for (let i = 0; i < N; i++) {
    if (z[i] === -99) continue
    celdas[i * 3] = glifo[i]!
    celdas[i * 3 + 1] = color[i]!
    // Detrás del carácter, el mismo color muy oscuro: el pez se ve macizo. Depende solo del color, así no suma pares.
    celdas[i * 3 + 2] = ((color[i]! >> 2) & 0x3f3f3f) + 0x02060a
  }
  // Los letreros van encima de todo; el de la sesión, el último.
  for (const l of letreros.reverse()) {
    for (let k = 0; k < l.texto.length && l.c + k < W; k++) {
      const i = (l.f * W + l.c + k) * 3
      celdas[i] = l.texto.charCodeAt(k)
      celdas[i + 1] = l.color
    }
  }
  return celdas
}

function dibujarPez(
  n: Nadador, cx: number, cy: number, esc: number, cg: number, sg: number, prof: number,
  W: number, H: number, z: Float32Array, glifo: Uint16Array, color: Uint32Array,
) {
  const tinte = COLOR_PEZ[n.modelo]
  const f = n.fase
  // Lo lejano se apaga hacia el agua.
  const niebla = 0.82 + 0.18 * prof
  const poner = (x: number, y: number, zz: number, nx: number, ny: number, nz: number, r: number, g: number, b: number, car: number, amb: number) => {
    const X = x * cg + zz * sg
    const Z = -x * sg + zz * cg
    const c = Math.floor(cx + X * esc)
    const fila = Math.floor(cy + (y * esc) / 2)
    if (c < 0 || fila < 0 || c >= W || fila >= H) return
    const i = fila * W + c
    const hondo = Z + prof * 2
    if (hondo <= z[i]!) return
    // La luz vive en el mundo: se gira la normal.
    const d = Math.max(0, (nx * cg + nz * sg) * LUZ[0] + ny * LUZ[1] + (-nx * sg + nz * cg) * LUZ[2])
    const l = amb + (1 - amb) * d
    const brillo = 70 * Math.pow(d, 18)
    z[i] = hondo
    // El carácter da el volumen y el color solo lo acompaña: en sombra el pez sigue teniendo su color.
    const k = (0.55 + 0.45 * l) * niebla
    glifo[i] = car || RAMPA.charCodeAt(Math.max(3, Math.min(RAMPA.length - 1, Math.round((l + brillo / 400) * (RAMPA.length - 1)))))
    color[i] = rgb(r * k + brillo, g * k + brillo, b * k + brillo)
  }

  const pasos = Math.ceil(esc * 2.6)
  const vuelta = Math.ceil(esc * 1.6) + 8
  const giros = Array.from({ length: vuelta }, (_, k) => [-Math.sin((2 * Math.PI * k) / vuelta), Math.cos((2 * Math.PI * k) / vuelta), (2 * Math.PI * k) / vuelta] as const)
  for (let j = 0; j <= pasos; j++) {
    const s = j / pasos
    const x = -0.85 + 1.35 * s
    const rad = perfil(s)
    const dr = (perfil(Math.min(1, s + 0.01)) - perfil(Math.max(0, s - 0.01))) / 0.027
    const nn = Math.hypot(1, dr)
    const lado = onda(s, f)
    for (const [ny, nz, th] of giros) {
      // La cara de atrás no se ve.
      if (dr * sg + nz * cg < -0.15) continue
      const y = rad * ny
      const escama = 0.88 + 0.12 * Math.sin(s * 62) * Math.sin(th * 13 + (Math.floor(s * 20) % 2) * Math.PI)
      const pinta = mancha(s * 2.4 + 0.4, ny * 1.3) > -0.12 && ny < 0.6
      let r = 248, g = 238, b = 226
      if (pinta) [r, g, b] = tinte
      // Agalla, boca y ojo (claro, con su anillo oscuro), a los dos lados.
      if (Math.abs(s - 0.2 - 0.05 * ny * ny) < 0.012 && Math.abs(ny) < 0.75) r *= 0.5, g *= 0.5, b *= 0.5
      if (s < 0.03 && Math.abs(ny - 0.15) < 0.2) r *= 0.45, g *= 0.45, b *= 0.45
      const ojo = Math.hypot((s - 0.095) * 1.35, y + 0.04)
      let car = 0
      if (ojo < 0.03) r = 255, g = 245, b = 190, car = 0x4f
      else if (ojo < 0.055) r = 50, g = 42, b = 48
      poner(x, y, rad * 0.62 * nz + lado, -dr / nn, ny / nn, nz / nn, r * escama, g * escama, b * escama, car, 0.36)
    }
  }

  // Una aleta: radios desde una base. El carácter sigue la pendiente de cada radio en pantalla.
  const aleta = (
    base: (u: number) => [number, number, number], dir: number, largo: number, radios: number, abre: number, mueve: (v: number, u: number) => number, clara: number,
  ) => {
    const cuantos = Math.max(3, radios)
    for (let k = 0; k < cuantos; k++) {
      const u = k / (cuantos - 1)
      const ang = dir + (u - 0.5) * abre
      const [bx, by, bz] = base(u)
      const lg = largo * (0.7 + 0.3 * Math.pow(Math.abs(2 * u - 1), 1.3))
      const pend = Math.atan2(Math.sin(ang), Math.cos(ang) * cg)
      const m = ((pend % Math.PI) + Math.PI) % Math.PI
      const car = m < 0.35 || m > 2.79 ? 0x2d : m < 1.2 ? 0x5c : m < 1.95 ? 0x7c : 0x2f
      const puntos = Math.ceil(lg * esc * 2) + 1
      for (let j = 0; j <= puntos; j++) {
        const v = j / puntos
        const w = 1 - 0.4 * v
        const mez = (q: number) => (q * (1 - clara) + 255 * clara) * w
        poner(bx + Math.cos(ang) * v * lg, by + Math.sin(ang) * v * lg, bz + mueve(v, u), 0, -0.4, 0.9, mez(tinte[0]), mez(tinte[1]), mez(tinte[2]), car, 0.5)
      }
    }
  }
  const radios = Math.ceil(esc * 0.9)
  const enLomo = (s: number, k: number): [number, number, number] => [-0.85 + 1.35 * s, perfil(s) * k, onda(s, f)]
  aleta(u => [0.47, (u - 0.5) * 0.07, onda(1, f)], 0, 0.46, radios, 1.45, v => 0.26 * v * Math.sin(f * 5 - 3.6 - 1.6 * v), 0.3)
  aleta(u => enLomo(0.28 + 0.4 * u, -0.93), -1, 0.2, radios, 0.5, (v, u) => 0.06 * v * Math.sin(f * 3 + u * 4), 0.1)
  aleta(u => enLomo(0.66 + 0.1 * u, 0.85), 0.95, 0.16, Math.ceil(radios * 0.5), 0.5, v => 0.04 * v, 0.25)
  aleta(u => enLomo(0.42 + 0.08 * u, 0.9), 0.95, 0.17, Math.ceil(radios * 0.5), 0.5, v => 0.05 * v, 0.25)
  for (const l of [1, -1]) {
    aleta(u => [-0.85 + 1.35 * (0.29 + 0.05 * u), 0.14, l * 0.17 + onda(0.3, f)], 1 + 0.3 * Math.sin(f * 2.4), 0.26, Math.ceil(radios * 0.6), 0.8, v => l * 0.14 * v, 0.45)
  }
}

// El azar de cada celda y de cada planta no cambia: se calcula una vez por tamaño.
let fijo: { W: number; H: number; celda: Float32Array; rayo: Float32Array; plantas: { x: number; talla: number; ancho: number; verde: number }[] } | null = null
const fijoDe = (W: number, H: number) => {
  if (fijo && fijo.W === W && fijo.H === H) return fijo
  const celda = new Float32Array(W * H)
  const rayo = new Float32Array(W * H)
  for (let i = 0; i < W * H; i++) {
    const c = i % W
    const f = (i / W) | 0
    celda[i] = azar(c, f)
    rayo[i] = (c + f * 0.9) * 0.14
  }
  const cuantas = Math.max(4, Math.round(W / 11))
  const plantas = Array.from({ length: cuantas }, (_, k) => ({
    x: ((k + 0.2 + 0.6 * azar(k, 3)) / cuantas) * W,
    talla: 0.18 + 0.42 * azar(k, 7),
    ancho: (0.5 + azar(k, 5)) * Math.min(2, W / 60),
    verde: azar(k, 11),
  }))
  fijo = { W, H, celda, rayo, plantas }
  return fijo
}

/** Lo que hay detrás de los peces: rayos de luz, burbujas, plantas que se mecen y arena. */
function agua(celdas: Uint32Array, t: number, W: number, H: number) {
  const { celda, rayo, plantas } = fijoDe(W, H)
  const poner = (c: number, f: number, car: number, col: number) => {
    if (c < 0 || f < 0 || c >= W || f >= H) return
    const o = (f * W + c) * 3
    celdas[o] = car
    celdas[o + 1] = col
  }
  const vaiven = Math.sin(t * 0.25) * 1.5
  for (let f = 0; f < H; f++) {
    const alto = f / H
    const fondo = FONDO[Math.min(FONDO.length - 1, Math.floor(alto * FONDO.length))]!
    for (let c = 0; c < W; c++) {
      const i = f * W + c
      const o = i * 3
      const luz = alto < 0.5 && celda[i]! > 0.4 + alto && Math.sin(rayo[i]! + vaiven) + 0.5 * Math.sin(rayo[i]! * 2.2 - t * 0.2) > 1.25
      celdas[o] = luz ? 0x2f : 0x20
      celdas[o + 1] = luz && alto < 0.3 ? 0x224466 : 0x113355
      celdas[o + 2] = fondo
    }
  }
  for (let c = 0; c < W; c++) {
    if (azar(c, 91) <= 0.93) continue
    const paso = H + 14
    const y = H - ((t * (1.5 + 2 * azar(c, 17)) + azar(c, 29) * paso) % paso)
    poner(c, Math.floor(y), azar(c, 5) > 0.5 ? 0x6f : 0xb0, 0x6699bb)
  }
  plantas.forEach((p, k) => {
    for (let f = Math.ceil((1 - p.talla) * H); f < H; f++) {
      const h = (f / H - (1 - p.talla)) / p.talla
      const arriba = 1 - h
      const x = p.x + arriba * arriba * 3.5 * Math.sin(t * 1.1 + k * 1.7 + arriba * 3)
      const grueso = Math.max(0.5, 0.6 + p.ancho * h + 0.35 * Math.sin(arriba * 22 + k))
      for (let c = Math.ceil(x - grueso - 0.5); c + 0.5 <= x + grueso; c++) {
        const dx = (c + 0.5 - x) / grueso
        const l = 0.3 + 0.35 * Math.max(0, 1 - Math.abs(dx + 0.35)) + 0.35 * arriba
        poner(c, f, RAMPA.charCodeAt(3 + Math.round(l * 8)), p.verde > 0.72 ? rgb(150 * l, 70 * l, 150 * l) : rgb((20 + 50 * p.verde) * l, 170 * l, (150 - 60 * p.verde) * l))
      }
    }
  })
  for (let c = 0; c < W; c++) {
    const arena = H - 1 - Math.round(H * 0.05 + Math.sin(c * 0.16) * 0.7 + Math.sin(c * 0.05 + 1) * 0.7)
    for (let f = Math.max(0, arena); f < H; f++) {
      const q = celda[f * W + c]!
      poner(c, f, f === arena ? 0x2e : q > 0.8 ? 0x6f : q > 0.5 ? 0x3a : 0x2e, rgb(95 + 60 * q, 82 + 50 * q, 58 + 34 * q))
    }
  }
}
