/** Texts the plan cards show, from the Recommendation the API returns (D-03, D-05, D-23). */
import type { Plan, Profile, Step } from '../api/client'

const CITY = { parana: 'Paraná', santa_fe: 'Santa Fe' } as const
const RISK = { low: 'Riesgo bajo', medium: 'Riesgo medio', high: 'Riesgo alto' } as const
const WEEKDAY = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb']

export function money(amount: number): string {
  return `$${amount.toLocaleString('es-AR')}`
}

export function cityName(city: string | null | undefined): string | null {
  return city ? (CITY[city as keyof typeof CITY] ?? null) : null
}

export function riskLabel(risk: Plan['risk']): string {
  return RISK[risk]
}

/** The tag next to a step: Gratis, A la gorra, $ with the amount when known, or nothing. */
export function costTag(step: Pick<Step, 'cost' | 'approx_cost_ars'>): string | null {
  if (step.cost === 'free') return 'Gratis'
  if (step.cost === 'pay_what_you_want') return 'A la gorra'
  if (step.cost === 'paid') return step.approx_cost_ars ? money(step.approx_cost_ars) : '$'
  return null
}

export function duration(minutes: number): string {
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (!hours) return `${rest} min`
  return rest ? `${hours} h ${rest} min` : `${hours} h`
}

/** "2 paradas · 3 h · $5.000": only what is known; numbers are never invented. */
export function planSummary(plan: Plan): string {
  const stops = plan.steps.length
  const parts = [`${stops} ${stops === 1 ? 'parada' : 'paradas'}`]
  if (plan.duration_minutes) parts.push(duration(plan.duration_minutes))
  if (plan.total_cost_ars != null) parts.push(money(plan.total_cost_ars))
  return parts.join(' · ')
}

/** "Cruza el túnel a Santa Fe · peaje $1.200", or null when the plan stays in one city. */
export function tunnelNotice(plan: Plan, origin: Profile['origin_city']): string | null {
  if (!plan.crosses_tunnel) return null
  const other = plan.steps.map((step) => step.city).find((city) => city && city !== origin)
  const target = cityName(other)
  const notice = target ? `Cruza el túnel a ${target}` : 'Cruza el túnel'
  return plan.toll_ars != null ? `${notice} · peaje ${money(plan.toll_ars)}` : notice
}

export interface Chip {
  label: string
  /** The origin city was assumed (D-23): tapping it lets the user correct it. */
  changeOrigin?: boolean
}

/** What the agent understood about the group, as chips above the plans. */
export function profileChips(profile: Profile): Chip[] {
  const chips: Chip[] = []
  const people = (profile.adults ?? 0) + (profile.kids ?? profile.kids_ages?.length ?? 0)
  if (people) chips.push({ label: `${people} ${people === 1 ? 'persona' : 'personas'}` })
  const ages = profile.kids_ages ?? []
  if (ages.length) {
    const list = ages.length > 1 ? `${ages.slice(0, -1).join(', ')} y ${ages.at(-1)}` : `${ages[0]}`
    chips.push({ label: `${ages.length > 1 ? 'Chicos' : 'Chico'} de ${list}` })
  } else if (profile.kids) {
    chips.push({ label: `${profile.kids} ${profile.kids === 1 ? 'chico' : 'chicos'}` })
  }
  const when = whenLabel(profile)
  if (when) chips.push({ label: when })
  if (profile.transport) chips.push({ label: capitalize(profile.transport) })
  if (profile.budget_cap_ars != null) chips.push({ label: `Hasta ${money(profile.budget_cap_ars)}` })
  const origin = cityName(profile.origin_city)
  if (origin) {
    chips.push(
      profile.origin_city_assumed
        ? { label: `Desde ${origin} · cambiar`, changeOrigin: true }
        : { label: `Desde ${origin}` },
    )
  }
  return chips
}

/** "Sáb 19/12 · tarde": the outing's day and time of day, whichever is known; '' if neither. */
export function whenLabel(profile: Pick<Profile, 'day' | 'time_slot'>): string {
  return [dayLabel(profile.day), profile.time_slot].filter(Boolean).join(' · ')
}

/** "Sáb 19/12" from "2026-12-19"; null for anything else. */
export function dayLabel(day: string | null | undefined): string | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(day ?? '')
  if (!match) return null
  const [year, month, date] = match.slice(1).map(Number)
  const weekday = new Date(Date.UTC(year, month - 1, date)).getUTCDay()
  return `${WEEKDAY[weekday]} ${date}/${month}`
}

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
