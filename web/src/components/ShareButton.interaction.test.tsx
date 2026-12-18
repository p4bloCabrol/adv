// @vitest-environment jsdom
/** The hidden share button (D-27): kept working for when it comes back. */
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { plan, PROFILE } from '../test/fixtures'
import { ShareButton } from './ShareButton'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('ShareButton', () => {
  it("opens the phone's share menu with the plan as text", async () => {
    const share = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { share })
    render(<ShareButton plan={plan()} profile={PROFILE} />)
    fireEvent.click(screen.getByRole('button', { name: 'Compartir' }))
    await vi.waitFor(() => expect(share).toHaveBeenCalledTimes(1))
    expect(share.mock.calls[0][0].text).toMatch(/^Títeres y helado\nSáb 19\/12 · tarde/)
  })

  it('without share or clipboard it shows the text to copy, and Copiar copies it', async () => {
    vi.stubGlobal('navigator', {})
    document.execCommand = vi.fn(() => true)
    render(<ShareButton plan={plan()} profile={PROFILE} />)
    fireEvent.click(screen.getByRole('button', { name: 'Compartir' }))
    const box = await screen.findByRole<HTMLTextAreaElement>('textbox', { name: 'Texto del plan para copiar' })
    expect(box.value).toContain('Lugar en el link de Google Maps') // no Places name (D-27)
    expect(box.value).not.toContain('Heladería Costanera')
    fireEvent.click(screen.getByRole('button', { name: /Copiar/ }))
    expect(document.execCommand).toHaveBeenCalledWith('copy')
    expect(screen.getByRole('button', { name: /Copiado/ })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
    expect(screen.queryByRole('textbox')).toBeNull()
  })
})
