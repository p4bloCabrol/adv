// @vitest-environment jsdom
/** "¿Cómo les fue?" used like a person would (D-28, D-29). */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { HistoryEntry } from '../api/client'
import { HowDidItGo } from './HowDidItGo'

const outing: HistoryEntry = {
  id: 'o1', day: '2026-12-19', title: 'Títeres y helado', steps: [],
  chosen_at: '2026-12-17T20:00:00', result: null,
}

beforeEach(() => {
  window.scrollTo = vi.fn() // jsdom doesn't scroll
})
afterEach(cleanup)

const save = () => screen.getByRole<HTMLButtonElement>('button', { name: 'Guardar' })
const spend = () => screen.getByLabelText('Gasto real por persona')

describe('HowDidItGo', () => {
  it('sends the result, the aspects that were rated and the spend', async () => {
    const onSave = vi.fn().mockResolvedValue(undefined)
    render(<HowDidItGo outing={outing} onSave={onSave} onBack={() => {}} />)

    expect(save().disabled).toBe(true) // nothing picked yet
    fireEvent.click(screen.getByRole('radio', { name: /Nos clavamos/ }))
    expect(save().disabled).toBe(false)
    fireEvent.click(screen.getByRole('radio', { name: 'Espera: Lo odié' }))
    fireEvent.click(screen.getByRole('radio', { name: 'Comida: Me gustó' }))
    fireEvent.click(screen.getByRole('radio', { name: 'Clima: Lo odié' }))
    fireEvent.click(screen.getByRole('radio', { name: 'Clima: Lo odié' })) // again: blank
    fireEvent.change(spend(), { target: { value: '$ 5.000' } })
    fireEvent.click(save())

    await waitFor(() => expect(onSave).toHaveBeenCalledTimes(1))
    expect(onSave).toHaveBeenCalledWith({
      result: 'bad',
      aspects: { wait: 'hated', food: 'liked' },
      spend_per_person_ars: 5000,
    })
  })

  it('a spend that is not an amount gets a quiet hint and blocks saving; blank is fine', () => {
    render(<HowDidItGo outing={outing} onSave={vi.fn()} onBack={() => {}} />)
    fireEvent.click(screen.getByRole('radio', { name: /Zafó/ }))

    fireEvent.change(spend(), { target: { value: 'mucho' } })
    const hint = screen.getByText('Escribí solo el monto, en pesos.')
    expect(hint.getAttribute('role')).toBeNull() // not announced on every keystroke
    expect(spend().getAttribute('aria-describedby')).toBe(hint.id)
    expect(save().disabled).toBe(true)

    fireEvent.change(spend(), { target: { value: '' } })
    expect(screen.queryByText('Escribí solo el monto, en pesos.')).toBeNull()
    expect(save().disabled).toBe(false)
  })

  it('when saving fails it says why and lets you try again', async () => {
    const onSave = vi.fn().mockRejectedValue(new Error('No encontré esa salida.'))
    render(<HowDidItGo outing={outing} onSave={onSave} onBack={() => {}} />)
    fireEvent.click(screen.getByRole('radio', { name: /Salió bárbaro/ }))
    fireEvent.click(save())

    expect((await screen.findByRole('alert')).textContent).toBe('No encontré esa salida.')
    expect(save().disabled).toBe(false)
  })

  it('opens at the top with focus on its title, and "Volver" goes back', () => {
    const onBack = vi.fn()
    render(<HowDidItGo outing={outing} onSave={vi.fn()} onBack={onBack} />)
    expect(document.activeElement).toBe(screen.getByRole('heading', { name: '¿Cómo les fue?' }))
    expect(window.scrollTo).toHaveBeenCalledWith({ top: 0 })
    fireEvent.click(screen.getByRole('button', { name: 'Volver' }))
    expect(onBack).toHaveBeenCalledTimes(1)
  })
})
