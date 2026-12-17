import type { Plan, Profile } from '../api/client'
import { planSummary, riskLabel, tunnelNotice } from '../lib/format'
import { ShareButton } from './ShareButton'
import { Steps } from './Steps'

export function PlanCard({
  plan,
  rank,
  profile,
  chosen,
  busy,
  onChoose,
  onChange,
}: {
  plan: Plan
  rank: number
  profile: Profile
  chosen: boolean
  busy: boolean
  onChoose: () => void
  onChange: () => void
}) {
  const tunnel = tunnelNotice(plan, profile.origin_city)
  return (
    <article className="plan">
      <header className="plan-head">
        <span className="rank">{rank}</span>
        <div className="plan-title">
          <h2>{plan.title}</h2>
          <p className="muted">{planSummary(plan)}</p>
        </div>
        <span className={`risk risk-${plan.risk}`}>{riskLabel(plan.risk)}</span>
      </header>

      <Steps steps={plan.steps} />

      {tunnel && <p className="tunnel">{tunnel}</p>}

      {(plan.signals_for.length > 0 || plan.signals_against.length > 0) && (
        <ul className="signals">
          {plan.signals_for.map((signal, index) => (
            <li key={`for-${index}`} className="signal signal-for">
              ✓ {signal}
            </li>
          ))}
          {plan.signals_against.map((signal, index) => (
            <li key={`against-${index}`} className="signal signal-against">
              ! {signal}
            </li>
          ))}
        </ul>
      )}

      <p className="explanation">{plan.explanation}</p>

      <div className="plan-actions">
        <button type="button" className="primary" onClick={onChoose} disabled={busy || chosen}>
          {chosen ? '¡Vamos! Plan guardado' : 'Vamos con este plan'}
        </button>
        <button type="button" className="secondary" onClick={onChange}>
          Cambiar algo
        </button>
        <ShareButton plan={plan} profile={profile} className="tertiary" />
      </div>
    </article>
  )
}
