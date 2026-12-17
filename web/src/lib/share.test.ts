import { describe, expect, it, vi } from 'vitest'
import type { Plan, Profile, Step } from '../api/client'
import { mapsLink } from './maps'
import { copyFromBox, shareOrCopy, shareText } from './share'

const event = {
  time: '18:00', name: 'Títeres en el parque', detail: 'x', cost: 'free',
  venue: 'Parque Urquiza', address: 'Av. Laurencena s/n', city: 'parana',
} as Step
const place = {
  time: '20:00', name: 'Heladería Rocío', detail: 'Helado en Heladería Rocío', cost: 'paid',
  address: 'San Martín 900', city: 'parana', place_id: 'ChIJ1',
} as Step
const cafe = { name: 'Café Urquiza', detail: 'Un café en Café Urquiza', cost: 'paid', address: 'Urquiza 1', city: 'santa_fe', place_id: 'ChIJ2' } as Step
const nowhere = { name: 'Paseo', detail: 'x', cost: 'unknown' } as Step
const onlyCity = { name: 'Feria', detail: 'x', cost: 'free', city: 'parana' } as Step

function plan(steps: Step[], extra: Partial<Plan> = {}): Plan {
  return {
    title: 'Títeres y helado', risk: 'low', signals_for: [], signals_against: [], explanation: 'x',
    crosses_tunnel: false, steps, duration_minutes: 150, total_cost_ars: null, ...extra,
  } as Plan
}
const profile = { day: '2026-12-19', time_slot: 'tarde', origin_city: 'parana' } as Profile

describe('shareText', () => {
  it('lists when, each step with where and cost, the summary and the route', () => {
    const lines = shareText(plan([event, place]), profile).split('\n')
    expect(lines.slice(0, 6)).toEqual([
      'Títeres y helado',
      'Sáb 19/12 · tarde',
      '',
      '• 18:00 Títeres en el parque · Gratis',
      '  Parque Urquiza, Av. Laurencena s/n, Paraná',
      '• 20:00 Lugar en el link de Google Maps · Pago',
    ])
    expect(lines).toContain('2 paradas · 2 h 30 min')
    expect(lines.at(-1)).toMatch(/^Cómo llegar: https:\/\/www\.google\.com\/maps\/dir\/\?/)
  })

  it('keeps Google Places content out of the message, even in the detail (D-06, D-27)', () => {
    const text = shareText(plan([event, place, cafe]), profile)
    for (const google of ['Heladería Rocío', 'San Martín 900', 'Café Urquiza', 'Urquiza 1']) {
      expect(text).not.toContain(google)
      expect(decodeURIComponent(text)).not.toContain(google)
    }
  })

  it('leaves out what is unknown and warns about the tunnel', () => {
    const text = shareText(plan([cafe, nowhere], { crosses_tunnel: true }), { origin_city: 'parana' } as Profile)
    expect(text.split('\n').slice(0, 4)).toEqual([
      'Títeres y helado', '', '• Lugar en el link de Google Maps · Pago', '• Paseo',
    ])
    expect(text).toContain('Cruza el túnel a Santa Fe')
    // One known stop: the link opens that place, not a route.
    expect(text).toContain('https://www.google.com/maps/search/?')
  })

  it('has no link when no step says where', () => {
    expect(shareText(plan([nowhere]), profile)).not.toContain('Cómo llegar')
  })
})

describe('mapsLink', () => {
  it('routes from the first stop to the last, with place IDs where known', () => {
    const url = new URL(mapsLink(plan([event, place]))!)
    expect(url.pathname).toBe('/maps/dir/')
    expect(url.searchParams.get('api')).toBe('1')
    expect(url.searchParams.get('origin')).toBe('Parque Urquiza, Av. Laurencena s/n, Paraná, Argentina')
    expect(url.searchParams.has('origin_place_id')).toBe(false)
    expect(url.searchParams.get('destination')).toBe('Paraná, Argentina')
    expect(url.searchParams.get('destination_place_id')).toBe('ChIJ1')
  })

  it('sends waypoint IDs only when every middle stop has one', () => {
    const all = new URL(mapsLink(plan([event, place, cafe]))!)
    expect(all.searchParams.get('waypoints')).toBe('Paraná, Argentina')
    expect(all.searchParams.get('waypoint_place_ids')).toBe('ChIJ1')
    const event2 = new URL(mapsLink(plan([cafe, event, place]))!)
    expect(event2.searchParams.get('waypoints')).toBe('Parque Urquiza, Av. Laurencena s/n, Paraná, Argentina')
    expect(event2.searchParams.has('waypoint_place_ids')).toBe(false)
    // Nothing caps a plan at 3 steps in the API: with a Places stop and an event in the
    // middle, the Places stop can't go by ID, so it is left out rather than sent as a city.
    const four = new URL(mapsLink(plan([event, place, event, cafe]))!)
    expect(four.searchParams.get('waypoints')).toBe('Parque Urquiza, Av. Laurencena s/n, Paraná, Argentina')
    expect(four.searchParams.has('waypoint_place_ids')).toBe(false)
  })

  it('opens a single place, and skips steps with no place', () => {
    const url = new URL(mapsLink(plan([nowhere, place]))!)
    expect(url.pathname).toBe('/maps/search/')
    expect(url.searchParams.get('query_place_id')).toBe('ChIJ1')
    expect(mapsLink(plan([nowhere]))).toBeNull()
    // A city alone would point at the city center: the step is skipped.
    expect(mapsLink(plan([onlyCity]))).toBeNull()
  })
})

describe('shareOrCopy', () => {
  it('uses the share menu when there is one', async () => {
    const share = vi.fn().mockResolvedValue(undefined)
    const writeText = vi.fn()
    expect(await shareOrCopy('x', { share, clipboard: { writeText } })).toBe('shared')
    expect(share).toHaveBeenCalledWith({ text: 'x' })
    expect(writeText).not.toHaveBeenCalled()
  })

  it('does nothing else when the menu is closed or already open', async () => {
    const writeText = vi.fn()
    for (const name of ['AbortError', 'InvalidStateError']) {
      const share = vi.fn().mockRejectedValue(new DOMException('no', name))
      expect(await shareOrCopy('x', { share, clipboard: { writeText } })).toBe('cancelled')
    }
    expect(writeText).not.toHaveBeenCalled()
  })

  it('copies when sharing fails or is missing', async () => {
    const share = vi.fn().mockRejectedValue(new DOMException('no', 'NotAllowedError'))
    const writeText = vi.fn().mockResolvedValue(undefined)
    expect(await shareOrCopy('x', { share, clipboard: { writeText } })).toBe('copied')
    expect(await shareOrCopy('x', { clipboard: { writeText } })).toBe('copied')
    expect(writeText).toHaveBeenCalledWith('x')
  })

  it('falls back to copying by hand over plain HTTP or when copying is denied', async () => {
    expect(await shareOrCopy('x', {})).toBe('manual')
    const writeText = vi.fn().mockRejectedValue(new Error('denied'))
    expect(await shareOrCopy('x', { clipboard: { writeText } })).toBe('manual')
  })
})

describe('copyFromBox', () => {
  function box() {
    return { value: 'el plan', focus: vi.fn(), setSelectionRange: vi.fn() }
  }

  it('selects all the text before copying it', () => {
    const b = box()
    const execCommand = vi.fn(() => {
      // The copy must see the whole text selected.
      expect(b.setSelectionRange).toHaveBeenCalledWith(0, 7)
      return true
    })
    expect(copyFromBox(b, { execCommand })).toBe(true)
    expect(execCommand).toHaveBeenCalledWith('copy')
  })

  it('reports a refused or broken copy, so the user copies by hand', () => {
    expect(copyFromBox(box(), { execCommand: () => false })).toBe(false)
    const broken = () => {
      throw new Error('no')
    }
    expect(copyFromBox(box(), { execCommand: broken })).toBe(false)
  })
})
