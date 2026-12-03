import { expect, test } from 'claude-code/testing'
import { normalizarError, registrarFallo, reiniciar } from './cuenta'
import type { Cuentas } from './cuenta'

test('normalizarError quita rutas, marcas de tiempo, horas y números', () => {
  const r = normalizarError(
    String.raw`Error en C:\x\y.txt y /opt/secreto/archivo.txt el 2026-12-02T10:00:00Z a las 10:00:01 con 9876543210`,
  )
  expect(r).toBe('Error en y el a las con')
})

test('normalizarError colapsa espacios y corta a 200', () => {
  expect(normalizarError('a   b\n\tc')).toBe('a b c')
  expect(normalizarError('palabra '.repeat(300)).length).toBeLessThanOrEqual(200)
})

test('registrarFallo cuenta el mismo error seguido de la misma herramienta', () => {
  const c: Cuentas = new Map()
  expect(registrarFallo(c, 's', 'Bash', 'e')).toBe(1)
  expect(registrarFallo(c, 's', 'Bash', 'e')).toBe(2)
  expect(registrarFallo(c, 's', 'Bash', 'e')).toBe(3)
})

test('otro error o otra herramienta empieza de nuevo', () => {
  const c: Cuentas = new Map()
  registrarFallo(c, 's', 'Bash', 'e')
  expect(registrarFallo(c, 's', 'Bash', 'otro')).toBe(1)
  expect(registrarFallo(c, 's', 'Read', 'otro')).toBe(1)
})

test('cada sesión cuenta por separado', () => {
  const c: Cuentas = new Map()
  registrarFallo(c, 's1', 'Bash', 'e')
  expect(registrarFallo(c, 's2', 'Bash', 'e')).toBe(1)
  expect(registrarFallo(c, 's1', 'Bash', 'e')).toBe(2)
})

test('reiniciar pone 0 con la misma herramienta y no toca otra', () => {
  const c: Cuentas = new Map()
  registrarFallo(c, 's', 'Bash', 'e')
  reiniciar(c, 's', 'Read')
  expect(c.get('s')?.cuenta).toBe(1)
  reiniciar(c, 's', 'Bash')
  expect(c.get('s')?.cuenta).toBe(0)
  expect(registrarFallo(c, 's', 'Bash', 'e')).toBe(1)
})
