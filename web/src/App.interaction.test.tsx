// @vitest-environment jsdom
/** The app around "¿Cómo les fue?" (D-28), with the API faked at fetch (D-29). */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import type { HistoryEntry } from './api/client'
import { localDay } from './lib/chat'

const PENDING: HistoryEntry = {
  id: 'o1', day: '2026-01-02', title: 'Títeres y helado', steps: [],
  chosen_at: '2026-01-01T20:00:00', result: null,
}

let posted: { url: string; body: unknown }[]

beforeEach(() => {
  localStorage.clear()
  posted = []
  window.scrollTo = vi.fn()
  Element.prototype.scrollIntoView = vi.fn()
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/history') return Response.json([PENDING])
    posted.push({ url, body: JSON.parse(init?.body as string) })
    return Response.json({ result: 'bad', aspects: {}, spend_per_person_ars: null, logged_at: 'x' })
  }))
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

/** A chat from earlier today, so "+" has something to clear. */
function restoreAChat() {
  localStorage.setItem('adv-chat', JSON.stringify({
    version: 1, day: localDay(), sessionId: 's1', entries: [{ id: 1, role: 'user', text: 'sábado' }],
  }))
}

const composer = () => screen.queryByRole('textbox', { name: 'Contame cómo es la salida' })

describe('¿Cómo les fue? in the app', () => {
  it('asks about a past outing, opens the screen, and saving thanks you in the chat', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Contar' }))
    expect(screen.getByRole('heading', { name: '¿Cómo les fue?' })).toBeTruthy()
    expect(composer()).toBeNull() // the screen replaces the chat

    fireEvent.click(screen.getByRole('radio', { name: /Nos clavamos/ }))
    fireEvent.click(screen.getByRole('radio', { name: 'Espera: Lo odié' }))
    fireEvent.click(screen.getByRole('button', { name: 'Guardar' }))

    expect(await screen.findByRole('status')).toHaveProperty(
      'textContent', '¡Gracias! Lo tengo en cuenta para las próximas salidas.',
    )
    expect(posted).toEqual([
      { url: '/api/outings/o1/result', body: { result: 'bad', aspects: { wait: 'hated' }, spend_per_person_ars: null } },
    ])
    expect(screen.queryByRole('button', { name: 'Contar' })).toBeNull() // asked once
    expect(composer()).not.toBeNull()
    expect(document.activeElement).toBe(screen.getByRole('main')) // focus back in the chat
  })

  it('"Volver" on the screen returns to the chat with focus there, still asking (found in review)', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Contar' }))
    fireEvent.click(screen.getByRole('button', { name: 'Volver' }))
    expect(document.activeElement).toBe(screen.getByRole('main'))
    expect(screen.getByRole('button', { name: 'Contar' })).toBeTruthy()
  })

  it('"+" on the screen goes back to an empty chat (found in review)', async () => {
    restoreAChat()
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Contar' }))
    fireEvent.click(screen.getByRole('button', { name: 'Nueva salida' }))

    expect(screen.queryByRole('heading', { name: '¿Cómo les fue?' })).toBeNull()
    expect(composer()).not.toBeNull()
    expect(screen.queryByText('sábado')).toBeNull()
  })

  it('"Ahora no" hides the question until tomorrow', async () => {
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Ahora no' }))
    expect(screen.queryByRole('button', { name: 'Contar' })).toBeNull()
    cleanup()

    render(<App />) // opened again the same day
    await waitFor(() => expect(composer()).not.toBeNull())
    expect(screen.queryByRole('button', { name: 'Contar' })).toBeNull()
    expect(fetch).toHaveBeenCalledTimes(1) // it didn't even ask the API again
  })
})
