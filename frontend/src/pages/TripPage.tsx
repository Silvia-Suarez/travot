import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { streamTripEvents } from '../lib/api'
import type { ProgressEvent, TripPlan } from '../lib/schemas'
import { GeneratingView } from '../components/result/GeneratingView'
import { TripResult } from '../components/result/TripResult'

function TripStream({ tripId }: { tripId: string }) {
  const [steps, setSteps] = useState<ProgressEvent[]>([])
  const [warnings, setWarnings] = useState<string[]>([])
  const [plan, setPlan] = useState<TripPlan | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const stop = streamTripEvents(tripId, {
      onEvent: (event) => {
        if (event.type === 'progress') {
          setSteps((current) => [...current, event])
        }
        if (event.type === 'warning') {
          setWarnings((current) => [...current, event.message])
        }
        if (event.type === 'result') {
          setPlan(event.plan)
        }
        if (event.type === 'error') {
          setError(event.message)
        }
      },
      onError: (apiError) => setError(apiError.message),
    })

    return stop
  }, [tripId])

  if (plan) {
    return (
      <div className="space-y-6">
        <TripResult plan={plan} />
        <Link
          to="/"
          className="inline-flex rounded-xl border border-line px-4 py-2.5 text-sm font-semibold text-ink no-underline transition hover:bg-paper"
        >
          Planear otro viaje
        </Link>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <GeneratingView steps={steps} liveWarnings={warnings} error={error} />
      {error ? (
        <Link
          to="/"
          className="inline-flex rounded-xl border border-line px-4 py-2.5 text-sm font-semibold text-ink no-underline transition hover:bg-paper"
        >
          Volver al formulario
        </Link>
      ) : null}
    </div>
  )
}

export function TripPage() {
  const { id } = useParams()
  if (!id) {
    return <p className="text-ink-muted">Falta el identificador del viaje.</p>
  }
  return <TripStream key={id} tripId={id} />
}
