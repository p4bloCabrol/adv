/**
 * Sharing is hidden until the app is published and has logins (D-27): a shared text or image
 * would take Places content (even in the model's title) out of the app, which Google's terms
 * forbid. Rendered to HTML on the server, so no DOM library is needed.
 */
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { Plan, Profile } from '../api/client'
import { Confirmation } from './Confirmation'
import { PlanCard } from './PlanCard'

const plan = {
  title: 'Cine en Las Tipas', risk: 'low', signals_for: [], signals_against: [], explanation: 'x',
  crosses_tunnel: false, duration_minutes: 120, total_cost_ars: null,
  steps: [{ time: '16:00', name: 'Las Tipas', detail: 'x', cost: 'paid', place_id: 'ChIJ1' }],
} as unknown as Plan
const profile = { day: '2026-12-19', origin_city: 'parana' } as Profile
const noop = () => {}

describe('sharing stays hidden (D-27)', () => {
  it('has no Compartir or Imagen button on a plan card or the confirmation screen', () => {
    const screens = [
      renderToStaticMarkup(
        <PlanCard plan={plan} rank={1} profile={profile} chosen={false} busy={false} onChoose={noop} onChange={noop} />,
      ),
      renderToStaticMarkup(<Confirmation plan={plan} profile={profile} onBack={noop} />),
    ]
    for (const html of screens) {
      expect(html).toContain('Las Tipas') // the screen itself still shows Places content
      expect(html).not.toMatch(/Compartir|Imagen|class="share/)
    }
  })
})
