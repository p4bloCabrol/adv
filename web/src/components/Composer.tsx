import { type RefObject, useLayoutEffect } from 'react'

/** Lines the box grows to before it scrolls inside (about a third of a phone screen). */
const MAX_LINES = 8

/** Phones and tablets: Enter makes a new line and the button sends, as in ChatGPT or Claude. */
function isTouch(): boolean {
  return typeof window !== 'undefined' && window.matchMedia('(pointer: coarse)').matches
}

export function Composer({
  value,
  busy,
  inputRef,
  onChange,
  onSend,
}: {
  value: string
  busy: boolean
  inputRef: RefObject<HTMLTextAreaElement | null>
  onChange: (value: string) => void
  onSend: () => void
}) {
  // Grow with the text, up to MAX_LINES, then scroll inside; back to one line once sent.
  useLayoutEffect(() => {
    const box = inputRef.current
    if (!box) return
    const style = getComputedStyle(box)
    const line = parseFloat(style.lineHeight) || 20
    const padding = parseFloat(style.paddingTop) + parseFloat(style.paddingBottom)
    const border = parseFloat(style.borderTopWidth) + parseFloat(style.borderBottomWidth)
    const max = line * MAX_LINES + padding + border
    box.style.height = 'auto'
    const wanted = box.scrollHeight + border
    box.style.height = `${Math.min(wanted, max)}px`
    box.style.overflowY = wanted > max ? 'auto' : 'hidden'
  }, [value, inputRef])

  return (
    <form
      className="composer"
      onSubmit={(event) => {
        event.preventDefault()
        onSend()
      }}
    >
      {/* One rounded box holding the text and, in its bottom-right corner, the send button,
          as in ChatGPT, Claude or Gemini. */}
      <div className="composer-box">
        <textarea
          ref={inputRef}
          value={value}
          rows={1}
          maxLength={1000}
          enterKeyHint={isTouch() ? 'enter' : 'send'}
          placeholder="Contame cómo es la salida…"
          aria-label="Contame cómo es la salida"
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey && !isTouch()) {
              event.preventDefault()
              onSend()
            }
          }}
        />
        <button type="submit" className="send" disabled={busy || !value.trim()} aria-label="Enviar">
          {/* An SVG, not the "→" character: each font puts that glyph at its own height. */}
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
            <path
              d="M5 12h13M13 6l6 6-6 6"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </button>
      </div>
    </form>
  )
}
