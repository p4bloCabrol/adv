import type { Plan } from '../api/client'
import { embedUrl } from '../lib/maps'

const KEY = import.meta.env.VITE_GOOGLE_MAPS_EMBED_KEY

/** One Google map per plan (D-26): the route between its steps. */
export function MapView({ plans }: { plans: Plan[] }) {
  if (!KEY) {
    return <p className="notice">El mapa necesita la clave de Google Maps Embed.</p>
  }
  return (
    <div className="maps">
      {plans.map((plan, index) => {
        const url = embedUrl(plan, KEY)
        return (
          <section key={index} className="map-card">
            <h2>
              <span className="rank">{index + 1}</span> {plan.title}
            </h2>
            {url ? (
              <iframe
                title={`Mapa del plan ${index + 1}`}
                src={url}
                loading="lazy"
                referrerPolicy="strict-origin-when-cross-origin"
                allowFullScreen
              />
            ) : (
              <p className="notice">Este plan no tiene un lugar para mostrar en el mapa.</p>
            )}
          </section>
        )
      })}
    </div>
  )
}
