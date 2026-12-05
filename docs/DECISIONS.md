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

## S2 — Agente

- D-S2-1 · 2026-12-05 · Modelo `deepseek-flash` (V4.1-Flash) según la doc actual; `deepseek-v4-flash` está deprecado pero aún se acepta (misma facturación Flash). Thinking se alterna por request con `extra_body={"thinking":{"type":"enabled"|"disabled"}}` (por defecto está ENABLED, así que siempre se envía explícito). Salida estructurada: JSON mode (`response_format=json_object`) con el JSON Schema compacto en el system prompt + 1 reintento de reparación; la doc no aclara JSON mode en thinking (se prueba en vivo). En thinking, `temperature` no tiene efecto (solo se envía en non-thinking). Precios por 1M tokens: entrada $0.15 (miss) / $0.003 (hit), salida $0.60 (pico x2). · Verificado en api-docs.deepseek.com. `LLM_MODEL` en config.py aún tiene el default `deepseek-v4-flash`: conviene cambiarlo a `deepseek-flash`.
## S3 — API / Infra

## S4 — Frontend
- D-S4-1 · 2026-12-05 · Paleta cálida con acento teal (`#0E7C86`), tipografía Syne + Figtree, tokens Tailwind v4 vía `@theme`. · Evitar púrpura/plantilla Vite; look limpio mobile-first sin librerías pesadas.
- D-S4-2 · 2026-12-05 · Sprint 0 guarda el wizard en `sessionStorage` y navega a `/trip/draft-local`; sin API aún. · Fase 0/schemas listos en develop, pero cliente/SSE pertenecen al Sprint 1.
- D-S4-3 · 2026-12-05 · `VITE_USE_MOCKS` default `true` en `.env.development`; mocks leen `docs/fixtures/*.example.json`. · Permite flujo P0 sin backend; en checkpoint poner `VITE_USE_MOCKS=false`.
