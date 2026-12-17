import { useState } from 'react'
import { ApiError, chooseOuting, type Plan, type Profile, type Recommendation } from '../api/client'
import { MapView } from './MapView'
import { PlanCard } from './PlanCard'
import { ProfileChips } from './ProfileChips'

const NO_PROFILE: Profile = { origin_city_assumed: false }

export function Answer({
  answer,
  sessionId,
  deviceId,
  chosen,
  onPrefill,
  onChosen,
}: {
  answer: Recommendation
  sessionId: string
  deviceId: string
  /** The plan already saved with "Vamos con este plan", kept with the saved chat. */
  chosen: number | null
  onPrefill: (text: string) => void
  onChosen: (index: number, plan: Plan, profile: Profile) => void
}) {
  const [view, setView] = useState<'list' | 'map'>('list')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function choose(index: number) {
    setBusy(true)
    setError(null)
    try {
      await chooseOuting(sessionId, index, deviceId)
      onChosen(index, plans[index], profile)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'No pude guardar el plan.')
    } finally {
      setBusy(false)
    }
  }

  // profile and plans have API defaults, so the generated types mark them optional.
  const plans = answer.plans ?? []
  const profile = answer.profile ?? NO_PROFILE
  const text = answer.kind === 'question' ? (answer.question ?? answer.intro) : answer.intro
  return (
    <div className="answer">
      {answer.kind === 'question' && answer.intro && answer.intro !== text && (
        <p className="bubble bubble-agent">{answer.intro}</p>
      )}
      <p className="bubble bubble-agent">{text}</p>
      {answer.kind === 'plans' && plans.length > 0 && (
        <>
          <ProfileChips
            profile={profile}
            onChangeOrigin={() => onPrefill('Salimos desde ')}
          />
          <div className="toggle" role="tablist" aria-label="Vista">
            <button
              type="button"
              role="tab"
              aria-selected={view === 'list'}
              onClick={() => setView('list')}
            >
              Lista
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={view === 'map'}
              onClick={() => setView('map')}
            >
              Mapa
            </button>
          </div>
          {view === 'list' ? (
            plans.map((plan, index) => (
              <PlanCard
                key={index}
                plan={plan}
                rank={index + 1}
                origin={profile.origin_city}
                chosen={chosen === index}
                busy={busy || (chosen !== null && chosen !== index)}
                onChoose={() => choose(index)}
                onChange={() => onPrefill(`Sobre el plan ${index + 1} (${plan.title}): `)}
              />
            ))
          ) : (
            <MapView plans={plans} />
          )}
          {chosen !== null && (
            <p className="bubble bubble-agent">
              ¡Listo! Guardé el plan {chosen + 1}. Después contame cómo les fue.
            </p>
          )}
          {error && <p className="notice notice-error">{error}</p>}
          <p className="footnote">
            El riesgo sale de reseñas de grupos parecidos al tuyo y de cómo les fue a ustedes en
            salidas anteriores.
          </p>
        </>
      )}
    </div>
  )
}
