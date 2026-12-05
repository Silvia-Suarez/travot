import { useState } from 'react'
import { formatDate, formatMoney } from '../../lib/format'
import type { DayPlan, TripPlan } from '../../lib/schemas'

const KIND_LABEL: Record<string, string> = {
  meal: 'Comida',
  activity: 'Actividad',
  transfer: 'Traslado',
  rest: 'Descanso',
  free: 'Libre',
  flight: 'Vuelo',
  lodging: 'Hospedaje',
}

type DayTimelineProps = {
  plan: TripPlan
}

export function DayTimeline({ plan }: DayTimelineProps) {
  const [active, setActive] = useState(plan.days[0]?.day_number ?? 1)
  const day: DayPlan | undefined = plan.days.find((item) => item.day_number === active)

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="font-display text-lg font-bold">Itinerario</h2>
        <div
          role="tablist"
          aria-label="Días del viaje"
          className="flex flex-wrap gap-2"
        >
          {plan.days.map((item) => {
            const selected = item.day_number === active
            return (
              <button
                key={item.day_number}
                type="button"
                role="tab"
                aria-selected={selected}
                className={[
                  'rounded-full border px-3 py-1.5 text-sm font-medium transition',
                  selected
                    ? 'border-accent bg-accent text-white'
                    : 'border-line bg-paper-raised text-ink hover:bg-accent-soft',
                ].join(' ')}
                onClick={() => setActive(item.day_number)}
              >
                Día {item.day_number}
              </button>
            )
          })}
        </div>
      </div>

      {day ? (
        <article className="animate-fade-up rounded-2xl border border-line bg-paper-raised p-4 shadow-soft sm:p-5">
          <header className="mb-4">
            <h3 className="font-display text-xl font-bold">{day.title}</h3>
            <p className="text-sm text-ink-muted">{formatDate(day.date)}</p>
          </header>
          <ol className="space-y-3">
            {day.blocks.map((block, index) => (
              <li
                key={`${day.day_number}-${block.start}-${index}`}
                className="grid gap-1 border-l-2 border-accent/40 pl-4 sm:grid-cols-[5.5rem_1fr] sm:gap-4"
              >
                <p className="text-sm font-semibold text-accent-deep">
                  {block.start}–{block.end}
                </p>
                <div>
                  <p className="font-medium text-ink">
                    <span className="mr-2 text-xs font-semibold tracking-wide text-ink-muted uppercase">
                      {KIND_LABEL[block.kind] ?? block.kind}
                    </span>
                    {block.title}
                  </p>
                  <p className="text-sm text-ink-muted">
                    {[block.area, formatMoney(block.cost_estimate, plan.currency)]
                      .filter(Boolean)
                      .join(' · ')}
                    {block.cost_is_estimate ? ' (estimado)' : ''}
                  </p>
                  {block.note ? (
                    <p className="mt-1 text-sm text-ink-muted">{block.note}</p>
                  ) : null}
                  {block.warnings.length > 0 ? (
                    <ul className="mt-1 space-y-0.5 text-sm text-danger">
                      {block.warnings.map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              </li>
            ))}
          </ol>
        </article>
      ) : null}
    </section>
  )
}
