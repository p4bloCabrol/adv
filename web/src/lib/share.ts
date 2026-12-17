/** Share a plan as text (D-27): the phone's share menu, else the clipboard, else by hand. */
import type { Plan, Profile } from '../api/client'
import { cityName, costTag, dayLabel, planSummary, tunnelNotice } from './format'
import { mapsLink } from './maps'

/** The message: title, when, each step with where and cost, the summary and the Maps link. */
export function shareText(plan: Plan, profile: Profile): string {
  const lines = [plan.title]
  const when = [dayLabel(profile.day), profile.time_slot].filter(Boolean).join(' · ')
  if (when) lines.push(when)
  lines.push('')
  for (const step of plan.steps) {
    // On screen a bare "$" sits next to the step; in a message "Pago" reads better.
    const tag = step.cost === 'paid' && !step.approx_cost_ars ? 'Pago' : costTag(step)
    const cost = tag ? ` · ${tag}` : ''
    if (step.place_id) {
      // Places content stays on screen and on Google's map: the Maps link opens the venue by
      // its place_id (D-06, D-27). Not even the detail: the model writes it from Places data.
      lines.push(`• ${[step.time, 'Lugar en el link de Google Maps'].filter(Boolean).join(' ')}${cost}`)
      continue
    }
    lines.push(`• ${[step.time, step.name].filter(Boolean).join(' ')}${cost}`)
    const where = [step.venue, step.address, cityName(step.city)].filter(Boolean).join(', ')
    if (where) lines.push(`  ${where}`)
  }
  lines.push('', planSummary(plan))
  const tunnel = tunnelNotice(plan, profile.origin_city)
  if (tunnel) lines.push(tunnel)
  const link = mapsLink(plan)
  if (link) lines.push('', `Cómo llegar: ${link}`)
  return lines.join('\n')
}

export type ShareResult = 'shared' | 'copied' | 'manual' | 'cancelled'

type ShareNavigator = {
  share?: (data: { text: string }) => Promise<void>
  clipboard?: { writeText?: (text: string) => Promise<void> }
}

/**
 * Both APIs exist only over HTTPS or on localhost; on plain HTTP the caller shows the text to
 * copy by hand ('manual'). Closing the share menu is 'cancelled' and does nothing else.
 */
export async function shareOrCopy(
  text: string,
  nav: ShareNavigator = navigator,
): Promise<ShareResult> {
  if (typeof nav.share === 'function') {
    try {
      // Only the text: it already starts with the title, and some apps join title and text.
      await nav.share({ text })
      return 'shared'
    } catch (error) {
      // Closed menu, or a share already open (a second tap): nothing else to do.
      if (error instanceof DOMException && ['AbortError', 'InvalidStateError'].includes(error.name)) {
        return 'cancelled'
      }
    }
  }
  if (typeof nav.clipboard?.writeText === 'function') {
    try {
      await nav.clipboard.writeText(text)
      return 'copied'
    } catch {
      // Denied or not focused: fall back to copying by hand.
    }
  }
  return 'manual'
}

type CopyBox = Pick<HTMLTextAreaElement, 'focus' | 'setSelectionRange' | 'value'>

/**
 * The "Copiar" button next to the text, for plain HTTP, where there is no Clipboard API.
 * execCommand('copy') is deprecated but still the only copy that works there (D-27). It must
 * run inside the tap. False means the browser refused: the user copies by hand.
 */
export function copyFromBox(box: CopyBox, doc: Pick<Document, 'execCommand'> = document): boolean {
  box.focus()
  box.setSelectionRange(0, box.value.length)
  try {
    return doc.execCommand('copy')
  } catch {
    return false
  }
}
