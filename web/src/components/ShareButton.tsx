import { useEffect, useRef, useState } from 'react'
import type { Plan, Profile } from '../api/client'
import { copyFromBox, shareOrCopy, shareText, type ShareResult } from '../lib/share'

/**
 * Hidden for now (D-27): no screen uses it until the app is published and has logins. Its
 * text names no Places venue, but the model's title can: rework it before showing it again.
 *
 * "Compartir": the share menu, or "Copiado", or the text to copy by hand.
 */
export function ShareButton({
  plan,
  profile,
  className = 'secondary',
}: {
  plan: Plan
  profile: Profile
  className?: string
}) {
  const [result, setResult] = useState<ShareResult | null>(null)
  const text = shareText(plan, profile)
  const box = useRef<HTMLTextAreaElement>(null)
  /** The "Copiar" button's last try: copied, refused (copy by hand), or not tried yet. */
  const [copied, setCopied] = useState<boolean | null>(null)

  useEffect(() => {
    if (result === 'manual') {
      // iOS ignores select() on a read-only box outside a tap; focus plus a range works.
      box.current?.focus()
      box.current?.setSelectionRange(0, box.current.value.length)
    }
    if (result !== 'copied') return
    const timer = setTimeout(() => setResult(null), 2000)
    return () => clearTimeout(timer)
  }, [result])

  useEffect(() => {
    if (!copied) return
    const timer = setTimeout(() => setCopied(null), 2000)
    return () => clearTimeout(timer)
  }, [copied])

  async function share() {
    if (result === 'manual') {
      setResult(null)
      setCopied(null)
      return
    }
    // Not disabled while the menu is open: on some phones its promise never settles.
    setResult(await shareOrCopy(text))
  }

  return (
    <>
      <button type="button" className={`share ${className}`} onClick={share}>
        {result === 'copied' ? 'Copiado' : result === 'manual' ? 'Cerrar' : 'Compartir'}
      </button>
      {result === 'manual' && (
        <div className="share-box">
          <textarea
            ref={box}
            className="share-text"
            readOnly
            rows={Math.min(12, text.split('\n').length)}
            value={text}
            aria-label="Texto del plan para copiar"
          />
          <button
            type="button"
            className="copy"
            onClick={() => box.current && setCopied(copyFromBox(box.current))}
          >
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
              <rect x="9" y="9" width="11" height="11" rx="2" fill="none" stroke="currentColor" strokeWidth="2" />
              <path d="M5 15V6a2 2 0 0 1 2-2h9" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            </svg>
            {copied ? 'Copiado' : 'Copiar'}
          </button>
          {copied === false && (
            <p className="muted share-hint">No se pudo copiar: mantené apretado el texto.</p>
          )}
        </div>
      )}
    </>
  )
}
