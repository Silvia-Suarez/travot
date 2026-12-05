# Decisiones

> Formato: `D-<sesión>-<n> · fecha · decisión · motivo`. Cada sesión escribe solo en su sección.

## General (Fase 0 / usuario)
- D-G-1 · 2026-12-05 · Trabajo en 4 sesiones paralelas con git worktrees y gitflow lite (`main`/`develop`/`feature`/`release`/`hotfix`). · Ventana de ~2 h; ver `docs/PLAN.md`.
- D-G-2 · 2026-12-05 · **Sin CI ni revisión obligatoria.** Equipo en varias máquinas: integración vía PR en GitHub con merge commit (`gh pr merge --merge`) tras tests/lint locales verdes; nadie hace push directo a `develop`/`main`. · Pedido del usuario: proceso mínimo y rápido. (El prompt maestro pedía "CI simple" en la fase 1.)
- D-G-8 · 2026-12-05 · La app de Vite que Silvia creó en la raíz se movió a `frontend/` (monorepo). Su commit de Tailwind en `main` se integró a `develop` con detección de renombres. · Estructura del plan.
- D-G-3 · 2026-12-05 · Base de datos en producción: **Supabase** (Session pooler, `sslmode=require`). Local: Postgres en docker-compose. · Elección del usuario. Ojo: el plan gratis pausa proyectos tras ~7 días sin actividad.
- D-G-4 · 2026-12-05 · El ID del modelo DeepSeek se verifica en la sesión S2 antes de implementar; `LLM_MODEL` configurable con default provisional `deepseek-v4-flash`. · Búsqueda preliminar en la doc: `deepseek-chat`/`deepseek-reasoner` deprecados el 2026-07-24 y mapeados a non-thinking/thinking de `deepseek-v4-flash`; thinking se alterna con el parámetro `thinking`. El prompt maestro dice `deepseek-flash` (aparece como alias en algunos ejemplos). Pendiente confirmar.
- D-G-5 · 2026-12-05 · `api_usage` usa columna `period` (`YYYY-MM` y `YYYY-MM-DDTHH`) en vez de `month`. · Permite controlar el límite horario de SerpApi (50/h) con la misma tabla.
- D-G-6 · 2026-12-05 · `TOOLS_MODE=fake|real` y runner stub del grafo. · Permite que API y frontend avancen sin esperar a tools y grafo.
- D-G-7 · 2026-12-05 · Las sesiones no esperan aprobación entre entregables; reportan al mergear. · Prioridad de velocidad del usuario (el prompt maestro pedía visto bueno por fase).
- D-G-9 · 2026-12-05 · Backend fijado en Python 3.12 (`.python-version`, `requires-python >=3.12,<3.13`). · El Python del sistema es 3.15 y las dependencias (langgraph, etc.) no están garantizadas ahí; CLAUDE.md dice 3.11+.
- D-G-10 · 2026-12-05 · Contrato: valores de enums en ASCII (`montana`, `historico`, `economico`); los acentos solo en etiquetas de UI. Campos en inglés, textos al usuario en español. · Evita problemas de serialización/zod.
- D-G-11 · 2026-12-05 · El evento SSE `result` envía el `TripPlan` directamente como `data`; el resto envía el payload sin `type`. `ProgressEvent.step` agrega `destinations`. · Ver `to_sse` en `app/schemas/events.py`.
- D-G-12 · 2026-12-05 · `POST .../extras/{id}/add` responde SSE con los mismos eventos que `messages`. · Un solo manejador de stream en el frontend.
- D-G-13 · 2026-12-05 · `TripRunner` expone métodos async generator; `get_runner()` devuelve un singleton `StubRunner` (estado en memoria) con `RUNNER_MODE=stub`. Fixtures y JSON Schemas se generan con `uv run python -m scripts.export_fixtures` en `docs/fixtures/`. · Los schemas Pydantic son la fuente; el frontend los replica en zod.
- Todas las dependencias solicitadas resolvieron sin problema (ninguna descartada).

## S1 — Tools
- D-S1-1 · 2026-12-05 · Caché también para clima (3 h) y búsqueda web (24 h), además de vuelos/hoteles 6 h, tasas 24 h y geocodificación 30 d. Nunca se cachean resultados vacíos ni fallidos. Si la DB falla, el caché se omite sin romper la búsqueda. · Costo y robustez.
- D-S1-2 · 2026-12-05 · La cuota SerpApi se cuenta **antes** de llamar (un fallo también cuenta) y, si no se puede leer `api_usage`, se asume sin cuota (degrada a enlace). Topes efectivos = floor(límite × `QUOTA_DEGRADE_RATIO`): 225/mes y 45/h. · Conservador con el gasto.
- D-S1-3 · 2026-12-05 · `prefer_direct` no filtra la búsqueda (evita resultados vacíos que forzarían SerpApi); solo ordena los directos primero. Se cachean hasta 20 opciones y se devuelven 5. · Costo.
- D-S1-4 · 2026-12-05 · Doc de SerpApi Google Flights: la respuesta **no** incluye URL de resultados de Google Flights; `booking_request.url` solo sale de `booking_options` (búsqueda extra). Por eso `booking_url` de vuelos = enlace `tfs` de fast-flights o, con SerpApi, el enlace prellenado. fast-flights no entrega números de vuelo (`flight_numbers=[]`). · Regla "nunca inventar enlaces".
- D-S1-5 · 2026-12-05 · Precio de vuelos de fast-flights/SerpApi se trata como total para todos los pasajeros (así lo muestra Google Flights). Hoteles: `total_rate.extracted_lowest` o, si falta, tarifa por noche × noches. · Pendiente confirmar con datos reales con >1 pasajero.
- D-S1-6 · 2026-12-05 · Google Hotels: una sola búsqueda por llamada. Solo `alquiler_vacacional` → `vacation_rentals=true`; `hostal`/`all_inclusive` únicos → se añade "hostal"/"todo incluido" al texto; gasto: económico → `sort_by=3`, balanceado → `rating=8`, premium → `sort_by=8`. Los resultados de búsqueda no traen `hotel_class`. · Costo (máx. 1 búsqueda de hoteles).
- D-S1-7 · 2026-12-05 · Las tools reales usan un pool psycopg propio (perezoso, `DATABASE_URL`) para `api_cache`/`api_usage`, sin depender de `app/db` (S3). · Evita bloqueo entre sesiones.
- D-S1-8 · 2026-12-05 · Clima: pronóstico Open-Meteo solo si el viaje empieza en ≤14 días (fin recortado a hoy+15); si no, `approximate=True` sin llamada de red. · Requisitos §clima.
- D-S1-9 · 2026-12-05 · **Contrato (aditivo):** `FlightOption.booking_token`, `LodgingOption.property_token`, modelo `BookingOption` y protocolo aparte `OnDemandTools` (`flight_booking_options`, `lodging_details`); `Tools` no cambia. Cada consulta cuesta 1 búsqueda SerpApi, pasa por cuota y caché 6 h, y solo debe llamarse tras clic del usuario. Solo los vuelos que vienen de SerpApi tienen `booking_token` (los de fast-flights ya traen enlace de Google Flights). Las rutas HTTP para exponerlo quedan a S3 (`TODO(s3)`). · Requisito "detalles solo bajo demanda".
- D-S1-10 · 2026-12-05 · Búsqueda web: existe la API independiente de DeepSeek (`POST {DEEPSEEK_BASE_URL}/v1/tools/search`, $0.75/1000 ≈ 0,075 ¢ por llamada, solo cobra con resultados). Implementada en `tools/web_search.py` con `DEEPSEEK_API_KEY`, máx. 5 resultados, caché 24 h; sin llave o con error → `degraded`. El límite de 1 por itinerario lo controla el grafo (S2). · Doc oficial: api-docs.deepseek.com/guides/search.
- D-S1-11 · 2026-12-05 · Fechas flexibles: no se agrega helper en tools; el grafo (S2, `candidate_dates`, ≤3 combinaciones) ya llama `search_flights` con `allow_paid_fallback=False`, que garantiza solo fast-flights (con prueba dedicada). · Evitar duplicar lógica.

## S2 — Agente

- D-S2-1 · 2026-12-05 · Modelo `deepseek-flash` (V4.1-Flash) según la doc actual; `deepseek-v4-flash` está deprecado pero aún se acepta (misma facturación Flash). Thinking se alterna por request con `extra_body={"thinking":{"type":"enabled"|"disabled"}}` (por defecto está ENABLED, así que siempre se envía explícito). Salida estructurada: JSON mode (`response_format=json_object`) con el JSON Schema compacto en el system prompt + 1 reintento de reparación; la doc no aclara JSON mode en thinking (se prueba en vivo). En thinking, `temperature` no tiene efecto (solo se envía en non-thinking). Precios por 1M tokens: entrada $0.15 (miss) / $0.003 (hit), salida $0.60 (pico x2). · Verificado en api-docs.deepseek.com. `LLM_MODEL` en config.py aún tiene el default `deepseek-v4-flash`: conviene cambiarlo a `deepseek-flash`.
## S3 — API / Infra

## S4 — Frontend
- D-S4-1 · 2026-12-05 · Paleta cálida con acento teal (`#0E7C86`), tipografía Syne + Figtree, tokens Tailwind v4 vía `@theme`. · Evitar púrpura/plantilla Vite; look limpio mobile-first sin librerías pesadas.
- D-S4-2 · 2026-12-05 · Sprint 0 guarda el wizard en `sessionStorage` y navega a `/trip/draft-local`; sin API aún. · Fase 0/schemas listos en develop, pero cliente/SSE pertenecen al Sprint 1.
- D-S4-3 · 2026-12-05 · `VITE_USE_MOCKS` default `true` en `.env.development`; mocks leen `docs/fixtures/*.example.json`. · Permite flujo P0 sin backend; en checkpoint poner `VITE_USE_MOCKS=false`.
