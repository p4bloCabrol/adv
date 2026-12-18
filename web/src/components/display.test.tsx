/** What the plan pieces show, rendered to HTML (D-23, D-26). */
import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { EVENT_STEP, PLACE_STEP, plan } from '../test/fixtures'
import { PlanSteps } from './PlanSteps'
import { Steps } from './Steps'

afterEach(() => {
  vi.unstubAllEnvs()
  vi.resetModules()
})

describe('Steps', () => {
  it('shows each step with time, name, detail, where and cost, and credits Google Maps', () => {
    const html = renderToStaticMarkup(<Steps steps={[EVENT_STEP, PLACE_STEP]} />)
    for (const text of ['18:00', 'Títeres en el parque', 'Función para chicos', 'Parque Urquiza · Av. Laurencena s/n', 'Gratis']) {
      expect(html).toContain(text)
    }
    expect(html.match(/Google Maps/g)).toHaveLength(1) // only the Places step (D-22)
    expect(html).toContain('San Martín 900')
  })

  it('leaves out what is unknown instead of inventing it', () => {
    const html = renderToStaticMarkup(
      <Steps steps={[{ ...EVENT_STEP, time: null, venue: null, address: null, cost: 'unknown' }]} />,
    )
    expect(html).not.toContain('step-where')
    expect(html).not.toContain('class="cost"')
    expect(html).toContain('<span class="step-time"></span>')
  })
})

describe('PlanSteps', () => {
  it('shows the steps, and the tunnel notice only when the plan crosses (D-23)', () => {
    const stays = renderToStaticMarkup(<PlanSteps plan={plan()} origin="parana" />)
    expect(stays).toContain('Títeres en el parque')
    expect(stays).not.toContain('class="tunnel"')
    const crosses = renderToStaticMarkup(<PlanSteps plan={plan({ crosses_tunnel: true })} origin="parana" />)
    expect(crosses).toContain('<p class="tunnel">Cruza el túnel a Santa Fe</p>')
  })
})

describe('MapView', () => {
  async function mapView() {
    return (await import('./MapView')).MapView // reads the key when the module loads
  }

  it('says the map needs a key when there is none', async () => {
    vi.stubEnv('VITE_GOOGLE_MAPS_EMBED_KEY', '')
    const MapView = await mapView()
    expect(renderToStaticMarkup(<MapView plans={[plan()]} />)).toContain('El mapa necesita la clave')
  })

  it('draws one Google map per plan, and says so when a plan has nowhere to show', async () => {
    vi.stubEnv('VITE_GOOGLE_MAPS_EMBED_KEY', 'test-key')
    const MapView = await mapView()
    const nowhere = plan({ title: 'Paseo', steps: [{ ...EVENT_STEP, venue: null, address: null, city: null }] })
    const html = renderToStaticMarkup(<MapView plans={[plan(), nowhere]} />)
    expect(html.match(/<iframe/g)).toHaveLength(1)
    expect(html).toContain('title="Mapa del plan 1"')
    expect(html).toContain('https://www.google.com/maps/embed/v1/directions?key=test-key')
    expect(html).toContain('Este plan no tiene un lugar para mostrar en el mapa.')
  })
})
