import { formatDate, formatMoney } from '../../lib/format'
import type { TripPlan } from '../../lib/schemas'
import { BudgetBar } from './BudgetBar'
import { DayTimeline } from './DayTimeline'
import { FlightCard } from './FlightCard'
import { LodgingCard } from './LodgingCard'

type TripResultProps = {
  plan: TripPlan
}

export function TripResult({ plan }: TripResultProps) {
  return (
    <div className="animate-fade-up space-y-6">
      <header className="space-y-2">
        <p className="text-xs font-semibold tracking-[0.14em] text-accent-deep uppercase">
          Tu itinerario
        </p>
        <h1 className="text-3xl font-extrabold sm:text-4xl">
          {plan.destination.city}, {plan.destination.country}
        </h1>
        <p className="text-ink-muted">
          {formatDate(plan.start_date)} – {formatDate(plan.end_date)} ·{' '}
          {plan.travelers} {plan.travelers === 1 ? 'persona' : 'personas'}
          {plan.weather_summary ? ` · ${plan.weather_summary}` : ''}
        </p>
      </header>

      {plan.warnings.length > 0 ? (
        <ul className="space-y-2 rounded-2xl border border-warm bg-warm/70 p-4 text-sm text-ink">
          {plan.warnings.map((warning) => (
            <li key={`${warning.kind}-${warning.message}`}>
              <span className="font-semibold capitalize">{warning.kind}:</span>{' '}
              {warning.message}
            </li>
          ))}
        </ul>
      ) : null}

      <BudgetBar budget={plan.budget} />

      <section className="grid gap-4 lg:grid-cols-2">
        <FlightCard
          title="Vuelo de ida"
          flight={plan.flights.outbound}
          searchUrl={plan.flights.search_url}
        />
        <FlightCard
          title="Vuelo de regreso"
          flight={plan.flights.inbound}
          searchUrl={plan.flights.search_url}
        />
      </section>

      <LodgingCard lodging={plan.lodging} />

      <DayTimeline plan={plan} />

      {plan.extras.length > 0 ? (
        <section className="space-y-3">
          <h2 className="font-display text-lg font-bold">Fuera de presupuesto</h2>
          <ul className="grid gap-3 sm:grid-cols-2">
            {plan.extras.map((extra) => (
              <li
                key={extra.id}
                className="rounded-2xl border border-line bg-paper-raised p-4 shadow-soft"
              >
                <h3 className="font-semibold text-ink">{extra.name}</h3>
                <p className="mt-1 text-sm text-ink-muted">{extra.why}</p>
                <p className="mt-2 text-sm font-medium text-accent-deep">
                  {formatMoney(extra.cost_estimate, plan.currency)}
                  {extra.suggested_day != null
                    ? ` · día ${extra.suggested_day}`
                    : ''}
                </p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  )
}
