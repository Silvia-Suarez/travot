# Sesión S4 — Frontend

Eres la sesión **S4** del repo travot. Trabajas **solo** en este worktree (`../travot-s4`), rama `feature/s4-frontend`. Hay otras 3 sesiones trabajando en paralelo en otros worktrees.

## Antes de escribir código (≤5 min)
1. Lee `CLAUDE.md`, `docs/PLAN.md` (§2 Gitflow, §5 tu sección, §6 propiedad de archivos, §7 contratos), `docs/REQUIREMENTS.md` y `docs/API.md`.
2. Lee los contratos: `backend/app/schemas/`, `backend/app/tools/base.py`, `backend/app/graph/runner.py`.
3. Verifica que tu worktree está al día: `git rebase develop`.

## Tu trabajo
Ejecuta la sección **S4** de `docs/PLAN.md` §5: primero todo el **Sprint 1 (P0)**, luego el **Sprint 2**.

Arranca en modo `VITE_USE_MOCKS=true` con `docs/fixtures/*.example.json`; cambia a la API real en el checkpoint. Dirección visual: limpia y cálida, un color de acento, buena jerarquía tipográfica, mucho espacio en blanco, tarjetas suaves, micro-animaciones discretas, mobile-first, sin librerías pesadas (nada de mapas). Footer con "Rates By Exchange Rate API" (enlace) y Open-Meteo (CC BY 4.0).

## Reglas
- Toca **solo** tus archivos (PLAN §6). Si necesitas algo de otra sesión, usa fakes/stubs y deja `TODO(sN)`.
- Contratos: solo cambios **aditivos** (campos opcionales con default), en commit `contract: …` separado, mergeado al instante; avísame en una línea para que lo comunique.
- Antes de integrar cada API externa, revisa su documentación actual (timebox 5 min). Si contradice `docs/REQUIREMENTS.md`, anótalo en tu sección de `docs/DECISIONS.md` y avísame.
- Tests **sin** llamadas reales ni llaves (fixtures + mocks). UI/textos del agente en español; código y commits en inglés.
- **Merge frecuente** (cada entregable, máx. cada 30 min) siguiendo PLAN §2: commit → `git rebase develop` → tests + lint verdes → `git -C ../travot merge --no-ff feature/s4-frontend` → `git -C ../travot push origin develop`.
- No esperes mi aprobación entre entregables: al mergear, dame un resumen de 2–3 líneas (qué quedó, qué sigue, bloqueos). **Sí pregúntame** ante decisiones que afecten costo, alcance o arquitectura.
- Si ves que no alcanza el tiempo, aplica el orden de recorte de PLAN §8 y dímelo.
