import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getSharedTrip, type ApiError } from '../lib/api'
import type { TripPlan } from '../lib/schemas'
import { TripResult } from '../components/result/TripResult'

function SharedTripLoader({ shareId }: { shareId: string }) {
  const [plan, setPlan] = useState<TripPlan | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false

    void getSharedTrip(shareId)
      .then((result) => {
        if (!cancelled) setPlan(result)
      })
      .catch((err: ApiError) => {
        if (!cancelled) setError(err.message ?? 'No se encontró el viaje.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [shareId])

  if (loading) {
    return (
      <p className="animate-fade-up text-ink-muted">Cargando viaje compartido…</p>
    )
  }

  if (error || !plan) {
    return (
      <section className="animate-fade-up space-y-4 rounded-3xl border border-line/80 bg-paper-raised/90 p-6 shadow-soft">
        <h1 className="text-3xl font-extrabold">Enlace no disponible</h1>
        <p className="text-ink-muted">{error ?? 'No encontramos este viaje.'}</p>
        <Link
          to="/"
          className="inline-flex rounded-xl border border-line px-4 py-2.5 text-sm font-semibold text-ink no-underline"
        >
          Planear un viaje nuevo
        </Link>
      </section>
    )
  }

  return (
    <div className="space-y-6">
      <TripResult plan={plan} />
      <Link
        to="/"
        className="inline-flex rounded-xl border border-line px-4 py-2.5 text-sm font-semibold text-ink no-underline transition hover:bg-paper"
      >
        Planear un viaje nuevo
      </Link>
    </div>
  )
}

export function SharedTripPage() {
  const { shareId } = useParams()
  if (!shareId) {
    return <p className="text-ink-muted">Falta el enlace compartido.</p>
  }
  return <SharedTripLoader key={shareId} shareId={shareId} />
}
