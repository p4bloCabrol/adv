import type { Plan, Profile } from '../api/client'
import { planSummary, whenLabel } from '../lib/format'
import { Bubble } from './Bubble'
import { ScreenTitle } from './ScreenTitle'
import { PlanSteps } from './PlanSteps'

/** "Vamos con este plan" was saved: the chosen plan, on its own screen. */
export function Confirmation({
  plan,
  profile,
  onBack,
}: {
  plan: Plan
  profile: Profile
  onBack: () => void
}) {
  return (
    <main className="confirmation">
      <ScreenTitle context={['Plan elegido', whenLabel(profile)]} title={plan.title} />
      <p className="muted">{planSummary(plan)}</p>
      <section className="plan">
        <PlanSteps plan={plan} origin={profile.origin_city} />
      </section>
      <Bubble>
        ¡Listo, quedó guardado! Después de la salida te pregunto cómo les fue, así ajusto las
        próximas recomendaciones para tu grupo.
      </Bubble>
      <button type="button" className="primary" onClick={onBack}>
        Volver al chat
      </button>
    </main>
  )
}
