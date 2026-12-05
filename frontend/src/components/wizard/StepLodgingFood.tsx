import {
  LODGING_OPTIONS,
  MEAL_DURATION_OPTIONS,
  type LodgingType,
  type TripFormState,
} from '../../lib/tripForm'
import { Chip } from './Chip'
import { Field, inputClassName } from './Field'

type StepLodgingFoodProps = {
  value: TripFormState
  onChange: (patch: Partial<TripFormState>) => void
}

export function StepLodgingFood({ value, onChange }: StepLodgingFoodProps) {
  function toggleLodging(type: LodgingType) {
    const exists = value.lodgingTypes.includes(type)
    const next = exists
      ? value.lodgingTypes.filter((item) => item !== type)
      : [...value.lodgingTypes, type]
    onChange({ lodgingTypes: next.length ? next : [type] })
  }

  return (
    <div className="animate-fade-up space-y-6">
      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold text-ink">Tipo de hospedaje</legend>
        <div className="flex flex-wrap gap-2">
          {LODGING_OPTIONS.map((option) => (
            <Chip
              key={option.value}
              label={option.label}
              selected={value.lodgingTypes.includes(option.value)}
              onClick={() => toggleLodging(option.value)}
            />
          ))}
        </div>
      </fieldset>

      <Field
        id="allergens"
        label="Alérgenos"
        hint="Separa con comas. Ej. maní, gluten, polen."
      >
        <input
          id="allergens"
          className={inputClassName}
          value={value.allergens}
          onChange={(event) => onChange({ allergens: event.target.value })}
          placeholder="Opcional"
        />
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="foodLikes" label="Gustos de comida" hint="Separa con comas.">
          <input
            id="foodLikes"
            className={inputClassName}
            value={value.foodLikes}
            onChange={(event) => onChange({ foodLikes: event.target.value })}
            placeholder="Ej. local, mar, vegetariana"
          />
        </Field>
        <Field id="foodExclusions" label="Exclusiones" hint="Separa con comas.">
          <input
            id="foodExclusions"
            className={inputClassName}
            value={value.foodExclusions}
            onChange={(event) => onChange({ foodExclusions: event.target.value })}
            placeholder="Ej. picante"
          />
        </Field>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="mealsPerDay" label="Comidas por día">
          <input
            id="mealsPerDay"
            type="number"
            min={1}
            max={6}
            className={inputClassName}
            value={value.mealsPerDay}
            onChange={(event) =>
              onChange({ mealsPerDay: Number(event.target.value) || 1 })
            }
          />
        </Field>
        <Field id="mealDurationMin" label="Duración por comida (min)">
          <select
            id="mealDurationMin"
            className={inputClassName}
            value={value.mealDurationMin}
            onChange={(event) =>
              onChange({
                mealDurationMin: Number(event.target.value) as TripFormState['mealDurationMin'],
              })
            }
          >
            {MEAL_DURATION_OPTIONS.map((mins) => (
              <option key={mins} value={mins}>
                {mins} min
              </option>
            ))}
          </select>
        </Field>
      </div>
    </div>
  )
}
