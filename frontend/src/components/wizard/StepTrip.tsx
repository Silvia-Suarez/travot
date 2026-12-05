import {
  PLACE_TYPE_OPTIONS,
  type PlaceType,
  type TripFormState,
} from '../../lib/tripForm'
import { Chip } from './Chip'
import { Field, inputClassName } from './Field'

type StepTripProps = {
  value: TripFormState
  onChange: (patch: Partial<TripFormState>) => void
}

export function StepTrip({ value, onChange }: StepTripProps) {
  function togglePlaceType(type: PlaceType) {
    const next = value.placeTypes.includes(type)
      ? value.placeTypes.filter((item) => item !== type)
      : [...value.placeTypes, type]
    onChange({ placeTypes: next })
  }

  return (
    <div className="animate-fade-up space-y-6">
      <Field id="origin" label="Ciudad de origen" hint="Más adelante habrá autocompletado con Open-Meteo.">
        <input
          id="origin"
          className={inputClassName}
          value={value.origin}
          onChange={(event) => onChange({ origin: event.target.value })}
          placeholder="Ej. Bogotá"
          autoComplete="address-level2"
        />
      </Field>

      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold text-ink">Tipo de destino</legend>
        <div className="flex flex-wrap gap-2">
          <Chip
            label="Lugar fijo"
            selected={value.destinationMode === 'fixed'}
            onClick={() => onChange({ destinationMode: 'fixed' })}
          />
          <Chip
            label="Tipo de lugar"
            selected={value.destinationMode === 'type'}
            onClick={() => onChange({ destinationMode: 'type' })}
          />
        </div>
      </fieldset>

      {value.destinationMode === 'fixed' ? (
        <Field
          id="destinations"
          label="Ciudades de destino"
          hint="Separa varias ciudades con comas."
        >
          <input
            id="destinations"
            className={inputClassName}
            value={value.destinations}
            onChange={(event) => onChange({ destinations: event.target.value })}
            placeholder="Ej. Cartagena, Santa Marta"
          />
        </Field>
      ) : (
        <div className="space-y-4">
          <fieldset className="space-y-3">
            <legend className="text-sm font-semibold text-ink">Qué buscas</legend>
            <div className="flex flex-wrap gap-2">
              {PLACE_TYPE_OPTIONS.map((option) => (
                <Chip
                  key={option.value}
                  label={option.label}
                  selected={value.placeTypes.includes(option.value)}
                  onClick={() => togglePlaceType(option.value)}
                />
              ))}
            </div>
          </fieldset>
          <Field id="placeScope" label="Alcance (opcional)">
            <select
              id="placeScope"
              className={inputClassName}
              value={value.placeScope}
              onChange={(event) =>
                onChange({
                  placeScope: event.target.value as TripFormState['placeScope'],
                })
              }
            >
              <option value="">Sin preferencia</option>
              <option value="nacional">Nacional</option>
              <option value="internacional">Internacional</option>
              <option value="continente">Continente</option>
            </select>
          </Field>
        </div>
      )}

      <Field id="people" label="Número de personas">
        <input
          id="people"
          type="number"
          min={1}
          max={9}
          className={inputClassName}
          value={value.people}
          onChange={(event) =>
            onChange({ people: Number(event.target.value) || 1 })
          }
        />
      </Field>
    </div>
  )
}
