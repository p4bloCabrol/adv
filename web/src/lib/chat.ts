/**
 * The conversation, kept on the device until the end of the day (D-26), so reopening the
 * app picks it up. It holds Google place names for at most that day, on the user's own
 * device only; the server keeps nothing from Google but place_id (D-06). Revisit with real
 * sessions (accounts).
 */
import type { Recommendation } from '../api/client'

export type Entry =
  | { id: number; role: 'user'; text: string }
  | { id: number; role: 'progress'; label: string }
  | {
      id: number
      role: 'answer'
      answer: Recommendation
      sessionId: string
      /** The plan saved with "Vamos con este plan", so it can't be saved twice. */
      chosenIndex: number | null
    }
  | { id: number; role: 'error'; text: string }

export interface SavedChat {
  day: string
  sessionId: string | null
  entries: Entry[]
}

const KEY = 'adv-chat'
const VERSION = 1

/** The device's local date as YYYY-MM-DD: a chat expires when the day changes. */
export function localDay(now: Date = new Date()): string {
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${now.getFullYear()}-${month}-${day}`
}

export function saveChat(
  storage: Pick<Storage, 'setItem' | 'removeItem'>,
  chat: SavedChat,
): void {
  // Progress bubbles belong to a request in flight: they'd be stuck after a reload.
  const entries = chat.entries.filter((entry) => entry.role !== 'progress')
  try {
    if (!entries.length) storage.removeItem(KEY)
    else storage.setItem(KEY, JSON.stringify({ version: VERSION, ...chat, entries }))
  } catch {
    // Storage full or blocked (private mode): the chat just won't survive a reload.
  }
}

/** Today's saved chat, or null if there is none, it is from another day, or it is broken. */
export function loadChat(
  storage: Pick<Storage, 'getItem' | 'removeItem'>,
  today: string,
): SavedChat | null {
  let raw: string | null
  try {
    raw = storage.getItem(KEY)
  } catch {
    return null // storage blocked: start with no saved chat
  }
  if (raw === null) return null
  let saved: unknown
  try {
    saved = JSON.parse(raw)
  } catch {
    saved = null
  }
  const valid =
    typeof saved === 'object' &&
    saved !== null &&
    (saved as { version?: unknown }).version === VERSION &&
    (saved as { day?: unknown }).day === today &&
    Array.isArray((saved as { entries?: unknown }).entries)
  if (!valid) {
    try {
      storage.removeItem(KEY) // another day's chat, or an unreadable one
    } catch {
      // nothing to do: it just stays until storage works again
    }
    return null
  }
  const { day, sessionId, entries } = saved as SavedChat
  return { day, sessionId: typeof sessionId === 'string' ? sessionId : null, entries }
}
