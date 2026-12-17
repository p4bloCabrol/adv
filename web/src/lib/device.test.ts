import { describe, expect, it } from 'vitest'
import { deviceId } from './device'

function memory(initial: Record<string, string> = {}) {
  const data = { ...initial }
  return {
    getItem: (key: string) => data[key] ?? null,
    setItem: (key: string, value: string) => void (data[key] = value),
    data,
  }
}

describe('deviceId', () => {
  it('creates an ID the API accepts and keeps it', () => {
    const storage = memory()
    const id = deviceId(storage, (bytes) => bytes.fill(171))
    expect(id).toBe(`web-${'ab'.repeat(16)}`)
    expect(id).toMatch(/^[A-Za-z0-9-]{8,64}$/)
    expect(deviceId(storage, () => { throw new Error('must reuse the stored ID') })).toBe(id)
  })

  it('replaces a stored value the API would refuse', () => {
    const storage = memory({ 'adv-device-id': 'has spaces' })
    expect(deviceId(storage, (bytes) => bytes.fill(1))).toBe(`web-${'01'.repeat(16)}`)
  })
})

describe('deviceId with storage blocked (found in review)', () => {
  it('still gives a valid ID instead of breaking the app', () => {
    const blocked = {
      getItem: () => { throw new DOMException('denied', 'SecurityError') },
      setItem: () => { throw new DOMException('denied', 'SecurityError') },
    }
    expect(deviceId(blocked, (bytes) => bytes.fill(2))).toBe(`web-${'02'.repeat(16)}`)
  })
})
