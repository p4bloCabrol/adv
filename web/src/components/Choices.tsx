import { type KeyboardEvent, type ReactNode, useRef } from 'react'

export interface Choice<T extends string> {
  value: T
  content: ReactNode
  /** What a screen reader says, when the content alone doesn't (a face). */
  label?: string
  title?: string
  className?: string
}

const STEPS: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }

/**
 * Pick one of a few options, as a radio group of buttons ("¿Cómo les fue?", D-28). Like a
 * native radio group, it is one Tab stop and the arrow keys move the choice (found in
 * review: 27 Tab stops on that screen). With `clearable`, tapping the chosen option again
 * clears it.
 */
export function Choices<T extends string>({
  label,
  options,
  value,
  onChange,
  clearable = false,
  className,
}: {
  label: string
  options: Choice<T>[]
  value: T | null
  onChange: (value: T | null) => void
  clearable?: boolean
  className?: string
}) {
  const buttons = useRef<(HTMLButtonElement | null)[]>([])
  const current = options.findIndex((option) => option.value === value)
  const tabStop = current === -1 ? 0 : current

  function move(event: KeyboardEvent, index: number) {
    const step = STEPS[event.key]
    if (!step) return
    event.preventDefault()
    const next = (index + step + options.length) % options.length
    onChange(options[next].value)
    buttons.current[next]?.focus()
  }

  return (
    <span className={className} role="radiogroup" aria-label={label}>
      {options.map((option, index) => (
        <button
          key={option.value}
          ref={(button) => {
            buttons.current[index] = button
          }}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          aria-label={option.label}
          title={option.title}
          className={option.className}
          tabIndex={index === tabStop ? 0 : -1}
          onClick={() => onChange(clearable && value === option.value ? null : option.value)}
          onKeyDown={(event) => move(event, index)}
        >
          {option.content}
        </button>
      ))}
    </span>
  )
}
