# Contrato HTTP / SSE (borrador — se fija en la Fase 0)

Base: `/api`. Errores: `{"error": {"code": "<snake_case>", "message": "<texto en español>"}}` con el status HTTP adecuado. 429 si se excede el rate limit.

| Método y ruta | Cuerpo | Respuesta |
|---|---|---|
| `POST /api/trips` | `TripRequest` | `201 {"trip_id": "uuid"}` — guarda `status=pending`; no ejecuta nada aún |
| `GET /api/trips/{trip_id}/stream` | — | SSE. Si `pending`, arranca el grafo; si `awaiting_destination`, re-emite `choose_destination`; si `destination_chosen`, reanuda; si `done`, emite `result` y `done` |
| `POST /api/trips/{trip_id}/destination` | `{"option_id": "str"}` | `202`; el cliente reabre el stream |
| `POST /api/trips/{trip_id}/messages` | `{"message": "str"}` | SSE (mismos eventos; termina en `result` + `done`) |
| `POST /api/trips/{trip_id}/extras/{extra_id}/add` | — | SSE o `200 TripPlan` (decide S3, documentar aquí) |
| `POST /api/trips/{trip_id}/share` | — | `200 {"share_id": "str", "url": "/t/{share_id}"}` (idempotente) |
| `GET /api/shared/{share_id}` | — | `200 TripPlan` (solo lectura) / 404 |
| `GET /api/geocode?q=` | — | `200 [Place]` (máx. 5, caché 30 d) |
| `GET /api/health` | — | `200 {"status": "ok"}` |

## Eventos SSE
Cada evento: `event: <tipo>` + `data: <json>`.

| `event` | `data` |
|---|---|
| `progress` | `{"step": "airports|flights|lodging|context|budget|itinerary|refine", "message": "Buscando vuelos…", "status": "started|done|failed"}` |
| `choose_destination` | `{"options": [DestinationOption]}` (2–3) |
| `warning` | `{"message": "str"}` |
| `result` | `TripPlan` |
| `error` | `{"code": "str", "message": "str en español"}` |
| `done` | `{}` |

Ejemplos de payloads: `docs/fixtures/*.example.json` (generados desde los schemas Pydantic).
