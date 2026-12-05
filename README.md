# Travot

Agente de IA que arma itinerarios de viaje con vuelos, hospedaje y presupuesto. Requisitos en `docs/REQUIREMENTS.md`, contrato HTTP/SSE en `docs/API.md`, plan en `docs/PLAN.md`.

## Desarrollo local

Requisitos: Docker (con `docker compose`), [uv](https://docs.astral.sh/uv/), Node 20+.

```bash
cp .env.example .env                 # sirve tal cual: TOOLS_MODE=fake, RUNNER_MODE=stub (sin llaves)
docker compose up -d --wait db       # Postgres 16 en localhost:5432
cd backend
uv sync
uv run alembic upgrade head          # tablas trips, api_cache, api_usage
uv run uvicorn app.main:app --reload --port 8000
```

En otra terminal:

```bash
cd frontend && npm i && npm run dev  # http://localhost:5173 (proxy /api -> 8000)
```

Prueba rápida del stream:

```bash
ID=$(curl -s -X POST localhost:8000/api/trips -H 'Content-Type: application/json' \
  -d @docs/fixtures/trip_request.example.json | python3 -c 'import sys,json;print(json.load(sys.stdin)["trip_id"])')
curl -N localhost:8000/api/trips/$ID/stream
```

Para usar el agente y las APIs reales, llena `DEEPSEEK_API_KEY` y `SERPAPI_API_KEY` en `.env` y cambia `TOOLS_MODE=real` y `RUNNER_MODE=graph`.

Calidad (obligatorio antes de integrar):

```bash
cd backend && uv run pytest -q && uv run ruff check . && uv run ruff format --check .
cd frontend && npm run build && npm run lint
```

Los tests no usan DB ni red (repo en memoria, runner stub, tools fake).

## Despliegue (Render + Supabase)

Costo fijo: $0 (Render free + Supabase free). Render despliega desde `main`.

### 1. Supabase (base de datos)
1. Crea un proyecto en <https://supabase.com> (región cercana, p. ej. `us-east-1`). Guarda la contraseña de la DB.
2. **Connect** → pestaña **Session pooler** (IPv4; la conexión directa es solo IPv6 y el *Transaction pooler* rompe los prepared statements del checkpointer). Copia la URI:
   `postgresql://postgres.<ref>:<PASSWORD>@aws-0-<region>.pooler.supabase.com:5432/postgres`
3. Agrega `?sslmode=require` al final. Esa es la `DATABASE_URL`.
4. Las tablas se crean solas: el contenedor corre `alembic upgrade head` al arrancar y el checkpointer de LangGraph crea las suyas.

> El plan gratis pausa el proyecto tras ~7 días sin actividad; se reactiva desde el panel.

### 2. Render (API + frontend)
1. En <https://dashboard.render.com> → **New → Blueprint** → conecta el repo `Silvia-Suarez/travot` (rama `main`). Render lee `render.yaml` y crea:
   - `travot-api`: Web Service Docker (free), health check `/api/health`.
   - `travot-web`: Static Site (`frontend/`), reenvía `/api/*` a la API y hace fallback SPA a `index.html`.
2. Render pedirá los secretos (`sync: false`):
   | Variable | Valor |
   |---|---|
   | `DATABASE_URL` | URI del Session pooler con `?sslmode=require` |
   | `DEEPSEEK_API_KEY` | llave de <https://platform.deepseek.com> |
   | `SERPAPI_API_KEY` | llave de <https://serpapi.com> (plan gratis 250/mes) |
   | `FRONTEND_ORIGIN` | URL del static site, p. ej. `https://travot-web.onrender.com` |
3. Si Render asigna a la API una URL distinta de `https://travot-api.onrender.com`, actualiza el `destination` de la regla `/api/*` en `render.yaml`.

### 3. Smoke test en producción
```bash
API=https://travot-api.onrender.com          # el primer request tarda ~1 min (cold start)
curl -s $API/api/health
ID=$(curl -s -X POST $API/api/trips -H 'Content-Type: application/json' \
  -d @docs/fixtures/trip_request.example.json | python3 -c 'import sys,json;print(json.load(sys.stdin)["trip_id"])')
curl -N $API/api/trips/$ID/stream
```
Luego abre el static site, genera un viaje, compártelo y abre el enlace en una ventana de incógnito.

## Atribuciones
Rates By [Exchange Rate API](https://www.exchangerate-api.com) · Datos de clima y geocodificación por [Open-Meteo](https://open-meteo.com) (CC BY 4.0).
