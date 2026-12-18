import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { HistoryEntry } from '../api/client'
import { HowDidItGo } from './HowDidItGo'

const outing: HistoryEntry = {
  id: 'o1',
  day: '2026-12-19',
  title: 'Títeres y helado',
  steps: [],
  chosen_at: '2026-12-17T20:00:00',
  result: null,
}

describe('HowDidItGo', () => {
  it('asks the result, then each aspect with three faces, then the spend (D-28)', () => {
    const html = renderToStaticMarkup(<HowDidItGo outing={outing} onSave={async () => {}} onBack={() => {}} />)
    expect(html).toContain('Sáb 19/12 · Títeres y helado')
    for (const text of ['Salió bárbaro', 'Zafó', 'Nos clavamos', 'Gasto real por persona']) {
      expect(html).toContain(text)
    }
    for (const aspect of ['Espera', 'Lugar', 'Comida', 'Ruido', 'Precio', 'Atención', 'Para los chicos', 'Clima']) {
      for (const feeling of ['Me gustó', 'Neutro', 'Lo odié']) {
        expect(html).toContain(`aria-label="${aspect}: ${feeling}"`)
      }
    }
    // Nothing is picked yet, so it can't be saved; and there are no stars.
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Guardar<\/button>/)
    expect(html).not.toMatch(/aria-checked="true"/)
    expect(html).not.toContain('★')
  })
})
