import { useEffect, useRef } from 'react'

/**
 * A screen's heading: a small context line ("Plan elegido · Sáb 19/12") over its title. With
 * `focus`, the screen opens at the top with focus on its title, so the tap that opened it
 * doesn't leave focus on a hidden button (found in review).
 */
export function ScreenTitle({
  context,
  title,
  focus = false,
}: {
  /** The context's parts; empty ones are left out. */
  context: (string | null | undefined)[]
  title: string
  focus?: boolean
}) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (!focus) return
    window.scrollTo({ top: 0 })
    heading.current?.focus()
  }, [focus])
  const line = context.filter(Boolean).join(' · ')
  return (
    <>
      {line && <p className="eyebrow">{line}</p>}
      <h2 ref={heading} className="screen-title" tabIndex={focus ? -1 : undefined}>
        {title}
      </h2>
    </>
  )
}
