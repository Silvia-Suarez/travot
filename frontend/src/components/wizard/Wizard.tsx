import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { createTrip, type ApiError } from '../../lib/api'
import { buildTripRequest } from '../../lib/buildTripRequest'
import {
  WIZARD_STEPS,
  initialTripForm,
  type TripFormState,
} from '../../lib/tripForm'
import { ProgressBar } from './ProgressBar'
import { StepDatesBudget } from './StepDatesBudget'
import { StepLodgingFood } from './StepLodgingFood'
import { StepStyle } from './StepStyle'
import { StepTrip } from './StepTrip'

function canContinue(step: number, form: TripFormState): boolean {
  if (step === 1) {
    if (!form.origin.trim()) return false
    if (form.destinationMode === 'fixed') {
      return form.destinationCities.length > 0 || form.destinations.trim().length > 0
    }
    return form.placeTypes.length > 0
  }
  if (step === 2) {
    if (form.budget <= 0 || form.currency.length !== 3) return false
    if (form.dateMode === 'fixed') {
      return Boolean(form.departureDate && form.returnDate)
    }
    return Boolean(form.windowStart && form.windowEnd && form.flexibleDurationDays >= 1)
  }
  if (step === 3) return form.lodgingTypes.length > 0
  return form.styles.length > 0
}

export function Wizard() {
  const navigate = useNavigate()
  const [step, setStep] = useState(1)
  const [form, setForm] = useState<TripFormState>(initialTripForm)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function patch(next: Partial<TripFormState>) {
    setForm((current) => ({ ...current, ...next }))
  }

  const current = WIZARD_STEPS[step - 1]
  const ready = canContinue(step, form)

  async function handleNext() {
    if (!ready || submitting) return
    if (step < WIZARD_STEPS.length) {
      setStep((value) => value + 1)
      return
    }

    setSubmitting(true)
    setError(null)
    try {
      const request = buildTripRequest(form, {
        origin: form.originCity ?? undefined,
        destinations:
          form.destinationCities.length > 0 ? form.destinationCities : undefined,
      })
      const { trip_id } = await createTrip(request)
      sessionStorage.setItem(`travot:trip-form:${trip_id}`, JSON.stringify(form))
      navigate(`/trip/${trip_id}`)
    } catch (err) {
      const apiError = err as ApiError
      setError(apiError.message ?? 'No se pudo crear el viaje.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="rounded-3xl border border-line/80 bg-paper-raised/90 p-5 shadow-soft sm:p-8">
      <ProgressBar step={step} />
      <header className="mb-6 space-y-2">
        <p className="text-xs font-semibold tracking-[0.14em] text-accent-deep uppercase">
          Paso {step} de {WIZARD_STEPS.length}
        </p>
        <h1 className="text-3xl font-extrabold sm:text-4xl">{current.title}</h1>
        <p className="text-ink-muted">{current.blurb}</p>
      </header>

      {step === 1 ? <StepTrip value={form} onChange={patch} /> : null}
      {step === 2 ? <StepDatesBudget value={form} onChange={patch} /> : null}
      {step === 3 ? <StepLodgingFood value={form} onChange={patch} /> : null}
      {step === 4 ? <StepStyle value={form} onChange={patch} /> : null}

      {error ? (
        <p className="mt-4 rounded-xl border border-danger/30 bg-danger/5 p-3 text-sm text-danger">
          {error}
        </p>
      ) : null}

      <div className="mt-8 flex flex-col-reverse gap-3 sm:flex-row sm:justify-between">
        <button
          type="button"
          className="rounded-xl border border-line px-4 py-2.5 text-sm font-semibold text-ink transition hover:bg-paper disabled:opacity-40"
          disabled={step === 1 || submitting}
          onClick={() => setStep((value) => Math.max(1, value - 1))}
        >
          Atrás
        </button>
        <button
          type="button"
          className="rounded-xl bg-accent px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-accent-deep disabled:cursor-not-allowed disabled:opacity-40"
          disabled={!ready || submitting}
          onClick={() => void handleNext()}
        >
          {step === WIZARD_STEPS.length
            ? submitting
              ? 'Creando…'
              : 'Planear viaje'
            : 'Continuar'}
        </button>
      </div>
    </section>
  )
}
