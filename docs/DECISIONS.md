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

## S1 — Tools

## S2 — Agente

## S3 — API / Infra

## S4 — Frontend
