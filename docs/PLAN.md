# Plan de trabajo paralelo — 4 sesiones con worktrees

> **Equipo en varias máquinas** (cada persona puede correr 1+ sesiones, cada una en su worktree). La integración pasa por **GitHub** (PRs con `gh`).
> Restricción: **~2 horas** de reloj, máxima velocidad, proceso mínimo, **sin CI**. Base de datos: **Supabase**.
> Prioridades: **P0** = flujo núcleo (lugar fijo + fechas fijas, de punta a punta); **P1** = tipo de lugar, compartir, extras, chat; **P2** = se recorta si no hay tiempo.

## 1. Estrategia

1. **Fase 0 express (≈20 min, 1 sola sesión — la actual):** esqueleto del monorepo + **contratos** (schemas, interfaces de tools, firma del runner del grafo, contrato HTTP/SSE, migración inicial, fixtures de ejemplo, fakes). Sin esto, 4 sesiones paralelas se pisan.
2. **Sprint 1 (≈45 min, 4 sesiones en paralelo):** cada sesión construye su parte **contra los contratos y los fakes**, sin esperar a las demás.
3. **Checkpoint de integración (≈10 min):** se cambian fakes por implementaciones reales y se prueba el flujo P0 de punta a punta.
4. **Sprint 2 (≈35 min, paralelo):** P1 y lo que quepa de P2.
5. **Release 0.1.0 (≈10 min):** `release/0.1.0` → `main` + tag + deploy en Render.

Clave del paralelismo: **`TOOLS_MODE=fake`** (tools devuelven fixtures) y un **runner stub** del grafo que emite eventos SSE falsos + un `TripPlan` de ejemplo. Así API (S3) y frontend (S4) avanzan desde el minuto 0, y el grafo (S2) avanza sin esperar a las tools (S1).

## 2. Gitflow lite

### Ramas
| Rama | Propósito | Nace de | Se integra en |
|---|---|---|---|
| `main` | Producción. Render despliega desde aquí. Solo merges de `release/*` y `hotfix/*`. | — | — |
| `develop` | Integración. Siempre debe arrancar y pasar tests. | `main` | `release/*` |
| `feature/<sN>-<slug>` | Trabajo de una sesión. Vida corta (≤45 min). Ej.: `feature/s1-tools`, `feature/s2-refine` | `develop` | `develop` (`--no-ff`) |
| `release/<x.y.z>` | Estabilizar y desplegar. Solo fixes. | `develop` | `main` (+ tag) y de vuelta a `develop` |
| `hotfix/<slug>` | Arreglo urgente en producción. | `main` | `main` (+ tag patch) y `develop` |

### Reglas
- En cada máquina, el clon principal `travot/` queda **siempre en `develop`** y no se edita: las sesiones trabajan en worktrees hermanos (`travot-s1`, …).
- La única fuente de verdad es `origin/develop` en GitHub. Se integra con **PR + merge commit** (equivale a `--no-ff`), sin revisión obligatoria ni CI.
- `main` solo recibe `release/*` y `hotfix/*`. **Nadie hace push directo a `main` ni a `develop`.**
- Cada sesión trabaja solo en su worktree y solo en los archivos que le pertenecen (§6).
- Commits pequeños, **Conventional Commits en inglés**, scope = área: `feat(tools): add hotels search with cache`.
- **Merge frecuente:** al cerrar cada entregable (cada 20–30 min como máximo), no al final.
- Contratos (§7): cambios **solo aditivos**, en commit `contract: …` separado, mergeado al instante y anunciado al usuario (quien avisa a las demás sesiones).
- `docs/DECISIONS.md`: cada sesión escribe **solo en su sección** (evita conflictos).
- Sin CI: **prohibido mergear** con tests o lint en rojo.

### Procedimiento de integración (desde el worktree de la sesión, cualquier máquina)
```bash
git add -A && git commit -m "feat(tools): …"
git fetch origin && git rebase origin/develop
# backend:  cd backend && uv run pytest -q && uv run ruff check . && uv run ruff format --check .
# frontend: cd frontend && npm run build && npm run lint
git push --force-with-lease -u origin HEAD      # rama propia: force-with-lease es seguro tras rebase
gh pr create --base develop --fill              # si ya hay PR abierto para la rama, omitir
gh pr merge --merge                             # merge commit; NO borrar la rama si vas a seguir en ella
```
- Si `gh pr merge` falla por conflicto (otra sesión integró antes): `git fetch origin && git rebase origin/develop`, resolver, tests, `push --force-with-lease` y reintentar.
- Para seguir trabajando después de integrar: `git fetch origin && git rebase origin/develop` y continuar en la misma rama (el próximo PR solo lleva lo nuevo).
- Para traer lo que integraron los demás en cualquier momento: `git fetch origin && git rebase origin/develop`.

### Release
```bash
git fetch origin && git switch -c release/0.1.0 origin/develop
# fixes mínimos + versión en backend/pyproject.toml y frontend/package.json
git push -u origin release/0.1.0
gh pr create --base main --title "release: 0.1.0" --fill && gh pr merge --merge
git fetch origin && git tag -a v0.1.0 origin/main -m "MVP 0.1.0" && git push origin v0.1.0
gh pr create --base develop --head release/0.1.0 --title "merge release 0.1.0 back" --fill && gh pr merge --merge --delete-branch
```

## 3. Puesta en marcha en cada máquina

Una vez por máquina:
```bash
git clone git@github.com:Silvia-Suarez/travot.git && cd travot   # o, si ya lo tienes: git fetch origin
git switch develop && git pull --ff-only
cp .env.example .env    # cuando exista; llenar llaves (el .env vive solo en el clon principal)
gh auth status          # gh debe estar autenticado para crear/mergear PRs
```
Por cada sesión que vaya a correr esa máquina:
```bash
scripts/new-session.sh s4        # crea ../travot-s4 en feature/s4-frontend (desde la rama remota si ya existe, si no desde origin/develop) y enlaza .env
cd ../travot-s4 && claude        # pega: "Lee docs/sessions/S4-frontend.md y ejecútalo."
```
Sesiones: `s0` (Fase 0), `s1` tools, `s2` agente, `s3` api, `s4` frontend. Asigna cada sesión a **una sola máquina** (dos personas nunca en la misma rama).

Recursos locales (por máquina):
- **Postgres:** `docker compose up -d db` (5432). Las migraciones solo las escribe S3. Los tests por defecto **no** usan DB (repos en memoria); los de DB van con `@pytest.mark.db`.
- **Puertos:** API 8000 (S3), Vite 5173 (S4). S1 y S2 no levantan servidores.
- **Dependencias:** `uv sync` / `npm ci` en cada worktree. Conflicto en `uv.lock`/`package-lock.json` → aceptar la versión de develop y regenerar (`uv lock` / `npm install`).

Al terminar: `git worktree remove ../travot-sN` y `git branch -d feature/…`.

## 4. Fase 0 express — entregables (sesión actual, ≈20 min)

- [x] Rama `develop` desde `main`; commit de docs; app de Vite + Tailwind (de Silvia) movida a `frontend/`.
- La Fase 0 trabaja en `feature/s0-foundation` y **no toca `frontend/`** (S4 ya arrancó ahí).
- [ ] `backend/` con `uv` (fastapi, uvicorn, sse-starlette, langgraph, langgraph-checkpoint-postgres, langchain-openai, pydantic-settings, httpx, sqlalchemy, alembic, psycopg[binary], airportsdata, fast-flights; dev: pytest, pytest-asyncio, respx, ruff). Config ruff.
- [ ] `app/config.py` (Settings; lee `../.env` y `.env`).
- [ ] **Contrato** `app/schemas/`: `trip_request.py` (TripRequest completo §3), `trip_plan.py` (TripPlan completo §6, bloques con `kind`: meal/activity/transfer/rest/flight/lodging), `events.py` (eventos SSE), `destination.py` (DestinationOption).
- [ ] **Contrato** `app/tools/base.py`: modelos (`Place`, `Airport`, `FlightQuery`, `FlightOption`, `LodgingQuery`, `LodgingOption`, `Rates`, `WeatherSummary`, `SearchSnippet`, `ToolResult[T]` con `source`, `fetched_at`, `from_cache`, `degraded`, `warning`, `fallback_url`) + `Protocol` `Tools`.
- [ ] `app/tools/fakes.py` (devuelve fixtures) + `app/tools/registry.py` (`get_tools()` según `TOOLS_MODE`).
- [ ] **Contrato** `app/graph/runner.py`: `start_trip`, `resume_with_destination`, `refine`, `add_extra` → `AsyncIterator[Event]`, implementación **stub** con eventos falsos.
- [ ] `app/db/models.py` + Alembic con migración inicial: `trips`, `api_cache`, `api_usage(provider, period, count)`.
- [ ] `app/main.py` con `GET /api/health` y test.
- [ ] `docs/API.md` (contrato HTTP/SSE) y `docs/fixtures/trip_plan.example.json` + `destination_options.example.json` generados desde los schemas.
- [ ] ~~frontend scaffold~~ → pasa a S4 (zod, react-router, proxy `/api` → 8000).
- [ ] `docker-compose.yml` (Postgres 16), `.env.example`, `.gitignore`.
- [ ] PR a `develop` + merge. Luego cada máquina crea sus worktrees con `scripts/new-session.sh`.

**Mientras tanto, el usuario:** crea el proyecto en Supabase (copiar la URL del *Session pooler*), saca llaves de SerpApi y DeepSeek, y llena `travot/.env` a partir de `.env.example`.

## 5. Sesiones

### S1 — Tools y datos externos · `feature/s1-tools` · `../travot-s1`
**Sprint 1 (P0)**
1. `services/cache.py`: clave = sha256(proveedor + params normalizados); TTL: vuelos/hoteles 6 h, tasas 24 h, geocoding 30 d. Interfaz con repo en memoria (tests) y Postgres.
2. `services/quota.py`: `api_usage` por periodo mensual y horario; límites SerpApi 250/mes y 50/h con umbral de degradación configurable (ej. 90 %).
3. `tools/links.py`: URLs prellenadas de Google Flights y Google Hotels (origen, destino, fechas, personas).
4. `tools/geocoding.py` (Open-Meteo, `language=es`) y `tools/airports.py` (airportsdata + haversine, solo con IATA, top 3).
5. `tools/flights.py`: fast-flights → SerpApi `google_flights` (solo si hay cuota) → enlace prellenado + aviso. Máx. 5 resultados compactos.
6. `tools/hotels.py`: SerpApi `google_hotels` (filtro de alquileres vacacionales para `alquiler_vacacional`), `currency`, máx. 5 resultados, usa `link`.
7. `tools/currency.py` (open.er-api, caché 24 h) y `tools/weather.py` (forecast si ≤14 días; si no, `approximate=True`).
8. `tools/registry.py`: `TOOLS_MODE=real` arma las tools reales.

**Sprint 2 (P1/P2):** `booking_options` de vuelos y ficha de hotel **bajo demanda**; helper de fechas flexibles (≤3 combinaciones, solo fast-flights); `tools/web_search.py` (DeepSeek Search, verificar que el endpoint exista; si no, omitir y anotar).

**Hecho cuando:** cada tool tiene tests con fixtures/`respx` (cero llamadas reales), prueba de caché (segunda llamada no consume cuota) y prueba de degradación (sin cuota → enlace + aviso).

### S2 — Agente LangGraph · `feature/s2-agent` · `../travot-s2`
**Sprint 1 (P0)**
1. Verificar en la doc de DeepSeek el ID del modelo (`GET /models`), cómo se activa/desactiva thinking y si thinking admite salida estructurada/tool calls. Anotar en DECISIONS.
2. `llm/factory.py`: `get_llm(thinking: bool)` según `LLM_PROVIDER`/`LLM_MODEL`.
3. `graph/state.py` y nodos P0: `extract_and_validate` → `resolve_destination` → `parallel_search` (fan-out vuelos/hotel/contexto) → `budget_allocator` (**determinista**, cascada de ajustes §5) → `itinerary_synthesizer` (thinking, salida estructurada) → validación por código (aeropuerto 2 h/3 h, check-in/out, comidas, estilo, suma del presupuesto) con 1 reintento.
4. El LLM **no** produce precios de vuelo/hotel ni enlaces: el código los inyecta desde las tools; el presupuesto final lo suma el código.
5. `graph/runner.py`: implementación real con `PostgresSaver` (`thread_id = trip_id`), misma firma del contrato. Emite eventos de progreso.
6. `scripts/plan_trip.py`: CLI end-to-end con `TOOLS_MODE=fake`.

**Sprint 2 (P1):** `suggest_destinations` + `interrupt()` y reanudación; `refine` (clasificador non-thinking → re-ejecuta solo lo afectado: itinerario no toca búsquedas); `add_extra`; `pick_dates` (P2).

**Hecho cuando:** tests del grafo con LLM falso (respuestas fijas) y tools fake pasan; validadores tienen tests unitarios; la CLI imprime un TripPlan válido.

### S3 — API, persistencia e infraestructura · `feature/s3-api` · `../travot-s3`
**Sprint 1 (P0)**
1. `db/`: engine/sesión, repo de `trips`, `db/checkpointer.py` (`get_checkpointer()` para S2, `setup()` al arrancar).
2. Rutas: `POST /api/trips`, `GET /api/trips/{id}/stream` (SSE con el runner del contrato; guarda el plan al recibir `result`), `POST /api/trips/{id}/destination`, `GET /api/geocode?q=`, `POST /api/trips/{id}/share`, `GET /api/shared/{share_id}`, `GET /api/health`.
3. CORS restringido (`FRONTEND_ORIGIN`), rate limit por IP en memoria (10 viajes/hora en `POST /api/trips`), manejador de errores con mensajes en español.
4. `share_id`: ≥10 caracteres con `secrets.token_urlsafe`.

**Sprint 2:** `POST /messages` (SSE), `POST /extras/{extra_id}/add`; `Dockerfile`/comando de arranque, `render.yaml` (web service + static site con rewrite SPA), conexión a Supabase (Session pooler, `sslmode=require`), README de despliegue, smoke test en producción. **Ejecuta el checkpoint de integración** (§8).

**Hecho cuando:** tests de API con `httpx.AsyncClient` y runner stub pasan; `curl -N` al stream muestra eventos.

### S4 — Frontend · `feature/s4-frontend` · `../travot-s4`
**Sprint 0 (ya, mientras corre la Fase 0):** limpiar la plantilla de Vite, sistema visual (paleta, tipografía, tokens Tailwind v4 vía `@theme`), layout + footer con atribuciones, react-router con rutas (`/`, `/trip/:id`, `/t/:shareId`), wizard de 4 pasos con estado local, proxy `/api` → 8000 en `vite.config.ts`.

**Sprint 1 (P0)**
1. `src/lib/schemas.ts`: zod espejo de `TripRequest`/`TripPlan`/eventos (fuente: `backend/app/schemas` y `docs/fixtures`).
2. Cliente API + SSE (`EventSource` para GET; `fetch` streaming para POST /messages). Modo `VITE_USE_MOCKS=true` que reproduce los fixtures con retrasos.
3. Sistema visual: paleta cálida con un acento, tipografía, tarjetas suaves; layout + footer con atribuciones obligatorias.
4. Wizard de 4 pasos (Viaje → Fechas y presupuesto → Hospedaje y comida → Estilo) con barra de progreso, chips, autocompletado de ciudades y resumen final.
5. Pantalla "Generando" (pasos en vivo) y pantalla de resultado: encabezado + barra de presupuesto, tarjetas de vuelo/hospedaje con "Reservar" y alternativas plegables, timeline por días con pestañas, avisos.

**Sprint 2:** elección de destino (2–3 tarjetas); panel de chat (lateral desktop / hoja inferior móvil); "Fuera de presupuesto" con "Agregar"; "Copiar enlace" + vista `/t/:shareId`; "Imprimir" con CSS de impresión; estados vacíos/errores; accesibilidad (labels, foco, contraste AA).

**Hecho cuando:** `npm run build` y `npm run lint` pasan; el flujo completo funciona en modo mocks y luego contra la API real.

## 6. Propiedad de archivos

| Ruta | Dueño | Notas |
|---|---|---|
| `backend/app/schemas/**`, `backend/app/tools/base.py`, firma de `backend/app/graph/runner.py`, `docs/API.md` | **Contrato** | Solo cambios aditivos con commit `contract:` |
| `backend/app/tools/**` (excepto base), `backend/app/services/**`, `backend/tests/tools/**`, `backend/tests/fixtures/tools/**` | S1 | |
| `backend/app/llm/**`, `backend/app/graph/**`, `backend/scripts/**`, `backend/tests/graph/**` | S2 | |
| `backend/app/main.py`, `backend/app/api/**`, `backend/app/db/**`, `backend/alembic/**`, `backend/tests/api/**`, `Dockerfile`, `render.yaml`, `docker-compose.yml`, `README.md` | S3 | Única sesión que crea migraciones |
| `frontend/**` | S4 | |
| `backend/pyproject.toml`, `uv.lock`, `.env.example`, `backend/app/config.py` | Compartidos | Cambios mínimos; conflicto → aceptar ambos y regenerar lock |
| `docs/DECISIONS.md` | Todos | Cada sesión solo en su sección |

## 7. Protocolo de contratos y coordinación
- Si necesitas un campo nuevo en un contrato: añádelo como **opcional** con valor por defecto, commit `contract: add <campo> to <modelo>`, mergea a `develop` de inmediato y avísale al usuario en una línea ("S2 agregó X; las demás: `git rebase develop`").
- Nunca renombres ni borres campos del contrato en el MVP.
- Si necesitas algo de otra sesión que aún no existe: usa el fake/stub y deja un `TODO(sN)`; no implementes en archivos ajenos.
- Las sesiones **no esperan aprobación entre entregables**: reportan un resumen corto al mergear. Sí preguntan ante decisiones de costo, alcance o arquitectura.

## 8. Cronograma

| Tiempo | S1 Tools | S2 Agente | S3 API/Infra | S4 Frontend |
|---|---|---|---|---|
| 0:00–0:20 | Fase 0 (sesión actual) · usuario: Supabase + llaves + `.env` | | | |
| 0:20–1:05 | cache, quota, links, geo/aeropuertos, vuelos, hoteles, moneda, clima | factory LLM, grafo P0, validadores, runner real, CLI | DB, rutas P0, SSE, CORS, rate limit, share | schemas zod, cliente/mocks, wizard, generando, resultado |
| 1:05–1:15 | **Checkpoint:** merge de todo · S2 corre CLI con `TOOLS_MODE=real` · S3 corre e2e por API · S4 apaga mocks | | | |
| 1:15–1:50 | bajo demanda, fechas flexibles, web search | interrupt destinos, refine, add_extra, pick_dates | messages/extras, render.yaml, Supabase, deploy | destinos, chat, extras, compartir, imprimir, pulido |
| 1:50–2:00 | **Release 0.1.0** (S3 la ejecuta; el resto congela merges) | | | |

**Recorte si falta tiempo (P2, en este orden):** web search → fechas flexibles → `booking_options`/ficha bajo demanda → imprimir → pulido de animaciones.

## 9. Criterios de aceptación → responsable
| Criterio (§13 del prompt maestro) | Sesiones |
|---|---|
| Lugar fijo + fechas fijas genera TripPlan completo < 60 s con enlaces reales | S2 + S1 + S3 + S4 |
| Tipo de lugar muestra 2–3 destinos y continúa tras elegir | S2 + S4 (+S3 endpoint) |
| Itinerario respeta comidas, estilo, check-in/out y aeropuerto | S2 (validadores) |
| Presupuesto suma bien y avisa excesos | S2 (allocator) + S4 (barra) |
| Extras aparte y agregables | S2 + S3 + S4 |
| Ajuste de itinerario por chat no consume SerpApi (`api_usage`) | S2 (refine) + S1 (quota) — test dedicado |
| Repetir búsqueda dentro de la ventana no consume cuota | S1 — test dedicado |
| fast-flights falla → SerpApi; sin cuota → enlaces + aviso | S1 — tests dedicados |
| Enlace compartido funciona en incógnito | S3 + S4 |
| Tests sin llaves reales; `.env.example` completo | Todos |

## 10. Riesgos
- **fast-flights** (scraping) puede fallar o ser bloqueado desde la IP de Render → respaldo SerpApi + enlace; no bloquear el flujo.
- **Supabase:** conexión directa es IPv6; usar el *Session pooler* (IPv4). El *Transaction pooler* rompe prepared statements de psycopg/PostgresSaver. El plan gratis pausa proyectos tras ~7 días sin actividad.
- **DeepSeek:** el ID `deepseek-flash` del prompt puede no coincidir con la doc actual; thinking + salida estructurada puede no estar soportado juntos → S2 lo verifica primero.
- **2 horas es justo:** P0 es innegociable; P1/P2 se recortan sin culpa.
- **Conflictos de `uv.lock`/`package-lock.json`:** regenerar tras rebase, no editar a mano.
