import type { CityRef } from './schemas'

/** Local wizard state. Payload validation uses zod TripRequest. */

export type DestinationMode = 'fixed' | 'type'
export type DateMode = 'fixed' | 'flexible'
export type SpendPreference = 'economico' | 'balanceado' | 'premium'
export type LodgingType =
  | 'all_inclusive'
  | 'hotel'
  | 'hostal'
  | 'alquiler_vacacional'
export type TravelStyle = 'tranquilo' | 'aventurero' | 'turista' | 'historico'
export type PlaceType =
  | 'playa'
  | 'montana'
  | 'ciudad'
  | 'naturaleza'
  | 'nieve'
  | 'pueblo'
  | 'historico'

export type TripFormState = {
  origin: string
  originCity: CityRef | null
  currency: string
  budget: number
  spendPreference: SpendPreference
  dateMode: DateMode
  departureDate: string
  returnDate: string
  windowStart: string
  windowEnd: string
  flexibleDurationDays: number
  destinationMode: DestinationMode
  destinations: string
  destinationCities: CityRef[]
  placeTypes: PlaceType[]
  placeScope: 'nacional' | 'internacional' | 'continente' | ''
  people: number
  lodgingTypes: LodgingType[]
  allergens: string
  foodLikes: string
  foodExclusions: string
  mealsPerDay: number
  mealDurationMin: 15 | 30 | 45 | 60 | 90
  styles: TravelStyle[]
  suggestExtras: boolean
}

export const initialTripForm: TripFormState = {
  origin: '',
  originCity: null,
  currency: 'COP',
  budget: 3_000_000,
  spendPreference: 'balanceado',
  dateMode: 'fixed',
  departureDate: '',
  returnDate: '',
  windowStart: '',
  windowEnd: '',
  flexibleDurationDays: 5,
  destinationMode: 'fixed',
  destinations: '',
  destinationCities: [],
  placeTypes: [],
  placeScope: '',
  people: 2,
  lodgingTypes: ['hotel'],
  allergens: '',
  foodLikes: '',
  foodExclusions: '',
  mealsPerDay: 3,
  mealDurationMin: 60,
  styles: ['turista'],
  suggestExtras: false,
}

export const PLACE_TYPE_OPTIONS: { value: PlaceType; label: string }[] = [
  { value: 'playa', label: 'Playa' },
  { value: 'montana', label: 'Montaña' },
  { value: 'ciudad', label: 'Ciudad' },
  { value: 'naturaleza', label: 'Naturaleza' },
  { value: 'nieve', label: 'Nieve' },
  { value: 'pueblo', label: 'Pueblo' },
  { value: 'historico', label: 'Histórico' },
]

export const LODGING_OPTIONS: { value: LodgingType; label: string }[] = [
  { value: 'hotel', label: 'Hotel' },
  { value: 'hostal', label: 'Hostal' },
  { value: 'alquiler_vacacional', label: 'Alquiler vacacional' },
  { value: 'all_inclusive', label: 'Todo incluido' },
]

export const STYLE_OPTIONS: { value: TravelStyle; label: string }[] = [
  { value: 'tranquilo', label: 'Tranquilo' },
  { value: 'aventurero', label: 'Aventurero' },
  { value: 'turista', label: 'Turista' },
  { value: 'historico', label: 'Histórico' },
]

export const SPEND_OPTIONS: { value: SpendPreference; label: string }[] = [
  { value: 'economico', label: 'Económico' },
  { value: 'balanceado', label: 'Balanceado' },
  { value: 'premium', label: 'Premium' },
]

export const MEAL_DURATION_OPTIONS = [15, 30, 45, 60, 90] as const

export const WIZARD_STEPS = [
  { id: 1, title: 'Viaje', blurb: 'Origen, destino y viajeros' },
  { id: 2, title: 'Fechas y presupuesto', blurb: 'Cuándo y cuánto' },
  { id: 3, title: 'Hospedaje y comida', blurb: 'Dónde dormir y qué comer' },
  { id: 4, title: 'Estilo', blurb: 'Ritmo y toques finales' },
] as const
