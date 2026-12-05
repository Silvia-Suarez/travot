import { useState } from 'react'
import { CityAutocomplete } from '../CityAutocomplete'
import {
  PLACE_TYPE_OPTIONS,
  type PlaceType,
  type TripFormState,
} from '../../lib/tripForm'
import type { CityRef } from '../../lib/schemas'
import { Chip } from './Chip'
import { Field, inputClassName } from './Field'

type StepTripProps = {
  value: TripFormState
  onChange: (patch: Partial<TripFormState>) => void
}

export function StepTrip({ value, onChange }: StepTripProps) {
  const [destinationQuery, setDestinationQuery] = useState('')

  function togglePlaceType(type: PlaceType) {
    const next = value.placeTypes.includes(type)
      ? value.placeTypes.filter((item) => item !== type)
      : [...value.placeTypes, type]
    onChange({ placeTypes: next })
  }

  function addDestination(city: CityRef) {
    const withoutDup = value.destinationCities.filter(
      (item) => !(item.lat === city.lat && item.lon === city.lon),
    )
    const next = [...withoutDup, city]
    onChange({
      destinationCities: next,
      destinations: next.map((item) => item.name).join(', '),
    })
    setDestinationQuery('')
  }

  function removeDestination(city: CityRef) {
    const next = value.destinationCities.filter(
      (item) => !(item.lat === city.lat && item.lon === city.lon),
    )
    onChange({
      destinationCities: next,
      destinations: next.map((item) => item.name).join(', '),
    })
  }

  return (
    <div className="animate-fade-up space-y-6">
      <CityAutocomplete
        id="origin"
        label="Ciudad de origen"
        hint="Empieza a escribir para ver sugerencias."
        value={value.origin}
        selected={value.originCity}
        placeholder="Ej. Bogotá"
        onQueryChange={(origin) => onChange({ origin, originCity: null })}
        onSelect={(city) => onChange({ origin: city.name, originCity: city })}
      />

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
        <div className="space-y-3">
          <CityAutocomplete
            id="destinations"
            label="Ciudades de destino"
            hint="Puedes agregar más de una ciudad."
            value={destinationQuery}
            placeholder="Ej. Cartagena"
            onQueryChange={setDestinationQuery}
            onSelect={addDestination}
          />
          {value.destinationCities.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {value.destinationCities.map((city) => (
                <button
                  key={`${city.name}-${city.lat}`}
                  type="button"
                  className="rounded-full border border-accent bg-accent-soft px-3 py-1 text-sm font-medium text-accent-deep"
                  onClick={() => removeDestination(city)}
                >
                  {city.name} ×
                </button>
              ))}
            </div>
          ) : null}
        </div>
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
