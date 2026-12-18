/**
 * "¿Cómo les fue?" (D-28): which outing to ask about, and the screen's labels. The result and
 * the map of aspects go to the API; the agent reads them before the next recommendation.
 */
import type { Aspect, Feeling, HistoryEntry } from '../api/client'

export type Result = 'great' | 'ok' | 'bad'

export const RESULTS: { value: Result; label: string }[] = [
  { value: 'great', label: 'Salió bárbaro' },
  { value: 'ok', label: 'Zafó' },
  { value: 'bad', label: 'Nos clavamos' },
]

/** In the screen's order; Clima is logged but never counted against a venue. */
export const ASPECTS: { value: Aspect; label: string }[] = [
  { value: 'wait', label: 'Espera' },
  { value: 'place', label: 'Lugar' },
  { value: 'food', label: 'Comida' },
  { value: 'noise', label: 'Ruido' },
  { value: 'price', label: 'Precio' },
  { value: 'service', label: 'Atención' },
  { value: 'kids', label: 'Para los chicos' },
  { value: 'weather', label: 'Clima' },
]

export const FEELINGS: { value: Feeling; label: string; face: string }[] = [
  { value: 'liked', label: 'Me gustó', face: '😊' },
  { value: 'neutral', label: 'Neutro', face: '😐' },
  { value: 'hated', label: 'Lo odié', face: '😠' },
]

/**
 * The day an outing happened: its plan's day if it is a real date (the model writes it), else
 * the day it was chosen (found in review: "sábado" never counted as past).
 */
function outingDay(outing: HistoryEntry): string {
  return outing.day && /^\d{4}-\d{2}-\d{2}$/.test(outing.day) ? outing.day : outing.chosen_at.slice(0, 10)
}

/** The newest outing whose day has passed with no result logged, or null. */
export function pendingOuting(history: HistoryEntry[], today: string): HistoryEntry | null {
  return history.find((outing) => outing.result === null && outingDay(outing) < today) ?? null
}

/** The spend as typed ("$ 5.000", "5000"): pesos, null if blank, undefined if it isn't one. */
export function parseSpend(text: string): number | null | undefined {
  const trimmed = text.trim()
  if (!trimmed) return null
  // Dots only as thousands separators: "12.50" isn't $1250 (found in review).
  if (!/^\$?\s*(\d{1,3}(\.\d{3})+|\d+)$/.test(trimmed)) return undefined
  const pesos = Number(trimmed.replace(/[^\d]/g, ''))
  return Number.isSafeInteger(pesos) && pesos <= 10_000_000 ? pesos : undefined
}

const DISMISSED = 'adv-how-did-it-go-dismissed'

/** "Ahora no" hides the question until the next day. */
export function dismissedToday(storage: Pick<Storage, 'getItem'>, today: string): boolean {
  try {
    return storage.getItem(DISMISSED) === today
  } catch {
    return false
  }
}

export function dismissToday(storage: Pick<Storage, 'setItem'>, today: string): void {
  try {
    storage.setItem(DISMISSED, today)
  } catch {
    // Blocked storage: the question just comes back on the next visit.
  }
}
