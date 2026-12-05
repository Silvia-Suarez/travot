import { splitCsv } from './format'
import {
  cityRefSchema,
  tripRequestSchema,
  type CityRef,
  type TripRequest,
} from './schemas'
import type { TripFormState } from './tripForm'

/** Fallback CityRef when autocomplete has not resolved coordinates yet. */
export function provisionalCity(name: string): CityRef {
  return cityRefSchema.parse({
    name: name.trim(),
    country: 'Colombia',
    country_code: 'CO',
    admin1: null,
    lat: 0,
    lon: 0,
    timezone: null,
  })
}

export function buildTripRequest(
  form: TripFormState,
  resolved?: { origin?: CityRef; destinations?: CityRef[] },
): TripRequest {
  const origin = resolved?.origin ?? provisionalCity(form.origin)
  const destinationCities =
    resolved?.destinations ??
    splitCsv(form.destinations).map((name) => provisionalCity(name))

  const dates =
    form.dateMode === 'fixed'
      ? {
          mode: 'fixed' as const,
          departure_date: form.departureDate,
          return_date: form.returnDate,
        }
      : {
          mode: 'flexible' as const,
          window_start: form.windowStart,
          window_end: form.windowEnd,
          duration_days: form.flexibleDurationDays,
        }

  const destination =
    form.destinationMode === 'fixed'
      ? { mode: 'fixed' as const, cities: destinationCities }
      : {
          mode: 'type' as const,
          place_types: form.placeTypes,
          scope: form.placeScope || null,
        }

  return tripRequestSchema.parse({
    origin,
    currency: form.currency,
    budget_total: form.budget,
    spending: form.spendPreference,
    dates,
    destination,
    travelers: form.people,
    lodging_types: form.lodgingTypes,
    allergens: splitCsv(form.allergens),
    food: {
      likes: splitCsv(form.foodLikes),
      exclusions: splitCsv(form.foodExclusions),
    },
    meals: {
      per_day: form.mealsPerDay,
      duration_min: form.mealDurationMin,
    },
    travel_styles: form.styles,
    include_extras: form.suggestExtras,
  })
}
