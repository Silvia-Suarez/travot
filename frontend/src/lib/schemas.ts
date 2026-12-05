import { z } from 'zod'

export const cityRefSchema = z.object({
  name: z.string(),
  country: z.string(),
  country_code: z.string(),
  admin1: z.string().nullable().optional().default(null),
  lat: z.number(),
  lon: z.number(),
  timezone: z.string().nullable().optional().default(null),
})

export const placeTypeSchema = z.enum([
  'playa',
  'montana',
  'ciudad',
  'naturaleza',
  'nieve',
  'pueblo',
  'historico',
])

export const spendingSchema = z.enum(['economico', 'balanceado', 'premium'])
export const lodgingTypeSchema = z.enum([
  'all_inclusive',
  'hotel',
  'hostal',
  'alquiler_vacacional',
])
export const travelStyleSchema = z.enum([
  'tranquilo',
  'aventurero',
  'turista',
  'historico',
])

export const fixedDatesSchema = z.object({
  mode: z.literal('fixed'),
  departure_date: z.string(),
  return_date: z.string(),
})

export const flexibleDatesSchema = z.object({
  mode: z.literal('flexible'),
  window_start: z.string(),
  window_end: z.string(),
  duration_days: z.number().int().min(1).max(30),
})

export const datesSchema = z.discriminatedUnion('mode', [
  fixedDatesSchema,
  flexibleDatesSchema,
])

export const fixedDestinationSchema = z.object({
  mode: z.literal('fixed'),
  cities: z.array(cityRefSchema).min(1),
})

export const destinationByTypeSchema = z.object({
  mode: z.literal('type'),
  place_types: z.array(placeTypeSchema).min(1),
  scope: z.enum(['nacional', 'internacional', 'continente']).nullable().optional(),
})

export const destinationSchema = z.discriminatedUnion('mode', [
  fixedDestinationSchema,
  destinationByTypeSchema,
])

export const tripRequestSchema = z.object({
  origin: cityRefSchema,
  currency: z.string().regex(/^[A-Z]{3}$/),
  budget_total: z.number().positive(),
  spending: spendingSchema,
  dates: datesSchema,
  destination: destinationSchema,
  travelers: z.number().int().min(1).max(9),
  lodging_types: z.array(lodgingTypeSchema).min(1),
  allergens: z.array(z.string()).default([]),
  food: z
    .object({
      likes: z.array(z.string()).default([]),
      exclusions: z.array(z.string()).default([]),
    })
    .default({ likes: [], exclusions: [] }),
  meals: z
    .object({
      per_day: z.number().int().min(1).max(6).default(3),
      duration_min: z.union([
        z.literal(15),
        z.literal(30),
        z.literal(45),
        z.literal(60),
        z.literal(90),
      ]).default(60),
    })
    .default({ per_day: 3, duration_min: 60 }),
  travel_styles: z.array(travelStyleSchema).min(1).max(2),
  include_extras: z.boolean().default(false),
})

export const destinationOptionSchema = z.object({
  id: z.string(),
  city: z.string(),
  country: z.string(),
  country_code: z.string(),
  lat: z.number().nullable().optional(),
  lon: z.number().nullable().optional(),
  why: z.string(),
  estimated_cost: z.number(),
  currency: z.string(),
  approx_weather: z.string(),
})

export const airportRefSchema = z.object({
  iata: z.string(),
  name: z.string(),
  city: z.string(),
  distance_km: z.number(),
})

export const flightOptionSchema = z.object({
  airline: z.string(),
  flight_numbers: z.array(z.string()).default([]),
  departure_airport: z.string(),
  arrival_airport: z.string(),
  departure_time: z.string(),
  arrival_time: z.string(),
  duration_minutes: z.number(),
  stops: z.number(),
  price_total: z.number().nullable().optional(),
  currency: z.string(),
  booking_url: z.string().nullable().optional(),
  is_international: z.boolean(),
  source: z.string(),
})

export const lodgingOptionSchema = z.object({
  name: z.string(),
  type: z.string(),
  rating: z.number().nullable().optional(),
  reviews: z.number().nullable().optional(),
  price_per_night: z.number().nullable().optional(),
  price_total: z.number().nullable().optional(),
  currency: z.string(),
  lat: z.number().nullable().optional(),
  lon: z.number().nullable().optional(),
  area: z.string().nullable().optional(),
  check_in_time: z.string().default('15:00'),
  check_out_time: z.string().default('12:00'),
  booking_url: z.string().nullable().optional(),
  thumbnail: z.string().nullable().optional(),
  source: z.string(),
})

export const blockSchema = z.object({
  start: z.string(),
  end: z.string(),
  kind: z.enum(['meal', 'activity', 'transfer', 'rest', 'free', 'flight', 'lodging']),
  title: z.string(),
  area: z.string().nullable().optional(),
  cost_estimate: z.number().default(0),
  cost_is_estimate: z.boolean().default(true),
  note: z.string().nullable().optional(),
  warnings: z.array(z.string()).default([]),
})

export const dayPlanSchema = z.object({
  day_number: z.number().int(),
  date: z.string(),
  title: z.string(),
  blocks: z.array(blockSchema),
})

export const budgetLineSchema = z.object({
  category: z.enum([
    'flights',
    'lodging',
    'food',
    'activities',
    'local_transport',
    'extras',
  ]),
  amount: z.number(),
  is_estimate: z.boolean(),
})

export const budgetSchema = z.object({
  currency: z.string(),
  budget_total: z.number(),
  lines: z.array(budgetLineSchema),
  total: z.number(),
  difference: z.number(),
  over_budget: z.boolean(),
  usage_ratio: z.number(),
})

export const extraSchema = z.object({
  id: z.string(),
  name: z.string(),
  why: z.string(),
  cost_estimate: z.number(),
  suggested_day: z.number().nullable().optional(),
  added: z.boolean().default(false),
})

export const planWarningSchema = z.object({
  kind: z.enum(['allergen', 'estimate', 'quota', 'tool_failure', 'weather', 'other']),
  message: z.string(),
})

export const sourceRecordSchema = z.object({
  field: z.string(),
  tool: z.string(),
  fetched_at: z.string(),
  from_cache: z.boolean(),
})

export const tripPlanSchema = z.object({
  trip_id: z.string().nullable().optional(),
  currency: z.string(),
  travelers: z.number().int(),
  start_date: z.string(),
  end_date: z.string(),
  destination: z.object({
    city: z.string(),
    country: z.string(),
    country_code: z.string(),
    lat: z.number().nullable().optional(),
    lon: z.number().nullable().optional(),
    airports: z.array(airportRefSchema).default([]),
  }),
  flights: z.object({
    outbound: flightOptionSchema.nullable().optional(),
    inbound: flightOptionSchema.nullable().optional(),
    search_url: z.string().nullable().optional(),
  }),
  lodging: z.object({
    main: lodgingOptionSchema.nullable().optional(),
    alternatives: z.array(lodgingOptionSchema).default([]),
    search_url: z.string().nullable().optional(),
  }),
  days: z.array(dayPlanSchema),
  budget: budgetSchema,
  extras: z.array(extraSchema).default([]),
  warnings: z.array(planWarningSchema).default([]),
  sources: z.array(sourceRecordSchema).default([]),
  weather_summary: z.string().nullable().optional(),
  generated_at: z.string(),
})

export const progressEventSchema = z.object({
  type: z.literal('progress'),
  step: z.enum([
    'airports',
    'flights',
    'lodging',
    'context',
    'budget',
    'itinerary',
    'destinations',
    'refine',
  ]),
  message: z.string(),
  status: z.enum(['started', 'done', 'failed']),
})

export const chooseDestinationEventSchema = z.object({
  type: z.literal('choose_destination'),
  options: z.array(destinationOptionSchema),
})

export const warningEventSchema = z.object({
  type: z.literal('warning'),
  message: z.string(),
})

export const resultEventSchema = z.object({
  type: z.literal('result'),
  plan: tripPlanSchema,
})

export const errorEventSchema = z.object({
  type: z.literal('error'),
  code: z.string(),
  message: z.string(),
})

export const doneEventSchema = z.object({
  type: z.literal('done'),
})

export const streamEventSchema = z.discriminatedUnion('type', [
  progressEventSchema,
  chooseDestinationEventSchema,
  warningEventSchema,
  resultEventSchema,
  errorEventSchema,
  doneEventSchema,
])

export type CityRef = z.infer<typeof cityRefSchema>
export type TripRequest = z.infer<typeof tripRequestSchema>
export type TripPlan = z.infer<typeof tripPlanSchema>
export type DestinationOption = z.infer<typeof destinationOptionSchema>
export type StreamEvent = z.infer<typeof streamEventSchema>
export type ProgressEvent = z.infer<typeof progressEventSchema>
export type Budget = z.infer<typeof budgetSchema>
export type FlightOption = z.infer<typeof flightOptionSchema>
export type LodgingOption = z.infer<typeof lodgingOptionSchema>
export type DayPlan = z.infer<typeof dayPlanSchema>
export type Block = z.infer<typeof blockSchema>
