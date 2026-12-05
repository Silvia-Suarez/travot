import { STYLE_OPTIONS, type TravelStyle, type TripFormState } from '../../lib/tripForm'
import { Chip } from './Chip'

type StepStyleProps = {
  value: TripFormState
  onChange: (patch: Partial<TripFormState>) => void
}

export function StepStyle({ value, onChange }: StepStyleProps) {
  function toggleStyle(style: TravelStyle) {
    if (value.styles.includes(style)) {
      const next = value.styles.filter((item) => item !== style)
      onChange({ styles: next.length ? next : [style] })
      return
    }
    if (value.styles.length >= 2) {
      onChange({ styles: [value.styles[1], style] })
      return
    }
    onChange({ styles: [...value.styles, style] })
  }

  return (
    <div className="animate-fade-up space-y-6">
      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold text-ink">
          Estilo de viaje
          <span className="ml-2 font-normal text-ink-muted">(máx. 2)</span>
        </legend>
        <div className="flex flex-wrap gap-2">
          {STYLE_OPTIONS.map((option) => (
            <Chip
              key={option.value}
              label={option.label}
              selected={value.styles.includes(option.value)}
              onClick={() => toggleStyle(option.value)}
            />
          ))}
        </div>
      </fieldset>

      <label className="flex cursor-pointer items-start gap-3 rounded-2xl border border-line bg-paper-raised p-4 shadow-soft">
        <input
          type="checkbox"
          className="mt-1 size-4 accent-accent"
          checked={value.suggestExtras}
          onChange={(event) => onChange({ suggestExtras: event.target.checked })}
        />
        <span>
          <span className="block text-sm font-semibold text-ink">
            Sugerencias fuera de presupuesto
          </span>
          <span className="mt-1 block text-sm text-ink-muted">
            Incluye 3–5 extras opcionales que puedes agregar después.
          </span>
        </span>
      </label>

      <section
        aria-label="Resumen"
        className="rounded-2xl border border-line bg-accent-soft/40 p-4 text-sm leading-relaxed text-ink"
      >
        <h3 className="font-display text-base font-bold">Resumen</h3>
        <ul className="mt-3 space-y-1.5 text-ink-muted">
          <li>
            <span className="font-medium text-ink">Origen:</span>{' '}
            {value.origin || '—'}
          </li>
          <li>
            <span className="font-medium text-ink">Destino:</span>{' '}
            {value.destinationMode === 'fixed'
              ? value.destinations || '—'
              : value.placeTypes.join(', ') || '—'}
          </li>
          <li>
            <span className="font-medium text-ink">Viajeros:</span> {value.people}
          </li>
          <li>
            <span className="font-medium text-ink">Presupuesto:</span>{' '}
            {value.budget.toLocaleString('es-CO')} {value.currency} ·{' '}
            {value.spendPreference}
          </li>
          <li>
            <span className="font-medium text-ink">Estilos:</span>{' '}
            {value.styles.join(', ')}
          </li>
        </ul>
      </section>
    </div>
  )
}
