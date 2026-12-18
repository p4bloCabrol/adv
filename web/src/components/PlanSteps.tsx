import type { Plan, Profile } from '../api/client'
import { tunnelNotice } from '../lib/format'
import { Steps } from './Steps'

/** A plan's steps and, when it crosses to the other city, the tunnel notice (D-23). */
export function PlanSteps({ plan, origin }: { plan: Plan; origin: Profile['origin_city'] }) {
  const tunnel = tunnelNotice(plan, origin)
  return (
    <>
      <Steps steps={plan.steps} />
      {tunnel && <p className="tunnel">{tunnel}</p>}
    </>
  )
}
