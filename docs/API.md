# Contrato HTTP / SSE

Base: `/api`. Errores: `{"error": {"code": "<snake_case>", "message": "<texto en español>"}}` con el status HTTP adecuado. 429 si se excede el rate limit.

| Método y ruta | Cuerpo | Respuesta |
|---|---|---|
| `POST /api/trips` | `TripRequest` | `201 {"trip_id": "uuid"}` — guarda `status=pending`; no ejecuta nada aún |
| `GET /api/trips/{trip_id}/stream` | — | SSE. Si `pending`, arranca el grafo; si `awaiting_destination`, re-emite `choose_destination`; si `destination_chosen`, reanuda; si `done`, emite `result` y `done` |
| `POST /api/trips/{trip_id}/destination` | `{"option_id": "str"}` | `202`; el cliente reabre el stream |
| `POST /api/trips/{trip_id}/messages` | `{"message": "str"}` | SSE (mismos eventos; termina en `result` + `done`) |
| `POST /api/trips/{trip_id}/extras/{extra_id}/add` | — | SSE (mismos eventos que `messages`; termina en `result` + `done`) |
| `POST /api/trips/{trip_id}/share` | — | `200 {"share_id": "str", "url": "/t/{share_id}"}` (idempotente) |
| `GET /api/shared/{share_id}` | — | `200 TripPlan` (solo lectura) / 404 |
| `GET /api/geocode?q=` | — | `200 [Place]` (máx. 5, caché 30 d) |
| `GET /api/health` | — | `200 {"status": "ok"}` |

## Eventos SSE
Cada evento: `event: <tipo>` + `data: <json>`.

| `event` | `data` |
|---|---|
| `progress` | `{"step": "airports|flights|lodging|context|budget|itinerary|destinations|refine", "message": "Buscando vuelos…", "status": "started|done|failed"}` |
| `choose_destination` | `{"options": [DestinationOption]}` (2–3) |
| `warning` | `{"message": "str"}` |
| `result` | `TripPlan` |
| `error` | `{"code": "str", "message": "str en español"}` |
| `done` | `{}` |

Ejemplos de payloads (generados desde los schemas Pydantic con `cd backend && uv run python -m scripts.export_fixtures`):
- `docs/fixtures/trip_request.example.json` y `trip_request_by_type.example.json` (cuerpo de `POST /api/trips`)
- `docs/fixtures/trip_plan.example.json` (`TripPlan`)
- `docs/fixtures/destination_options.example.json` (`[DestinationOption]`)
- `docs/fixtures/sse_events.example.json` (lista ordenada de `{event, data}`)
- JSON Schemas: `docs/fixtures/schemas/{TripRequest,TripPlan,DestinationOption}.schema.json`

Notas: en el evento `result`, `data` es el `TripPlan` directamente. Los valores de enums son ASCII (`montana`, `historico`).
