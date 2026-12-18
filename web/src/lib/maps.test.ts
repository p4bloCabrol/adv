import { describe, expect, it } from 'vitest'
import type { Plan, Step } from '../api/client'
import { embedUrl, stopOf } from './maps'

const event = { name: 'Títeres', detail: 'x', cost: 'free', venue: 'Parque Urquiza', address: 'Av. Laurencena s/n', city: 'parana' } as Step
const place = { name: '', detail: '', cost: 'paid', place_id: 'ChIJ123' } as Step
const nowhere = { name: 'Feria', detail: 'x', cost: 'free' } as Step

function plan(steps: Step[]): Plan {
  return {
    title: 'x', risk: 'low', signals_for: [], signals_against: [], explanation: 'x',
    crosses_tunnel: false, steps,
  } as Plan
}

describe('embedUrl', () => {
  it('draws the route between the steps, places by place_id', () => {
    const url = new URL(embedUrl(plan([event, place]), 'KEY')!)
    expect(url.pathname).toBe('/maps/embed/v1/directions')
    expect(url.searchParams.get('origin')).toBe('Parque Urquiza, Av. Laurencena s/n, Paraná, Argentina')
    expect(url.searchParams.get('destination')).toBe('place_id:ChIJ123')
    expect(url.searchParams.get('key')).toBe('KEY')
    expect(url.searchParams.has('waypoints')).toBe(false)
  })

  it('passes middle steps as waypoints and shows a single stop as a place', () => {
    const three = new URL(embedUrl(plan([event, place, event]), 'KEY')!)
    expect(three.searchParams.get('waypoints')).toBe('place_id:ChIJ123')
    const one = new URL(embedUrl(plan([place]), 'KEY')!)
    expect(one.pathname).toBe('/maps/embed/v1/place')
    expect(one.searchParams.get('q')).toBe('place_id:ChIJ123')
  })

  it('gives no map without a key or without any known place', () => {
    expect(embedUrl(plan([event]), undefined)).toBeNull()
    expect(embedUrl(plan([nowhere]), 'KEY')).toBeNull()
    expect(stopOf(nowhere)).toBeNull()
    // A city alone would pin the city center: not a stop (stage 6 audit: one rule with the link).
    expect(stopOf({ ...nowhere, city: 'parana' })).toBeNull()
  })
})
