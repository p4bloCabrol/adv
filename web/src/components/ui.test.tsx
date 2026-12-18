/** The small shared pieces of the screens, rendered to HTML (no DOM library needed). */
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Ask } from './Ask'
import { Bubble } from './Bubble'
import { Choices } from './Choices'
import { ErrorNotice } from './ErrorNotice'
import { ScreenTitle } from './ScreenTitle'

const html = renderToStaticMarkup
const noop = () => {}

describe('Bubble', () => {
  it("is the agent's by default and the user's when asked, with extra classes kept", () => {
    expect(html(<Bubble>Hola</Bubble>)).toBe('<p class="bubble bubble-agent">Hola</p>')
    expect(html(<Bubble from="user">Sábado</Bubble>)).toBe('<p class="bubble bubble-user">Sábado</p>')
    expect(html(<Bubble className="progress" live>Buscando…</Bubble>)).toBe(
      '<p class="bubble bubble-agent progress" aria-live="polite">Buscando…</p>',
    )
    expect(html(<Bubble role="status">Gracias</Bubble>)).toContain('role="status"')
  })

  it('shows text from the API as text, never as HTML (D-21)', () => {
    expect(html(<Bubble>{'<img src=x onerror=alert(1)>'}</Bubble>)).toContain('&lt;img')
  })
})

describe('ErrorNotice', () => {
  it('announces an error, but a field hint is linked by id instead of interrupting typing', () => {
    expect(html(<ErrorNotice>No pude guardarlo.</ErrorNotice>)).toBe(
      '<p class="notice notice-error" role="alert">No pude guardarlo.</p>',
    )
    expect(html(<ErrorNotice id="spend-hint">Solo el monto.</ErrorNotice>)).toBe(
      '<p class="notice notice-error" id="spend-hint">Solo el monto.</p>',
    )
  })
})

describe('ScreenTitle', () => {
  it('joins the known context parts and leaves the line out when there are none', () => {
    expect(html(<ScreenTitle context={['Plan elegido', null, 'tarde']} title="Títeres" />)).toBe(
      '<p class="eyebrow">Plan elegido · tarde</p><h2 class="screen-title">Títeres</h2>',
    )
    expect(html(<ScreenTitle context={[null, undefined, '']} title="¿Cómo les fue?" />)).toBe(
      '<h2 class="screen-title">¿Cómo les fue?</h2>',
    )
    expect(html(<ScreenTitle context={[]} title="x" focus />)).toBe(
      '<h2 class="screen-title" tabindex="-1">x</h2>',
    )
  })
})

describe('Ask', () => {
  it('asks one question with a secondary and a primary answer', () => {
    const markup = html(
      <Ask
        label="Conversación de hoy"
        question="¿Seguimos?"
        no={{ text: 'Empezar de nuevo', onClick: noop }}
        yes={{ text: 'Seguir', onClick: noop }}
      />,
    )
    expect(markup).toContain('role="group" aria-label="Conversación de hoy"')
    expect(markup).toMatch(/class="secondary">Empezar de nuevo<\/button>.*class="primary">Seguir<\/button>/)
  })
})

describe('Choices', () => {
  const options = [
    { value: 'liked' as const, content: '😊', label: 'Espera: Me gustó' },
    { value: 'hated' as const, content: '😠', label: 'Espera: Lo odié' },
  ]

  it('is a radio group with the chosen option checked and each option named', () => {
    const markup = html(<Choices label="Espera" options={options} value="hated" onChange={noop} />)
    expect(markup).toContain('role="radiogroup" aria-label="Espera"')
    expect(markup).toContain('aria-checked="false" aria-label="Espera: Me gustó"')
    expect(markup).toContain('aria-checked="true" aria-label="Espera: Lo odié"')
    expect(html(<Choices label="Espera" options={options} value={null} onChange={noop} />)).not.toContain(
      'aria-checked="true"',
    )
  })

  it('is one Tab stop: the chosen option, or the first when none is chosen', () => {
    const stops = (markup: string) => [...markup.matchAll(/tabindex="(-?\d)"/g)].map((m) => m[1])
    expect(stops(html(<Choices label="Espera" options={options} value="hated" onChange={noop} />))).toEqual(['-1', '0'])
    expect(stops(html(<Choices label="Espera" options={options} value={null} onChange={noop} />))).toEqual(['0', '-1'])
  })
})
