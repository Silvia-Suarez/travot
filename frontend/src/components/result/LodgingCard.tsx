import { useState } from 'react'
import { formatMoney } from '../../lib/format'
import type { LodgingOption } from '../../lib/schemas'

type LodgingCardProps = {
  lodging: {
    main?: LodgingOption | null
    alternatives?: LodgingOption[]
    search_url?: string | null
  }
}

function LodgingDetails({ option }: { option: LodgingOption }) {
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-display text-lg font-bold">{option.name}</h3>
          <p className="text-sm text-ink-muted">
            {option.type}
            {option.area ? ` · ${option.area}` : ''}
            {option.rating != null ? ` · ★ ${option.rating}` : ''}
          </p>
        </div>
        {option.price_total != null ? (
          <p className="text-sm font-semibold text-accent-deep">
            {formatMoney(option.price_total, option.currency)}
            {option.price_per_night != null
              ? ` · ${formatMoney(option.price_per_night, option.currency)}/noche`
              : ''}
          </p>
        ) : null}
      </div>
      <p className="text-sm text-ink-muted">
        Check-in {option.check_in_time} · Check-out {option.check_out_time}
      </p>
      {option.booking_url ? (
        <a
          href={option.booking_url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex rounded-xl bg-accent px-4 py-2 text-sm font-semibold text-white no-underline hover:bg-accent-deep"
        >
          Reservar
        </a>
      ) : null}
    </div>
  )
}

export function LodgingCard({ lodging }: LodgingCardProps) {
  const [open, setOpen] = useState(false)
  const alternatives = lodging.alternatives ?? []

  if (!lodging.main) {
    return (
      <article className="rounded-2xl border border-dashed border-line p-4 text-sm text-ink-muted">
        <h3 className="font-display font-bold text-ink">Hospedaje</h3>
        <p className="mt-2">Sin hospedaje disponible.</p>
        {lodging.search_url ? (
          <a
            href={lodging.search_url}
            target="_blank"
            rel="noreferrer"
            className="mt-3 inline-flex font-semibold"
          >
            Buscar hospedaje
          </a>
        ) : null}
      </article>
    )
  }

  return (
    <article className="rounded-2xl border border-line bg-paper-raised p-4 shadow-soft">
      <LodgingDetails option={lodging.main} />
      {alternatives.length > 0 ? (
        <div className="mt-4 border-t border-line pt-3">
          <button
            type="button"
            className="text-sm font-semibold text-accent-deep"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
          >
            {open ? 'Ocultar alternativas' : `Ver ${alternatives.length} alternativas`}
          </button>
          {open ? (
            <ul className="mt-3 space-y-4">
              {alternatives.map((option) => (
                <li key={option.name} className="rounded-xl bg-paper p-3">
                  <LodgingDetails option={option} />
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </article>
  )
}
