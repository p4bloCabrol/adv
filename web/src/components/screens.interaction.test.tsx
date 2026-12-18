// @vitest-environment jsdom
/** Taps and keys on the chat's pieces (D-26, D-29), found by role and name. */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { createRef } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Recommendation } from '../api/client'
import { plan, PROFILE } from '../test/fixtures'
import { Answer } from './Answer'
import { Composer } from './Composer'
import { Confirmation } from './Confirmation'
import { Header } from './Header'
import { PlanCard } from './PlanCard'
import { ProfileChips } from './ProfileChips'
import { ScreenTitle } from './ScreenTitle'

/** Phones send with the button; computers with Enter (D-26). */
function pointer(coarse: boolean) {
  // jsdom has no matchMedia, and Composer only reads .matches: a partial fake is enough.
  window.matchMedia = vi.fn().mockReturnValue({ matches: coarse }) as unknown as typeof window.matchMedia
}

beforeEach(() => {
  window.scrollTo = vi.fn()
  pointer(false)
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Header', () => {
  it('"+" starts over, and is off when there is nothing to clear', () => {
    const onNew = vi.fn()
    const { rerender } = render(<Header onNew={onNew} canStartOver />)
    fireEvent.click(screen.getByRole('button', { name: 'Nueva salida' }))
    expect(onNew).toHaveBeenCalledTimes(1)
    rerender(<Header onNew={onNew} canStartOver={false} />)
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Nueva salida' }).disabled).toBe(true)
  })
})

describe('PlanCard', () => {
  it('shows the plan and its two actions; once chosen it can not be chosen again', () => {
    const onChoose = vi.fn()
    const onChange = vi.fn()
    const card = (chosen: boolean) => (
      <PlanCard plan={plan()} rank={1} profile={PROFILE} chosen={chosen} busy={false} onChoose={onChoose} onChange={onChange} />
    )
    const { rerender } = render(card(false))
    expect(screen.getByRole('heading', { name: 'Títeres y helado' })).toBeTruthy()
    expect(screen.getByText('✓ Gratis')).toBeTruthy()
    expect(screen.getByText('! Cierra temprano')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Vamos con este plan' }))
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar algo' }))
    expect([onChoose.mock.calls.length, onChange.mock.calls.length]).toEqual([1, 1])

    rerender(card(true))
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '¡Vamos! Plan guardado' }).disabled).toBe(true)
  })

  it('warns about the tunnel when a step is in the other city (D-23)', () => {
    render(<PlanCard plan={plan({ crosses_tunnel: true })} rank={2} profile={PROFILE} chosen={false} busy={false} onChoose={vi.fn()} onChange={vi.fn()} />)
    expect(screen.getByText('Cruza el túnel a Santa Fe')).toBeTruthy()
  })
})

describe('Confirmation', () => {
  it('shows the chosen plan with its context and goes back to the chat', () => {
    const onBack = vi.fn()
    render(<Confirmation plan={plan()} profile={PROFILE} onBack={onBack} />)
    expect(screen.getByText('Plan elegido · Sáb 19/12 · tarde')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Volver al chat' }))
    expect(onBack).toHaveBeenCalledTimes(1)
  })
})

describe('ProfileChips', () => {
  it('an assumed city is a button to correct it; a stated one is plain text (D-23)', () => {
    const onChangeOrigin = vi.fn()
    const { rerender } = render(<ProfileChips profile={{ ...PROFILE, origin_city_assumed: true }} onChangeOrigin={onChangeOrigin} />)
    fireEvent.click(screen.getByRole('button', { name: 'Desde Paraná · cambiar' }))
    expect(onChangeOrigin).toHaveBeenCalledTimes(1)
    rerender(<ProfileChips profile={PROFILE} onChangeOrigin={onChangeOrigin} />)
    expect(screen.queryByRole('button')).toBeNull()
    expect(screen.getByText('Desde Paraná')).toBeTruthy()
  })
})

describe('ScreenTitle', () => {
  it('with focus, the screen opens at the top with focus on its title', () => {
    render(<ScreenTitle context={['Plan elegido']} title="Títeres" focus />)
    expect(document.activeElement).toBe(screen.getByRole('heading', { name: 'Títeres' }))
    expect(window.scrollTo).toHaveBeenCalledWith({ top: 0 })
  })
})

describe('Composer', () => {
  function composer(value: string, busy = false) {
    const onSend = vi.fn()
    const onChange = vi.fn()
    render(<Composer value={value} busy={busy} inputRef={createRef()} onChange={onChange} onSend={onSend} />)
    return { onSend, onChange, box: screen.getByRole('textbox', { name: 'Contame cómo es la salida' }) }
  }

  it('on a computer, Enter sends and Shift+Enter makes a new line', () => {
    const { onSend, box } = composer('sábado')
    fireEvent.keyDown(box, { key: 'Enter', shiftKey: true })
    expect(onSend).not.toHaveBeenCalled()
    fireEvent.keyDown(box, { key: 'Enter' })
    expect(onSend).toHaveBeenCalledTimes(1)
  })

  it('on a phone, Enter makes a new line and only the button sends', () => {
    pointer(true)
    const { onSend, box } = composer('sábado')
    fireEvent.keyDown(box, { key: 'Enter' })
    expect(onSend).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Enviar' }))
    expect(onSend).toHaveBeenCalledTimes(1)
  })

  it('passes what is typed up, and can not send blank text or while busy', () => {
    const { onChange, box } = composer('  ')
    fireEvent.change(box, { target: { value: 'domingo' } })
    expect(onChange).toHaveBeenCalledWith('domingo')
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Enviar' }).disabled).toBe(true)
    cleanup()
    composer('sábado', true)
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Enviar' }).disabled).toBe(true)
  })
})

describe('Answer', () => {
  const answer: Recommendation = {
    kind: 'plans', intro: 'Te armé dos planes.', question: null, profile: PROFILE,
    plans: [plan(), plan({ title: 'Plaza y merienda' })],
  } as Recommendation

  function show(onChosen = vi.fn(), onPrefill = vi.fn()) {
    render(<Answer answer={answer} sessionId="s1" deviceId="web-device" chosen={null} onPrefill={onPrefill} onChosen={onChosen} />)
    return { onChosen, onPrefill }
  }

  it('"Vamos con este plan" saves it through the API, then hands it up', async () => {
    const fetch = vi.fn(async (_url: string, _init: RequestInit) => Response.json({ id: 'o1' }, { status: 201 }))
    vi.stubGlobal('fetch', fetch)
    const { onChosen } = show()
    fireEvent.click(screen.getAllByRole('button', { name: 'Vamos con este plan' })[1])
    await waitFor(() => expect(onChosen).toHaveBeenCalledTimes(1))
    expect(onChosen.mock.calls[0][0]).toBe(1)
    expect(onChosen.mock.calls[0][1].title).toBe('Plaza y merienda')
    expect(JSON.parse(fetch.mock.calls[0][1].body as string)).toEqual({ session_id: 's1', plan_index: 1 })
  })

  it("shows the API's reason when the plan can't be saved", async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({ detail: 'No hay un plan con ese número.' }, { status: 404 })))
    const { onChosen } = show()
    fireEvent.click(screen.getAllByRole('button', { name: 'Vamos con este plan' })[0])
    expect((await screen.findByRole('alert')).textContent).toBe('No hay un plan con ese número.')
    expect(onChosen).not.toHaveBeenCalled()
  })

  it('"Cambiar algo" prefills the message about that plan, and Mapa swaps the list for maps', () => {
    const { onPrefill } = show()
    fireEvent.click(screen.getAllByRole('button', { name: 'Cambiar algo' })[1])
    expect(onPrefill).toHaveBeenCalledWith('Sobre el plan 2 (Plaza y merienda): ')
    fireEvent.click(screen.getByRole('tab', { name: 'Mapa' }))
    expect(screen.getByRole('tab', { name: 'Mapa' }).getAttribute('aria-selected')).toBe('true')
    expect(screen.queryByRole('button', { name: 'Vamos con este plan' })).toBeNull()
  })
})
