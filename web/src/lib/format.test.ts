import { describe, expect, it } from 'vitest'
import type { Plan, Profile, Step } from '../api/client'
import { costTag, dayLabel, planSummary, profileChips, tunnelNotice, whenLabel } from './format'

function step(changes: Partial<Step> = {}): Step {
  return { name: 'Títeres', detail: 'x', cost: 'free', ...changes } as Step
}

function plan(changes: Partial<Plan> = {}): Plan {
  return {
    title: 'x', risk: 'low', signals_for: [], signals_against: [], explanation: 'x',
    crosses_tunnel: false, steps: [step()], ...changes,
  } as Plan
}

describe('costTag', () => {
  it('names each cost and shows an amount only when known', () => {
    expect(costTag(step({ cost: 'free' }))).toBe('Gratis')
    expect(costTag(step({ cost: 'pay_what_you_want' }))).toBe('A la gorra')
    expect(costTag(step({ cost: 'paid' }))).toBe('$')
    expect(costTag(step({ cost: 'paid', approx_cost_ars: 15000 }))).toBe('$15.000')
    expect(costTag(step({ cost: 'unknown' }))).toBeNull()
  })
})

describe('planSummary', () => {
  it('shows only the known parts, never an invented number', () => {
    expect(planSummary(plan())).toBe('1 parada')
    expect(planSummary(plan({ steps: [step(), step()], duration_minutes: 180, total_cost_ars: 0 })))
      .toBe('2 paradas · 3 h · $0')
    expect(planSummary(plan({ duration_minutes: 90 }))).toBe('1 parada · 1 h 30 min')
    expect(planSummary(plan({ duration_minutes: 45 }))).toBe('1 parada · 45 min')
  })
})

describe('tunnelNotice', () => {
  const crossing = plan({ crosses_tunnel: true, steps: [step({ city: 'parana' }), step({ city: 'santa_fe' })] })

  it('names the other city, either way, and the toll only when known', () => {
    expect(tunnelNotice(crossing, 'parana')).toBe('Cruza el túnel a Santa Fe')
    expect(tunnelNotice({ ...crossing, toll_ars: 1200 }, 'parana')).toBe(
      'Cruza el túnel a Santa Fe · peaje $1.200',
    )
    expect(tunnelNotice(crossing, 'santa_fe')).toBe('Cruza el túnel a Paraná')
  })

  it('says nothing for a plan that stays in one city', () => {
    expect(tunnelNotice(plan(), 'parana')).toBeNull()
  })
})

describe('profileChips', () => {
  it('shows what was understood, as in the design', () => {
    const profile = {
      adults: 2, kids: 2, kids_ages: [6, 9], day: '2026-12-19', time_slot: 'tarde-noche',
      transport: 'con auto', budget_cap_ars: 20000, origin_city: 'parana', origin_city_assumed: false,
    } as Profile
    expect(profileChips(profile).map((chip) => chip.label)).toEqual([
      '4 personas', 'Chicos de 6 y 9', 'Sáb 19/12 · tarde-noche', 'Con auto', 'Hasta $20.000', 'Desde Paraná',
    ])
  })

  it('lets the user correct an assumed city (D-23)', () => {
    const chips = profileChips({ origin_city: 'parana', origin_city_assumed: true } as Profile)
    expect(chips).toEqual([{ label: 'Desde Paraná · cambiar', changeOrigin: true }])
  })

  it('counts kids without ages and skips what is unknown', () => {
    const chips = profileChips({ adults: 1, kids: 1, kids_ages: [], origin_city_assumed: false })
    expect(chips.map((chip) => chip.label)).toEqual(['2 personas', '1 chico'])
    expect(profileChips({} as Profile)).toEqual([])
  })
})

describe('whenLabel', () => {
  it('joins the day and time of day that are known', () => {
    expect(whenLabel({ day: '2026-12-19', time_slot: 'tarde' })).toBe('Sáb 19/12 · tarde')
    expect(whenLabel({ day: 'sábado', time_slot: null })).toBe('')
    expect(whenLabel({ day: null, time_slot: 'a la noche' })).toBe('a la noche')
  })
})

describe('dayLabel', () => {
  it('reads only ISO dates', () => {
    expect(dayLabel('2026-12-20')).toBe('Dom 20/12')
    expect(dayLabel('sábado')).toBeNull()
    expect(dayLabel(null)).toBeNull()
  })
})
