// @vitest-environment jsdom
/** Taps and keys on the shared pieces (D-29). */
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Ask } from './Ask'
import { Choices } from './Choices'

afterEach(cleanup)

const FACES = [
  { value: 'liked' as const, content: '😊', label: 'Me gustó' },
  { value: 'neutral' as const, content: '😐', label: 'Neutro' },
  { value: 'hated' as const, content: '😠', label: 'Lo odié' },
]

/** Choices with its own state, as a screen uses it. */
function Faces({ clearable = false }: { clearable?: boolean }) {
  const [value, setValue] = useState<'liked' | 'neutral' | 'hated' | null>(null)
  return <Choices label="Espera" options={FACES} value={value} onChange={setValue} clearable={clearable} />
}

const checked = () => screen.getAllByRole('radio').filter((r) => r.getAttribute('aria-checked') === 'true').map((r) => r.getAttribute('aria-label'))

describe('Choices', () => {
  it('a tap picks one option, and another tap moves it', () => {
    render(<Faces />)
    fireEvent.click(screen.getByRole('radio', { name: 'Lo odié' }))
    expect(checked()).toEqual(['Lo odié'])
    fireEvent.click(screen.getByRole('radio', { name: 'Me gustó' }))
    expect(checked()).toEqual(['Me gustó'])
  })

  it('tapping the chosen option again clears it only when clearable', () => {
    render(<Faces clearable />)
    const hated = screen.getByRole('radio', { name: 'Lo odié' })
    fireEvent.click(hated)
    fireEvent.click(hated)
    expect(checked()).toEqual([])
    cleanup()

    render(<Faces />)
    fireEvent.click(screen.getByRole('radio', { name: 'Lo odié' }))
    fireEvent.click(screen.getByRole('radio', { name: 'Lo odié' }))
    expect(checked()).toEqual(['Lo odié'])
  })

  it('arrow keys move the choice and the focus, wrapping around, like a native radio group', () => {
    render(<Faces />)
    const liked = screen.getByRole('radio', { name: 'Me gustó' })
    liked.focus()
    fireEvent.keyDown(liked, { key: 'ArrowRight' })
    expect(checked()).toEqual(['Neutro'])
    expect(document.activeElement).toBe(screen.getByRole('radio', { name: 'Neutro' }))
    fireEvent.keyDown(document.activeElement!, { key: 'ArrowLeft' })
    fireEvent.keyDown(document.activeElement!, { key: 'ArrowLeft' })
    expect(checked()).toEqual(['Lo odié']) // from the first, left goes to the last
    expect(document.activeElement).toBe(screen.getByRole('radio', { name: 'Lo odié' }))
    fireEvent.keyDown(document.activeElement!, { key: 'Enter' }) // other keys do nothing
    expect(checked()).toEqual(['Lo odié'])
  })

  it('stays one Tab stop: the chosen option, as it changes', () => {
    render(<Faces />)
    const stops = () => screen.getAllByRole('radio').filter((r) => r.tabIndex === 0).map((r) => r.getAttribute('aria-label'))
    expect(stops()).toEqual(['Me gustó'])
    fireEvent.click(screen.getByRole('radio', { name: 'Lo odié' }))
    expect(stops()).toEqual(['Lo odié'])
  })
})

describe('Ask', () => {
  it('each answer calls its own action', () => {
    const no = vi.fn()
    const yes = vi.fn()
    render(<Ask label="x" question="¿Seguimos?" no={{ text: 'Empezar de nuevo', onClick: no }} yes={{ text: 'Seguir', onClick: yes }} />)
    fireEvent.click(screen.getByRole('button', { name: 'Seguir' }))
    expect([no.mock.calls.length, yes.mock.calls.length]).toEqual([0, 1])
    fireEvent.click(screen.getByRole('button', { name: 'Empezar de nuevo' }))
    expect([no.mock.calls.length, yes.mock.calls.length]).toEqual([1, 1])
  })
})
