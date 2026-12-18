import type { Plan, Profile } from '../api/client'
import { dayLabel, planSummary, tunnelNotice } from '../lib/format'
import { Bubble } from './Bubble'
import { ScreenTitle } from './ScreenTitle'
import { Steps } from './Steps'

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
  const tunnel = tunnelNotice(plan, profile.origin_city)
  const day = dayLabel(profile.day)
  return (
    <main className="confirmation">
      <ScreenTitle context={['Plan elegido', day, profile.time_slot]} title={plan.title} />
      <p className="muted">{planSummary(plan)}</p>
      <section className="plan">
        <Steps steps={plan.steps} />
        {tunnel && <p className="tunnel">{tunnel}</p>}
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
