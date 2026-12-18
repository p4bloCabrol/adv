/** Plans and profiles shaped like the API's answers, for component tests. */
import type { Plan, Profile, Step } from '../api/client'

export const EVENT_STEP: Step = {
  time: '18:00', name: 'Títeres en el parque', detail: 'Función para chicos', cost: 'free',
  venue: 'Parque Urquiza', address: 'Av. Laurencena s/n', city: 'parana', event_id: 'e1', place_id: null,
  approx_cost_ars: null,
}

export const PLACE_STEP: Step = {
  time: '20:00', name: 'Heladería Costanera', detail: 'Helado', cost: 'paid', venue: null,
  address: 'San Martín 900', city: 'santa_fe', event_id: null, place_id: 'ChIJ1', approx_cost_ars: null,
}

export function plan(changes: Partial<Plan> = {}): Plan {
  return {
    title: 'Títeres y helado', risk: 'low', signals_for: ['Gratis'], signals_against: ['Cierra temprano'],
    explanation: 'Corto y para chicos.', crosses_tunnel: false, duration_minutes: 150, total_cost_ars: null,
    toll_ars: null, steps: [EVENT_STEP, PLACE_STEP], ...changes,
  } as Plan
}

export const PROFILE: Profile = {
  adults: 2, kids: 2, day: '2026-12-19', time_slot: 'tarde', origin_city: 'parana', origin_city_assumed: false,
} as Profile
