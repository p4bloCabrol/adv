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

const LINK = 'https://www.google.com/maps'

/**
 * A step as text for a Google Maps link, or null when it says nowhere. A Places step goes by its
 * place_id, which Maps resolves on its own; its text is only the city, so no Places content
 * leaves the app (D-06, D-27). An event needs its venue or address: a city alone would send
 * people to the city center.
 */
export function placeText(step: Step): string | null {
  const city = cityName(step.city)
  if (step.place_id) return [city, 'Argentina'].filter(Boolean).join(', ')
  if (!step.venue && !step.address) return null
  return [step.venue, step.address, city, 'Argentina'].filter(Boolean).join(', ')
}

/**
 * A Google Maps URLs link to share (D-27): no key, no cost. One stop opens the place; more open
 * the route. Place IDs go along when known, so Maps picks the exact venue.
 */
export function mapsLink(plan: Plan): string | null {
  const stops = plan.steps
    .map((step) => ({ text: placeText(step), id: step.place_id ?? null }))
    .filter((stop): stop is { text: string; id: string | null } => stop.text !== null)
  if (!stops.length) return null
  const params = new URLSearchParams({ api: '1' })
  if (stops.length === 1) {
    params.set('query', stops[0].text)
    if (stops[0].id) params.set('query_place_id', stops[0].id)
    return `${LINK}/search/?${params}`
  }
  const first = stops[0]
  const last = stops.at(-1)!
  const middle = stops.slice(1, -1)
  params.set('origin', first.text)
  if (first.id) params.set('origin_place_id', first.id)
  params.set('destination', last.text)
  if (last.id) params.set('destination_place_id', last.id)
  // Maps wants one ID per waypoint, so IDs go only when every middle stop has one. Without
  // its ID a Places stop is just a city (its text), so then it is left out of the route.
  const withIds = middle.every((stop) => stop.id)
  const waypoints = withIds ? middle : middle.filter((stop) => !stop.id)
  if (waypoints.length) {
    params.set('waypoints', waypoints.map((stop) => stop.text).join('|'))
    if (withIds) params.set('waypoint_place_ids', waypoints.map((stop) => stop.id).join('|'))
  }
  return `${LINK}/dir/?${params}`
}
