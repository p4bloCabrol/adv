import type { ReactNode } from 'react'

/** A chat message: the agent's on the left, the user's on the right. */
export function Bubble({
  from = 'agent',
  className,
  role,
  live,
  children,
}: {
  from?: 'agent' | 'user'
  className?: string
  role?: 'status'
  /** Read out when it changes, like the progress bubble. */
  live?: boolean
  children: ReactNode
}) {
  return (
    <p
      className={['bubble', `bubble-${from}`, className].filter(Boolean).join(' ')}
      role={role}
      aria-live={live ? 'polite' : undefined}
    >
      {children}
    </p>
  )
}
