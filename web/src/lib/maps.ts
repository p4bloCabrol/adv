/**
 * Google Maps Embed URL for a plan (D-26): free, and a Google map, so Places content may be
 * shown on it. Steps from Places go by place_id; agenda events by their venue and address.
 */
import type { Plan, Step } from '../api/client'
import { cityName } from './format'

const BASE = 'https://www.google.com/maps/embed/v1'

export function stopOf(step: Step): string | null {
  if (step.place_id) return `place_id:${step.place_id}`
  const parts = [step.venue, step.address, cityName(step.city)].filter(Boolean)
  return parts.length ? [...parts, 'Argentina'].join(', ') : null
}

/** The iframe URL, or null when the plan has no step with a known place or no key is set. */
export function embedUrl(plan: Plan, key: string | undefined): string | null {
  if (!key) return null
  const stops = plan.steps.map(stopOf).filter((stop): stop is string => stop !== null)
  if (!stops.length) return null
  const params = new URLSearchParams({ key, language: 'es', region: 'AR' })
  if (stops.length === 1) {
    params.set('q', stops[0])
    return `${BASE}/place?${params}`
  }
  params.set('origin', stops[0])
  params.set('destination', stops.at(-1)!)
  if (stops.length > 2) params.set('waypoints', stops.slice(1, -1).join('|'))
  return `${BASE}/directions?${params}`
}
