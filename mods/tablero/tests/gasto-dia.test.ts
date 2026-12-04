import { expect, test } from 'claude-code/testing'
import type { RegistroSesion } from '../types'
import { acumularPorModelo, alarmaEsfuerzo, avisoGasto, gastoDelDia, gastoPorModelo, porHora, textoPorModelo } from '../hooks/gasto-dia'
import { pronosticoCupo } from '../hooks/uso'

const reg = (id: string, costo: number, base: number, dia: string): RegistroSesion => ({
  id,
  nombre: null,
  carpeta: '/x',
  estado: 'inactiva',
  desde: 0,
  costo,
  base,
  dia,
  actualizado: 0,
})

test('costo por hora: nada con menos de un minuto de trabajo', () => {
  expect(porHora(1.38, 30_000)).toBeNull()
})

test('costo por hora: costo entre las horas trabajadas', () => {
  expect(porHora(2.0, 3_600_000)).toBe(2)
  expect(porHora(1.0, 1_800_000)).toBe(2)
})

test('gasto del día: suma lo gastado hoy por cada sesión, no lo de ayer', () => {
  const propio = { id: 'a', costo: 3, base: 1, dia: '2026-11-24' }
  const otros = [reg('b', 2, 0, '2026-11-24'), reg('c', 9, 0, '2026-11-23')]
  expect(gastoDelDia(propio, otros, '2026-11-24')).toBe(4)
})

test('gasto del día: la propia sesión no se cuenta dos veces si también está en la carpeta', () => {
  const propio = { id: 'a', costo: 3, base: 1, dia: '2026-11-24' }
  expect(gastoDelDia(propio, [reg('a', 3, 1, '2026-11-24')], '2026-11-24')).toBe(2)
})

test('pronóstico: al ritmo actual no se agota', () => {
  const ahora = Date.parse('2026-11-24T10:00:00')
  expect(pronosticoCupo(40, 0.5, ahora + 2.5 * 3_600_000, ahora)).toBe('Al ritmo actual no se agota')
})

test('pronóstico: se agota a la hora local que toca', () => {
  const ahora = Date.parse('2026-11-24T10:00:00')
  const hora = new Date(ahora + 50 * 60_000)
  const hhmm = `${String(hora.getHours()).padStart(2, '0')}:${String(hora.getMinutes()).padStart(2, '0')}`
  expect(pronosticoCupo(60, 0.25, ahora + 3.75 * 3_600_000, ahora)).toBe(`Al ritmo actual se agota ${hhmm}`)
})

test('pronóstico: sin datos de la ventana no dice nada', () => {
  expect(pronosticoCupo(40, null, null, 0)).toBe('')
  expect(pronosticoCupo(0, 0.5, 1000, 0)).toBe('')
})

test('aviso de gasto: avisa con modelo, esfuerzo y $/h cuando pasa el umbral', () => {
  expect(avisoGasto('Opus 5.5', 'xhigh', 53.74, 20)).toBe('Opus 5.5 · xhigh gasta $53.74/h · si no hace falta, bájalo con /model')
  expect(avisoGasto('Sonnet 5.5', null, 20, 20)).toBe('Sonnet 5.5 gasta $20.00/h · si no hace falta, bájalo con /model')
})

test('aviso de gasto: nada bajo el umbral, sin dato de $/h o con el umbral en 0', () => {
  expect(avisoGasto('Opus 5.5', 'xhigh', 19.99, 20)).toBeNull()
  expect(avisoGasto('Opus 5.5', 'xhigh', null, 20)).toBeNull()
  expect(avisoGasto('Opus 5.5', 'xhigh', 500, 0)).toBeNull()
})

test('por modelo: lo de hoy hasta ahora va al modelo actual si no hay registro previo', () => {
  expect(acumularPorModelo(null, { dia: '2026-12-02', costo: 5, base: 2, clave: 'Opus 5.5 · xhigh' })).toEqual({ 'Opus 5.5 · xhigh': 3 })
})

test('por modelo: cada aumento del costo va al modelo y esfuerzo de ese momento', () => {
  const prev = { dia: '2026-12-02', costo: 5, porModelo: { 'Opus 5.5 · xhigh': 3 } }
  expect(acumularPorModelo(prev, { dia: '2026-12-02', costo: 6.5, base: 2, clave: 'Sonnet 5.5 · medium' })).toEqual({
    'Opus 5.5 · xhigh': 3,
    'Sonnet 5.5 · medium': 1.5,
  })
})

test('por modelo: un día nuevo empieza de cero', () => {
  const prev = { dia: '2026-12-01', costo: 9, porModelo: { 'Opus 5.5 · xhigh': 9 } }
  expect(acumularPorModelo(prev, { dia: '2026-12-02', costo: 10, base: 9, clave: 'Opus 5.5 · xhigh' })).toEqual({ 'Opus 5.5 · xhigh': 1 })
})

test('por modelo: suma todas las sesiones de hoy, de mayor a menor, sin las de ayer', () => {
  const propio = { id: 'a', dia: '2026-12-02', porModelo: { 'Opus 5.5 · xhigh': 3, 'Sonnet 5.5 · medium': 1 } }
  const otros = [
    { ...reg('b', 0, 0, '2026-12-02'), porModelo: { 'Sonnet 5.5 · medium': 4 } },
    { ...reg('c', 0, 0, '2026-12-01'), porModelo: { 'Opus 5.5 · xhigh': 50 } },
    { ...reg('a', 0, 0, '2026-12-02'), porModelo: { 'Opus 5.5 · xhigh': 99 } },
  ]
  expect(gastoPorModelo(propio, otros, '2026-12-02')).toEqual([
    { clave: 'Sonnet 5.5 · medium', usd: 5 },
    { clave: 'Opus 5.5 · xhigh', usd: 3 },
  ])
})

test('por modelo: texto corto con el porcentaje de cada uno', () => {
  expect(textoPorModelo([{ clave: 'Opus 5.5 · xhigh', usd: 7.5 }, { clave: 'Sonnet 5.5 · medium', usd: 2.5 }])).toBe(
    'Opus 5.5 · xhigh $7.50 (75 %) · Sonnet 5.5 · medium $2.50 (25 %)',
  )
  expect(textoPorModelo([])).toBe('')
})

test('por modelo: sin modelo conocido todavía no se carga nada ni se pierde lo anterior', () => {
  expect(acumularPorModelo(null, { dia: '2026-12-02', costo: 5, base: 2, clave: null })).toEqual({})
  const prev = { dia: '2026-12-02', costo: 5, porModelo: { 'Opus 5.5 · xhigh': 3 } }
  expect(acumularPorModelo(prev, { dia: '2026-12-02', costo: 6, base: 2, clave: null })).toEqual({ 'Opus 5.5 · xhigh': 3 })
})

test('alarma: xhigh y max avisan con modelo, esfuerzo y cómo bajarlo', () => {
  expect(alarmaEsfuerzo('Opus 5.5', 'xhigh')).toBe('🚨 EXTRA HIGH · Opus 5.5 · xhigh · bájalo con /effort medium')
  expect(alarmaEsfuerzo('Opus 5.5', 'max')).toBe('🚨 EXTRA HIGH · Opus 5.5 · max · bájalo con /effort medium')
})

test('alarma: otros esfuerzos no avisan', () => {
  for (const e of ['low', 'medium', 'high', '', null, undefined]) expect(alarmaEsfuerzo('Opus 5.5', e)).toBeNull()
})
