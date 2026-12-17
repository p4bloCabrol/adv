import { describe, expect, it } from 'vitest'
import type { Recommendation } from '../api/client'
import { type Entry, loadChat, localDay, saveChat } from './chat'

function memory(initial: Record<string, string> = {}) {
  const data: Record<string, string> = { ...initial }
  return {
    getItem: (key: string) => data[key] ?? null,
    setItem: (key: string, value: string) => void (data[key] = value),
    removeItem: (key: string) => void delete data[key],
    data,
  }
}

const answer = { kind: 'question', intro: 'x', question: '¿Quiénes?' } as Recommendation
const entries: Entry[] = [
  { id: 0, role: 'user', text: 'el sábado' },
  { id: 1, role: 'answer', answer, sessionId: 's1', chosenIndex: null },
]

describe('saveChat and loadChat', () => {
  it('bring back the same day the chat, its session and the chosen plan', () => {
    const storage = memory()
    const chosen: Entry[] = [entries[0], { ...(entries[1] as Extract<Entry, { role: 'answer' }>), chosenIndex: 1 }]
    saveChat(storage, { day: '2026-12-17', sessionId: 's1', entries: chosen })
    expect(loadChat(storage, '2026-12-17')).toEqual({ day: '2026-12-17', sessionId: 's1', entries: chosen })
  })

  it('never keep a progress bubble: it would be stuck after a reload', () => {
    const storage = memory()
    saveChat(storage, {
      day: '2026-12-17',
      sessionId: 's1',
      entries: [...entries, { id: 2, role: 'progress', label: 'Buscando eventos…' }],
    })
    expect(loadChat(storage, '2026-12-17')?.entries).toEqual(entries)
  })

  it("forget another day's chat, and remove it", () => {
    const storage = memory()
    saveChat(storage, { day: '2026-12-16', sessionId: 's1', entries })
    expect(loadChat(storage, '2026-12-17')).toBeNull()
    expect(storage.data).toEqual({})
  })

  it('treat broken or old data as no chat', () => {
    for (const raw of ['{not json', '{"version":0,"day":"2026-12-17","entries":[]}', '"text"']) {
      const storage = memory({ 'adv-chat': raw })
      expect(loadChat(storage, '2026-12-17'), raw).toBeNull()
      expect(storage.data, raw).toEqual({})
    }
    expect(loadChat(memory(), '2026-12-17')).toBeNull()
  })

  it('remove the saved chat when it is emptied (the + button)', () => {
    const storage = memory()
    saveChat(storage, { day: '2026-12-17', sessionId: 's1', entries })
    saveChat(storage, { day: '2026-12-17', sessionId: null, entries: [] })
    expect(storage.data).toEqual({})
  })

  it('survive a storage that refuses to write', () => {
    const full = { setItem: () => { throw new Error('quota') }, removeItem: () => {} }
    expect(() => saveChat(full, { day: '2026-12-17', sessionId: null, entries })).not.toThrow()
  })
})

describe('localDay', () => {
  it('is the local date, padded', () => {
    expect(localDay(new Date(2026, 0, 5, 23, 59))).toBe('2026-01-05')
  })
})

describe('loadChat with storage blocked (found in review)', () => {
  it('starts with no saved chat instead of breaking the app', () => {
    const blocked = {
      getItem: () => { throw new DOMException('denied', 'SecurityError') },
      removeItem: () => { throw new DOMException('denied', 'SecurityError') },
    }
    expect(loadChat(blocked, '2026-12-17')).toBeNull()
    const unreadable = { getItem: () => '{broken', removeItem: blocked.removeItem }
    expect(loadChat(unreadable, '2026-12-17')).toBeNull()
  })
})
