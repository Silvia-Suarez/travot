import { formatDateTime, formatMoney } from '../../lib/format'
import type { FlightOption } from '../../lib/schemas'

type FlightCardProps = {
  title: string
  flight: FlightOption | null | undefined
  searchUrl?: string | null
}

export function FlightCard({ title, flight, searchUrl }: FlightCardProps) {
  if (!flight) {
    return (
      <article className="rounded-2xl border border-dashed border-line p-4 text-sm text-ink-muted">
        <h3 className="font-display font-bold text-ink">{title}</h3>
        <p className="mt-2">Sin vuelo disponible.</p>
        {searchUrl ? (
          <a
            href={searchUrl}
            target="_blank"
            rel="noreferrer"
            className="mt-3 inline-flex font-semibold"
          >
            Buscar en Google Flights
          </a>
        ) : null}
      </article>
    )
  }

  return (
    <article className="rounded-2xl border border-line bg-paper-raised p-4 shadow-soft">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-display text-lg font-bold">{title}</h3>
          <p className="mt-1 text-sm text-ink-muted">
            {flight.airline}
            {flight.flight_numbers.length
              ? ` · ${flight.flight_numbers.join(', ')}`
              : ''}
          </p>
        </div>
        {flight.price_total != null ? (
          <p className="text-sm font-semibold text-accent-deep">
            {formatMoney(flight.price_total, flight.currency)}
          </p>
        ) : null}
      </div>
      <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-ink-muted">Salida</dt>
          <dd className="font-medium">
            {flight.departure_airport} · {formatDateTime(flight.departure_time)}
          </dd>
        </div>
        <div>
          <dt className="text-ink-muted">Llegada</dt>
          <dd className="font-medium">
            {flight.arrival_airport} · {formatDateTime(flight.arrival_time)}
          </dd>
        </div>
        <div>
          <dt className="text-ink-muted">Duración</dt>
          <dd className="font-medium">{flight.duration_minutes} min</dd>
        </div>
        <div>
          <dt className="text-ink-muted">Escalas</dt>
          <dd className="font-medium">
            {flight.stops === 0 ? 'Directo' : flight.stops}
          </dd>
        </div>
      </dl>
      {flight.booking_url ? (
        <a
          href={flight.booking_url}
          target="_blank"
          rel="noreferrer"
          className="mt-4 inline-flex rounded-xl bg-accent px-4 py-2 text-sm font-semibold text-white no-underline hover:bg-accent-deep"
        >
          Reservar
        </a>
      ) : null}
    </article>
  )
}
