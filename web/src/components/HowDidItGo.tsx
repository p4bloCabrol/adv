import { useState } from 'react'
import type { Aspect, Feeling, HistoryEntry, ResultRequest } from '../api/client'
import { dayLabel } from '../lib/format'
import { ASPECTS, FEELINGS, parseSpend, RESULTS, type Result } from '../lib/outings'
import { Choices } from './Choices'
import { ErrorNotice } from './ErrorNotice'
import { ScreenTitle } from './ScreenTitle'

/**
 * "¿Cómo les fue?" (docs/design/como-les-fue.png, D-28): the overall result, a map of how
 * each aspect went, and the actual spend. The agent reads it before the next recommendation.
 */
export function HowDidItGo({
  outing,
  onSave,
  onBack,
}: {
  outing: HistoryEntry
  onSave: (result: ResultRequest) => Promise<void>
  onBack: () => void
}) {
  const [result, setResult] = useState<Result | null>(null)
  const [aspects, setAspects] = useState<Partial<Record<Aspect, Feeling>>>({})
  const [spend, setSpend] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const pesos = parseSpend(spend)

  function rate(aspect: Aspect, feeling: Feeling | null) {
    setAspects((current) => {
      const next = { ...current }
      if (feeling === null) delete next[aspect]
      else next[aspect] = feeling
      return next
    })
  }

  async function save() {
    if (!result || pesos === undefined || saving) return
    setSaving(true)
    setError(null)
    try {
      await onSave({ result, aspects, spend_per_person_ars: pesos })
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'No pude guardarlo. Probá de nuevo.')
      setSaving(false)
    }
  }

  return (
    <main className="how-did-it-go">
      <ScreenTitle context={[dayLabel(outing.day), outing.title]} title="¿Cómo les fue?" focus />

      <Choices
        label="Resultado"
        className="results"
        value={result}
        onChange={setResult}
        options={RESULTS.map((option) => ({
          value: option.value,
          className: `result result-${option.value}`,
          content: (
            <>
              <span className="result-dot" aria-hidden="true" />
              {option.label}
            </>
          ),
        }))}
      />

      <h3 className="section-title">¿Cómo estuvo cada cosa?</h3>
      <ul className="aspects">
        {ASPECTS.map((aspect) => (
          <li key={aspect.value} className="aspect">
            <span>{aspect.label}</span>
            <Choices
              label={aspect.label}
              className="feelings"
              clearable // tapping the chosen face again leaves the aspect blank
              value={aspects[aspect.value] ?? null}
              onChange={(feeling) => rate(aspect.value, feeling)}
              options={FEELINGS.map((feeling) => ({
                value: feeling.value,
                content: feeling.face,
                label: `${aspect.label}: ${feeling.label}`,
                title: feeling.label,
                className: `feeling feeling-${feeling.value}`,
              }))}
            />
          </li>
        ))}
      </ul>

      <label className="section-title" htmlFor="spend">
        Gasto real por persona
      </label>
      <div className="spend">
        <span aria-hidden="true">$</span>
        <input
          id="spend"
          inputMode="numeric"
          autoComplete="off"
          value={spend}
          onChange={(event) => setSpend(event.target.value)}
          aria-invalid={pesos === undefined}
          aria-describedby={pesos === undefined ? 'spend-hint' : undefined}
        />
      </div>
      {pesos === undefined && <ErrorNotice id="spend-hint">Escribí solo el monto, en pesos.</ErrorNotice>}

      <p className="muted">Con esto ajusto las próximas recomendaciones para tu grupo.</p>
      {error && <ErrorNotice>{error}</ErrorNotice>}
      <div className="how-actions">
        <button type="button" className="secondary" onClick={onBack} disabled={saving}>
          Volver
        </button>
        <button
          type="button"
          className="primary"
          onClick={save}
          disabled={!result || pesos === undefined || saving}
        >
          {saving ? 'Guardando…' : 'Guardar'}
        </button>
      </div>
    </main>
  )
}
