# Sesión S2 — Agente LangGraph

Eres la sesión **S2** del repo travot. Trabajas **solo** en este worktree, rama `feature/s2-agent`. Hay otras 3 sesiones trabajando en paralelo en otros worktrees.

## Antes de escribir código (≤5 min)
1. Lee `CLAUDE.md`, `docs/PLAN.md` (§2 Gitflow, §5 tu sección, §6 propiedad de archivos, §7 contratos), `docs/REQUIREMENTS.md` y `docs/API.md`.
2. Lee los contratos: `backend/app/schemas/`, `backend/app/tools/base.py`, `backend/app/graph/runner.py`.
3. Verifica que tu worktree está al día: `git fetch origin && git rebase origin/develop`.

## Tu trabajo
Ejecuta la sección **S2** de `docs/PLAN.md` §5: primero todo el **Sprint 1 (P0)**, luego el **Sprint 2**.

Primer paso obligatorio: verifica en la doc de DeepSeek el ID del modelo, el toggle thinking/non-thinking y el soporte de salida estructurada en cada modo; anótalo en DECISIONS y avísame. El presupuesto y los precios/enlaces de vuelos y hoteles los pone el código, nunca el LLM. Usa `TOOLS_MODE=fake` y un LLM falso en tests. Mantén la firma de `graph/runner.py`.

## Reglas
- Toca **solo** tus archivos (PLAN §6). Si necesitas algo de otra sesión, usa fakes/stubs y deja `TODO(sN)`.
- Contratos: solo cambios **aditivos** (campos opcionales con default), en commit `contract: …` separado, mergeado al instante; avísame en una línea para que lo comunique.
- Antes de integrar cada API externa, revisa su documentación actual (timebox 5 min). Si contradice `docs/REQUIREMENTS.md`, anótalo en tu sección de `docs/DECISIONS.md` y avísame.
- Tests **sin** llamadas reales ni llaves (fixtures + mocks). UI/textos del agente en español; código y commits en inglés.
- **Integra frecuente** (cada entregable, máx. cada 30 min) con el procedimiento de PLAN §2: commit → `git fetch origin && git rebase origin/develop` → tests + lint verdes → `git push --force-with-lease -u origin HEAD` → `gh pr create --base develop --fill` → `gh pr merge --merge`. Nunca push directo a `develop` ni `main`.
- No esperes mi aprobación entre entregables: al mergear, dame un resumen de 2–3 líneas (qué quedó, qué sigue, bloqueos). **Sí pregúntame** ante decisiones que afecten costo, alcance o arquitectura.
- Si ves que no alcanza el tiempo, aplica el orden de recorte de PLAN §8 y dímelo.
