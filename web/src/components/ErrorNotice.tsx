import type { ReactNode } from 'react'

/**
 * Something went wrong. An error after an action is announced (role="alert"); a hint about
 * a field the user is typing in is not, or it would interrupt every keystroke: link it to
 * the field with its id and aria-describedby instead (found in review).
 */
export function ErrorNotice({ id, children }: { id?: string; children: ReactNode }) {
  return (
    <p className="notice notice-error" id={id} role={id ? undefined : 'alert'}>
      {children}
    </p>
  )
}
