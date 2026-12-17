import type { Step } from '../api/client'
import { costTag } from '../lib/format'

/** A plan's steps on a timeline: time, name, detail, where, cost (D-23, D-26). */
export function Steps({ steps }: { steps: Step[] }) {
  return (
    <ol className="steps">
      {steps.map((step, index) => {
        const tag = costTag(step)
        return (
          <li key={index} className="step">
            <span className="step-time">{step.time ?? ''}</span>
            <span className="step-dot" aria-hidden="true" />
            <div className="step-body">
              <strong>{step.name}</strong>
              <span className="muted">{step.detail}</span>
              {(step.venue || step.address) && (
                <span className="muted step-where">
                  {[step.venue, step.address].filter(Boolean).join(' · ')}
                </span>
              )}
              {step.place_id && <span className="credit">Google Maps</span>}
            </div>
            {tag && <span className="cost">{tag}</span>}
          </li>
        )
      })}
    </ol>
  )
}
