# Travot — Agente planificador de viajes (MVP)

Agente de IA que, a partir de un formulario de preferencias, entrega un itinerario con horarios, enlaces de reserva de vuelos y hospedaje, y un desglose de presupuesto. Requisitos completos en `docs/REQUIREMENTS.md`; plan de trabajo paralelo en `docs/PLAN.md`; contrato HTTP/SSE en `docs/API.md`; decisiones en `docs/DECISIONS.md`.

## Requisito rector: costo mínimo
- ~$0 fijos/mes y ~1 centavo de dólar por itinerario en tokens. Toda decisión se evalúa contra esto.
- Por itinerario: máx. **3 búsquedas SerpApi** (vuelo ida, vuelo regreso, hoteles) y máx. **1 búsqueda web**.
- SerpApi gratis: 250/mes y 50/hora. Contador de cuota en DB (`api_usage`); al acercarse al límite se degrada a enlaces prellenados + aviso.
- **Caché obligatorio** en Postgres (`api_cache`): vuelos y hoteles 6 h, tasas de cambio 24 h, geocodificación 30 días.
- LLM: **non-thinking** para extracción/clasificación/tareas cortas; **thinking** solo para la síntesis final.
- Nunca traer detalles extra (`booking_options`, fichas de propiedad) salvo clic explícito del usuario.
- En modo de fechas flexible, explorar fechas **solo con fast-flights** (nunca SerpApi).

## Stack (no cambiar sin consultar)
- Backend: Python 3.11+, FastAPI + uvicorn, SSE, LangGraph + `PostgresSaver`, DeepSeek (API compatible con OpenAI, `base_url=https://api.deepseek.com`) vía fábrica configurable (`LLM_PROVIDER`, `LLM_MODEL`), salidas estructuradas Pydantic. `uv`, `ruff`, `pytest`. Alembic.
- Tools: Open-Meteo (geocoding + forecast), `airportsdata` (haversine), fast-flights → respaldo SerpApi Google Flights, SerpApi Google Hotels, open.er-api.com, DeepSeek Search (opcional, tool propia).
- Frontend: React + Vite + TypeScript + Tailwind (+ shadcn/ui opcional), zod. Static Site en Render.
- Infra: Render Web Service (gratis, cold start ~1 min) + **Supabase** Postgres. `render.yaml` + `docker-compose.yml` para dev local.
- Footer obligatorio: "Rates By Exchange Rate API" (con enlace) y Open-Meteo (CC BY 4.0).

## Reglas de trabajo
1. Las APIs externas cambian: antes de implementar una integración, revisa su doc actual (timebox ~5 min). Si contradice los requisitos, anótalo en `docs/DECISIONS.md` y avisa; no lo resuelvas en silencio.
2. Decisión no cubierta que afecte costo, alcance o arquitectura → preguntar. Si es menor → decidir, anotar en `docs/DECISIONS.md` (en la sección de tu sesión) y seguir.
3. Nunca subir secretos. Llaves en `.env` (ignorado). Mantener `.env.example` completo.
4. **Idioma:** UI y textos generados por el agente en **español**. Código, nombres, commits y ramas en **inglés**.
5. El agente **nunca inventa** precios, horarios de vuelo, códigos IATA ni enlaces: todo sale de las tools; si una tool falla, se dice y se entrega un enlace de búsqueda prellenado.
6. Los tests **nunca** llaman APIs reales ni gastan cuota: fixtures grabadas + mocks (`respx`). `TOOLS_MODE=fake` usa `app/tools/fakes.py`.

## Estructura
```
backend/
  app/
    main.py            # FastAPI app (S3)
    config.py          # Settings (pydantic-settings)
    schemas/           # CONTRATO: TripRequest, TripPlan, eventos SSE
    tools/             # base.py = CONTRATO; implementaciones (S1); fakes.py; registry.py
    services/          # cache.py, quota.py (S1)
    llm/               # fábrica de modelos (S2)
    graph/             # LangGraph: state, nodos, builder; runner.py = CONTRATO con la API (S2)
    api/               # rutas, SSE, rate limit, errores (S3)
    db/                # modelos SQLAlchemy, repos, checkpointer (S3)
  alembic/             # migraciones (S3)
  scripts/plan_trip.py # CLI end-to-end (S2)
  tests/               # tools/ (S1), graph/ (S2), api/ (S3), fixtures/
frontend/              # React + Vite (S4)
docs/                  # REQUIREMENTS, PLAN, API, DECISIONS, sessions/, fixtures/
docker-compose.yml  render.yaml  .env.example
```

## Comandos
```bash
docker compose up -d db                                   # Postgres local (5432)
cd backend && uv sync                                     # dependencias
uv run alembic upgrade head                               # migraciones
uv run uvicorn app.main:app --reload --port 8000          # API
uv run pytest -q && uv run ruff check . && uv run ruff format --check .   # calidad (obligatorio antes de merge)
TOOLS_MODE=fake uv run python -m scripts.plan_trip        # grafo end-to-end por CLI
cd frontend && npm i && npm run dev                       # web en 5173 (proxy /api → 8000)
npm run build && npm run lint                             # calidad frontend
```

## Git (gitflow lite — detalle en docs/PLAN.md §2)
- `main` = producción (solo `release/*` y `hotfix/*`). `develop` = integración. Trabajo en `feature/<sN>-<slug>` desde `origin/develop`.
- Equipo en **varias máquinas**: la fuente de verdad es GitHub. Nadie hace push directo a `main` ni a `develop`; se integra con PR + merge commit (`gh pr create --base develop --fill && gh pr merge --merge`). Sin CI ni revisión obligatoria.
- Cada sesión en su worktree (`scripts/new-session.sh sN` → `../travot-sN`) y solo toca sus archivos (PLAN §6). Una sesión = una máquina.
- Antes de integrar: `git fetch origin && git rebase origin/develop` → tests/lint verdes → `git push --force-with-lease -u origin HEAD` → PR.
- Conventional Commits en inglés con scope: `feat(tools)`, `feat(graph)`, `feat(api)`, `feat(web)`, `contract`, `chore`, `docs`, `fix`, `test`.
- Cambios de contrato (`schemas/`, `tools/base.py`, firma de `graph/runner.py`, `docs/API.md`): solo **aditivos**, en commit `contract: …` propio, integrados de inmediato y anunciados.
