import { SPEND_OPTIONS, type TripFormState } from '../../lib/tripForm'
import { Chip } from './Chip'
import { Field, inputClassName } from './Field'

type StepDatesBudgetProps = {
  value: TripFormState
  onChange: (patch: Partial<TripFormState>) => void
}

export function StepDatesBudget({ value, onChange }: StepDatesBudgetProps) {
  return (
    <div className="animate-fade-up space-y-6">
      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold text-ink">Fechas</legend>
        <div className="flex flex-wrap gap-2">
          <Chip
            label="Fechas fijas"
            selected={value.dateMode === 'fixed'}
            onClick={() => onChange({ dateMode: 'fixed' })}
          />
          <Chip
            label="Fechas flexibles"
            selected={value.dateMode === 'flexible'}
            onClick={() => onChange({ dateMode: 'flexible' })}
          />
        </div>
      </fieldset>

      {value.dateMode === 'fixed' ? (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="departureDate" label="Salida">
            <input
              id="departureDate"
              type="date"
              className={inputClassName}
              value={value.departureDate}
              onChange={(event) => onChange({ departureDate: event.target.value })}
            />
          </Field>
          <Field id="returnDate" label="Regreso">
            <input
              id="returnDate"
              type="date"
              className={inputClassName}
              value={value.returnDate}
              onChange={(event) => onChange({ returnDate: event.target.value })}
            />
          </Field>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="windowStart" label="Ventana desde">
            <input
              id="windowStart"
              type="date"
              className={inputClassName}
              value={value.windowStart}
              onChange={(event) => onChange({ windowStart: event.target.value })}
            />
          </Field>
          <Field id="windowEnd" label="Ventana hasta">
            <input
              id="windowEnd"
              type="date"
              className={inputClassName}
              value={value.windowEnd}
              onChange={(event) => onChange({ windowEnd: event.target.value })}
            />
          </Field>
          <Field id="flexibleDurationDays" label="Duración aproximada (días)">
            <input
              id="flexibleDurationDays"
              type="number"
              min={1}
              max={30}
              className={inputClassName}
              value={value.flexibleDurationDays}
              onChange={(event) =>
                onChange({
                  flexibleDurationDays: Number(event.target.value) || 1,
                })
              }
            />
          </Field>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="budget" label="Presupuesto total">
          <input
            id="budget"
            type="number"
            min={1}
            className={inputClassName}
            value={value.budget}
            onChange={(event) =>
              onChange({ budget: Number(event.target.value) || 0 })
            }
          />
        </Field>
        <Field id="currency" label="Moneda" hint="Código ISO 4217.">
          <input
            id="currency"
            className={inputClassName}
            value={value.currency}
            maxLength={3}
            onChange={(event) =>
              onChange({ currency: event.target.value.toUpperCase() })
            }
          />
        </Field>
      </div>

      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold text-ink">Preferencia de gasto</legend>
        <div className="flex flex-wrap gap-2">
          {SPEND_OPTIONS.map((option) => (
            <Chip
              key={option.value}
              label={option.label}
              selected={value.spendPreference === option.value}
              onClick={() => onChange({ spendPreference: option.value })}
            />
          ))}
        </div>
      </fieldset>
    </div>
  )
}
