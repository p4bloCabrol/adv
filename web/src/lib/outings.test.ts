import { describe, expect, it } from 'vitest'
import type { HistoryEntry } from '../api/client'
import { dismissToday, dismissedToday, parseSpend, pendingOuting } from './outings'

function outing(id: string, day: string | null, logged = false, chosen = '2026-12-10T20:00:00'): HistoryEntry {
  return {
    id,
    day,
    title: 'Plan',
    steps: [],
    chosen_at: chosen,
    result: logged
      ? { result: 'ok', aspects: {}, spend_per_person_ars: null, logged_at: '2026-12-15T10:00:00' }
      : null,
  }
}

describe('pendingOuting', () => {
  it('asks about the newest outing whose day passed without a result', () => {
    const history = [
      outing('future', '2026-12-20'),
      outing('today', '2026-12-18'),
      outing('logged', '2026-12-14', true),
      outing('pending', '2026-12-13'),
      outing('older', '2026-12-06'),
    ]
    expect(pendingOuting(history, '2026-12-18')?.id).toBe('pending')
  })

  it('uses the day it was chosen when the plan day is not a date (found in review)', () => {
    expect(pendingOuting([outing('words', 'sábado', false, '2026-12-17T21:00:00')], '2026-12-18')?.id).toBe('words')
  })

  it('uses the day it was chosen when the plan had no day, and asks nothing when all is logged', () => {
    expect(pendingOuting([outing('undated', null, false, '2026-12-17T21:00:00')], '2026-12-18')?.id).toBe('undated')
    expect(pendingOuting([outing('undated', null, false, '2026-12-18T09:00:00')], '2026-12-18')).toBeNull()
    expect(pendingOuting([outing('logged', '2026-12-01', true)], '2026-12-18')).toBeNull()
  })
})

describe('parseSpend', () => {
  it('reads pesos as people type them', () => {
    expect(parseSpend('$ 5.000')).toBe(5000)
    expect(parseSpend('12000')).toBe(12000)
    expect(parseSpend('  ')).toBeNull()
  })

  it('refuses what is not an amount, or one beyond what the API takes', () => {
    expect(parseSpend('mucho')).toBeUndefined()
    expect(parseSpend('-50')).toBeUndefined()
    expect(parseSpend('5,50')).toBeUndefined()
    expect(parseSpend('.')).toBeUndefined() // no digits is not $0 (found in review)
    expect(parseSpend('12.50')).toBeUndefined() // not $1250 (found in review)
    expect(parseSpend('1.2.3')).toBeUndefined()
    expect(parseSpend('$ 1.234.567')).toBe(1234567)
    expect(parseSpend('$ ...')).toBeUndefined()
    expect(parseSpend('$ 20.000.000')).toBeUndefined()
  })
})

describe('dismissing', () => {
  it('"Ahora no" lasts until the next day, and blocked storage never breaks the app', () => {
    const memory = new Map<string, string>()
    const storage = { getItem: (k: string) => memory.get(k) ?? null, setItem: (k: string, v: string) => void memory.set(k, v) }
    dismissToday(storage, '2026-12-18')
    expect(dismissedToday(storage, '2026-12-18')).toBe(true)
    expect(dismissedToday(storage, '2026-12-19')).toBe(false)
    const blocked = { getItem: () => { throw new Error('no') }, setItem: () => { throw new Error('no') } }
    expect(() => dismissToday(blocked, '2026-12-18')).not.toThrow()
    expect(dismissedToday(blocked, '2026-12-18')).toBe(false)
  })
})
