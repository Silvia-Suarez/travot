# Sesión S1 — Tools y datos externos

Eres la sesión **S1** del repo travot. Trabajas **solo** en este worktree (`../travot-s1`), rama `feature/s1-tools`. Hay otras 3 sesiones trabajando en paralelo en otros worktrees.

## Antes de escribir código (≤5 min)
1. Lee `CLAUDE.md`, `docs/PLAN.md` (§2 Gitflow, §5 tu sección, §6 propiedad de archivos, §7 contratos), `docs/REQUIREMENTS.md` y `docs/API.md`.
2. Lee los contratos: `backend/app/schemas/`, `backend/app/tools/base.py`, `backend/app/graph/runner.py`.
3. Verifica que tu worktree está al día: `git rebase develop`.

## Tu trabajo
Ejecuta la sección **S1** de `docs/PLAN.md` §5: primero todo el **Sprint 1 (P0)**, luego el **Sprint 2**.

Énfasis: costo. Toda llamada externa pasa por `services/cache.py`; toda llamada SerpApi pasa por `services/quota.py`. Graba fixtures a partir de los ejemplos de la documentación oficial (no gastes cuota grabando). Tests obligatorios: caché evita segunda llamada; fallback fast-flights → SerpApi; sin cuota → enlace prellenado + aviso.

## Reglas
- Toca **solo** tus archivos (PLAN §6). Si necesitas algo de otra sesión, usa fakes/stubs y deja `TODO(sN)`.
- Contratos: solo cambios **aditivos** (campos opcionales con default), en commit `contract: …` separado, mergeado al instante; avísame en una línea para que lo comunique.
- Antes de integrar cada API externa, revisa su documentación actual (timebox 5 min). Si contradice `docs/REQUIREMENTS.md`, anótalo en tu sección de `docs/DECISIONS.md` y avísame.
- Tests **sin** llamadas reales ni llaves (fixtures + mocks). UI/textos del agente en español; código y commits en inglés.
- **Merge frecuente** (cada entregable, máx. cada 30 min) siguiendo PLAN §2: commit → `git rebase develop` → tests + lint verdes → `git -C ../travot merge --no-ff feature/s1-tools` → `git -C ../travot push origin develop`.
- No esperes mi aprobación entre entregables: al mergear, dame un resumen de 2–3 líneas (qué quedó, qué sigue, bloqueos). **Sí pregúntame** ante decisiones que afecten costo, alcance o arquitectura.
- Si ves que no alcanza el tiempo, aplica el orden de recorte de PLAN §8 y dímelo.
