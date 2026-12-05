import tripPlanFixture from '../fixtures/trip_plan.example.json'
import destinationOptionsFixture from '../fixtures/destination_options.example.json'
import {
  cityRefSchema,
  streamEventSchema,
  tripPlanSchema,
  type CityRef,
  type DestinationOption,
  type StreamEvent,
  type TripPlan,
  type TripRequest,
} from './schemas'

// Checkpoint: real API by default. Opt into fixtures with VITE_USE_MOCKS=true.
const useMocks = import.meta.env.VITE_USE_MOCKS === 'true'

export type ApiError = {
  code: string
  message: string
}

async function parseError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as { error?: ApiError }
    if (body.error) return body.error
  } catch {
    /* ignore */
  }
  return {
    code: 'http_error',
    message: `Error HTTP ${response.status}`,
  }
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

const MOCK_CITIES: CityRef[] = [
  cityRefSchema.parse({
    name: 'Bogotá',
    country: 'Colombia',
    country_code: 'CO',
    admin1: 'Bogotá D.C.',
    lat: 4.711,
    lon: -74.0721,
    timezone: 'America/Bogota',
  }),
  cityRefSchema.parse({
    name: 'Cartagena',
    country: 'Colombia',
    country_code: 'CO',
    admin1: 'Bolívar',
    lat: 10.391,
    lon: -75.4794,
    timezone: 'America/Bogota',
  }),
  cityRefSchema.parse({
    name: 'Medellín',
    country: 'Colombia',
    country_code: 'CO',
    admin1: 'Antioquia',
    lat: 6.2476,
    lon: -75.5658,
    timezone: 'America/Bogota',
  }),
  cityRefSchema.parse({
    name: 'Santa Marta',
    country: 'Colombia',
    country_code: 'CO',
    admin1: 'Magdalena',
    lat: 11.2408,
    lon: -74.199,
    timezone: 'America/Bogota',
  }),
]

async function mockGeocode(query: string): Promise<CityRef[]> {
  await delay(180)
  const q = query.trim().toLowerCase()
  if (!q) return []
  return MOCK_CITIES.filter((city) => city.name.toLowerCase().includes(q)).slice(
    0,
    5,
  )
}

async function mockCreateTrip(): Promise<{ trip_id: string }> {
  await delay(250)
  return { trip_id: crypto.randomUUID() }
}

async function* mockStreamTrip(): AsyncGenerator<StreamEvent, void, unknown> {
  const steps: StreamEvent[] = [
    {
      type: 'progress',
      step: 'airports',
      message: 'Resolviendo aeropuertos…',
      status: 'started',
    },
    {
      type: 'progress',
      step: 'airports',
      message: 'Aeropuertos listos',
      status: 'done',
    },
    {
      type: 'progress',
      step: 'flights',
      message: 'Buscando vuelos…',
      status: 'started',
    },
    {
      type: 'progress',
      step: 'flights',
      message: 'Vuelos encontrados',
      status: 'done',
    },
    {
      type: 'progress',
      step: 'lodging',
      message: 'Buscando hospedaje…',
      status: 'started',
    },
    {
      type: 'progress',
      step: 'lodging',
      message: 'Hospedaje encontrado',
      status: 'done',
    },
    {
      type: 'progress',
      step: 'budget',
      message: 'Ajustando presupuesto…',
      status: 'started',
    },
    {
      type: 'progress',
      step: 'budget',
      message: 'Presupuesto listo',
      status: 'done',
    },
    {
      type: 'progress',
      step: 'itinerary',
      message: 'Armando itinerario…',
      status: 'started',
    },
    {
      type: 'warning',
      message: 'Los precios de comidas y actividades son estimaciones.',
    },
    {
      type: 'progress',
      step: 'itinerary',
      message: 'Itinerario listo',
      status: 'done',
    },
    {
      type: 'result',
      plan: tripPlanSchema.parse(tripPlanFixture),
    },
    { type: 'done' },
  ]

  for (const event of steps) {
    await delay(350)
    yield event
  }
}

export async function geocodeCities(query: string): Promise<CityRef[]> {
  if (useMocks) return mockGeocode(query)

  const response = await fetch(`/api/geocode?q=${encodeURIComponent(query)}`)
  if (!response.ok) throw await parseError(response)
  const data: unknown = await response.json()
  return zArrayCity(data)
}

function zArrayCity(data: unknown): CityRef[] {
  if (!Array.isArray(data)) return []
  return data
    .map((item) => cityRefSchema.safeParse(item))
    .filter((result) => result.success)
    .map((result) => result.data)
    .slice(0, 5)
}

export async function createTrip(
  request: TripRequest,
): Promise<{ trip_id: string }> {
  if (useMocks) {
    void request
    return mockCreateTrip()
  }

  const response = await fetch('/api/trips', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  if (!response.ok) throw await parseError(response)
  return (await response.json()) as { trip_id: string }
}

export async function chooseDestination(
  tripId: string,
  optionId: string,
): Promise<void> {
  if (useMocks) {
    await delay(200)
    return
  }
  const response = await fetch(`/api/trips/${tripId}/destination`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ option_id: optionId }),
  })
  if (!response.ok) throw await parseError(response)
}

export async function getSharedTrip(shareId: string): Promise<TripPlan> {
  if (useMocks) {
    await delay(200)
    return tripPlanSchema.parse({
      ...tripPlanFixture,
      trip_id: shareId,
    })
  }
  const response = await fetch(`/api/shared/${shareId}`)
  if (!response.ok) throw await parseError(response)
  return tripPlanSchema.parse(await response.json())
}

function parseSsePayload(eventName: string, raw: string): StreamEvent | null {
  try {
    const data: unknown = JSON.parse(raw)
    if (eventName === 'result') {
      return streamEventSchema.parse({ type: 'result', plan: data })
    }
    if (eventName === 'done') {
      return { type: 'done' }
    }
    return streamEventSchema.parse({ type: eventName, ...(data as object) })
  } catch {
    return null
  }
}

/** Real EventSource stream for GET /api/trips/:id/stream */
export function streamTripEvents(
  tripId: string,
  handlers: {
    onEvent: (event: StreamEvent) => void
    onError: (error: ApiError) => void
  },
): () => void {
  if (useMocks) {
    let cancelled = false
    ;(async () => {
      try {
        for await (const event of mockStreamTrip()) {
          if (cancelled) return
          handlers.onEvent(event)
          if (event.type === 'done' || event.type === 'error') return
        }
      } catch {
        if (!cancelled) {
          handlers.onError({
            code: 'mock_stream_error',
            message: 'No se pudo simular el stream.',
          })
        }
      }
    })()
    return () => {
      cancelled = true
    }
  }

  const source = new EventSource(`/api/trips/${tripId}/stream`)
  const names = [
    'progress',
    'choose_destination',
    'warning',
    'result',
    'error',
    'done',
  ] as const

  for (const name of names) {
    source.addEventListener(name, (message) => {
      const parsed = parseSsePayload(name, (message as MessageEvent).data)
      if (parsed) handlers.onEvent(parsed)
      if (parsed?.type === 'done' || parsed?.type === 'error') source.close()
    })
  }

  source.onerror = () => {
    handlers.onError({
      code: 'sse_error',
      message: 'Se perdió la conexión con el servidor.',
    })
    source.close()
  }

  return () => source.close()
}

export function mockDestinationOptions(): DestinationOption[] {
  return destinationOptionsFixture as DestinationOption[]
}

export function isMockMode(): boolean {
  return useMocks
}
