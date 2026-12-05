# Requisitos del MVP (secciones 2 a 6 del prompt maestro, tal cual)

> Ajustes posteriores a estos requisitos se registran en `docs/DECISIONS.md`, no aquí.

## 2. Stack (decidido, no cambiar sin consultarme)

**Backend**
- Python 3.11+, FastAPI + uvicorn, con streaming por **Server-Sent Events** para mostrar el progreso.
- **LangGraph** con `PostgresSaver` como checkpointer.
- **LLM:** DeepSeek `deepseek-flash` con API compatible con OpenAI (`base_url=https://api.deepseek.com`). Inicialízalo con `init_chat_model` (o una fábrica propia) para poder cambiar de proveedor con una variable de entorno (`LLM_PROVIDER`, `LLM_MODEL`) sin tocar el grafo. Usa salidas estructuradas con Pydantic.
- Gestión de dependencias con `uv`. Calidad con `ruff` y `pytest`.

**Herramientas del agente**

| Dominio | Fuente principal | Respaldo |
|---|---|---|
| Geocodificación de destino | Open-Meteo Geocoding (`https://geocoding-api.open-meteo.com/v1/search?name=...&count=5&language=es`) | — |
| Aeropuertos | `airportsdata` local: aeropuertos comerciales con código IATA más cercanos a las coordenadas (haversine) | — |
| Vuelos | `fast-flights` (gratis, scraping de Google Flights) | SerpApi Google Flights (`engine=google_flights`) |
| Hospedaje | SerpApi Google Hotels (`engine=google_hotels`; usa sus filtros de alquileres vacacionales para el tipo "Airbnb / alquiler") | — |
| Moneda | Parámetro `currency` de SerpApi y `https://open.er-api.com/v6/latest/{BASE}` (una vez al día, en caché) | — |
| Clima / contexto | Open-Meteo Forecast si el viaje es dentro de los próximos ~14 días; si no, clima típico por conocimiento del LLM, indicando que es aproximado | — |
| Investigación web (opcional, máximo 1 por itinerario) | DeepSeek Search API como endpoint independiente, envuelto como tool propia. **No uses** la server tool nativa `deepseek_web_search` en la misma llamada que las demás tools: no se pueden combinar | Omitir |

**Frontend**
- React + Vite + TypeScript + Tailwind CSS. Componentes accesibles y minimalistas (puedes usar shadcn/ui).
- Se despliega como **Static Site en Render**, que no se apaga por inactividad.

**Infraestructura**
- Backend: Render Web Service (plan gratis para el MVP; documenta que el arranque en frío puede tardar ~1 minuto).
- Base de datos: **Postgres externa con plan gratis permanente** (Neon o Supabase). **No uses** la Postgres gratis de Render: vence a los 30 días.
- Incluye `render.yaml` (Blueprint) con ambos servicios y un `docker-compose.yml` para desarrollo local con Postgres.

**Atribuciones obligatorias en el footer:** "Rates By Exchange Rate API" (con enlace) y Open-Meteo (CC BY 4.0).

---

## 3. Entradas (formulario)

Modela todo con un esquema Pydantic `TripRequest`, y su espejo en TypeScript con validación en el frontend (zod).

| Campo | Tipo / opciones | Notas |
|---|---|---|
| Origen | Ciudad (autocompletar con Open-Meteo) | Lo elige el usuario |
| Moneda local | ISO 4217, por defecto `COP` | Todo se muestra en esta moneda |
| Presupuesto total | Número > 0 | Cubre **todo**: vuelos, hospedaje, comida, actividades y transporte local |
| Preferencia de gasto | `economico` / `balanceado` / `premium` | Afecta categoría de hospedaje, vuelos (escalas frente a directo) y tipo de actividades |
| Fechas | Modo **fijo**: fecha de salida + fecha de regreso. Modo **flexible**: rango de meses o ventana de fechas + duración aproximada en días | En modo flexible, evalúa como máximo 3 combinaciones de fechas **solo con fast-flights** (gratis) y elige la mejor. Nunca gastes SerpApi en exploración |
| Destino | Modo **lugar fijo**: 1 o más ciudades. Modo **tipo de lugar**: multiselección (`playa`, `montaña`, `ciudad`, `naturaleza`, `nieve`, `pueblo`, `histórico`) + alcance opcional (nacional / internacional / continente) | En modo tipo, el agente propone **2–3 destinos** y el usuario elige uno antes de buscar vuelos y hoteles |
| Número de personas | Entero de 1 a 9 | En el MVP se tratan como adultos |
| Tipo de hospedaje | `all_inclusive`, `hotel`, `hostal`, `alquiler_vacacional` (Airbnb y similares) | Multiselección permitida |
| Alérgenos | Lista libre con sugerencias: alimentos (maní, gluten, mariscos, lácteos…) y no alimentarios (polen, látex, animales, picaduras…) | Ver reglas en la sección 5 |
| Preferencias de comida | Gustos (`mar`, `italiana`, `local`, `vegetariana`, `todo`…) + exclusiones (ej. `no japonesa`) | |
| Tiempos de alimentación | Número de comidas al día (1–6) + duración por comida (15, 30, 45, 60, 90 min) | Se reflejan como bloques en el horario |
| Estilo de viaje | `tranquilo`, `aventurero`, `turista`, `historico`. Máximo 2 combinados | Ver reglas en la sección 5 |
| Sugerencias fuera de presupuesto | Booleano | Si está activo, se genera la sección de extras |

---

## 4. Flujo del usuario

1. **Formulario:** el usuario llena los campos y pulsa "Planear viaje".
2. **(Solo en modo tipo de lugar) Elección de destino:** el agente muestra 2–3 tarjetas con nombre, por qué encaja, costo estimado y clima aproximado. El usuario elige una. Esto es un `interrupt()` del grafo.
3. **Generación con progreso en vivo (SSE):** "Resolviendo aeropuertos…", "Buscando vuelos…", "Buscando hospedaje…", "Armando itinerario…".
4. **Resultado:** itinerario día por día, vuelos, hospedaje, desglose de presupuesto y, si aplica, extras fuera de presupuesto.
5. **Chat de ajustes:** el usuario pide cambios en lenguaje natural ("hotel más céntrico", "menos madrugar el día 2", "vuelo sin escalas"). El agente **re-ejecuta solo lo afectado**: si el cambio es del itinerario, no vuelve a buscar vuelos ni hoteles.
6. **Agregar extra:** cada extra fuera de presupuesto tiene un botón "Agregar al itinerario". El agente lo ubica en un hueco razonable y recalcula el presupuesto, mostrando cuánto se excede.
7. **Compartir:** botón "Copiar enlace", que genera un enlace público de solo lectura (`/t/{share_id}`, con un ID corto no adivinable). No hay login.

---

## 5. Reglas del itinerario (lógica del agente)

**Horarios**
- Día de ida: hora de salida del vuelo; llegar al aeropuerto **2 h antes** en vuelos nacionales y **3 h antes** en internacionales; traslado del aeropuerto al hospedaje con tiempo estimado.
- Respeta el check-in (por defecto 15:00) y el check-out (por defecto 12:00), salvo que la fuente indique otros horarios. Si el vuelo llega antes del check-in, propone una actividad cercana o dejar las maletas.
- Día de regreso: check-out, actividad ligera si hay tiempo, traslado y vuelo.
- Cada bloque lleva hora de inicio, hora de fin, título, zona o barrio, costo estimado en moneda local y una nota opcional.
- Las comidas se insertan según el número y la duración elegidos, en horarios razonables y distribuidos durante el día.

**Estilos de viaje**
- `tranquilo`: primer bloque no antes de las 9:00, máximo 2–3 actividades por día y tiempo libre explícito.
- `aventurero`: más actividades por día, puede empezar temprano, prioriza experiencias activas.
- `turista`: prioriza los sitios más icónicos del destino.
- `historico`: prioriza centros históricos, museos y patrimonio.
- Si combina dos estilos, mezcla sus criterios; ante un conflicto (por ejemplo, la hora de inicio), gana el más restrictivo para el descanso.

**Comida y alérgenos**
- **Sin restaurantes con nombre.** Cada comida se describe como tipo de comida + zona + rango de precio (ej. "13:00–14:00 · Almuerzo de mar en el centro histórico · ~60.000 COP p/p").
- Respeta gustos y exclusiones.
- Alérgenos alimentarios: evita los tipos de comida de alto riesgo y agrega una advertencia práctica (ej. "pregunta por trazas de maní; la cocina local usa mucho maní").
- Alérgenos no alimentarios: marca las actividades de riesgo (ej. un jardín botánico para alergia al polen, una granja para alergia a animales) y propone alternativas.
- Incluye siempre un aviso breve de que el agente no garantiza la ausencia de alérgenos y que el usuario debe confirmar en cada lugar.

**Presupuesto**
- Precios reales para vuelos y hospedaje; estimaciones para comida, actividades y transporte local, marcadas como "estimado".
- Muestra un desglose por categoría y el total frente al presupuesto.
- Si el plan se excede, ajusta en este orden: bajar la categoría de hospedaje, aceptar vuelos con escalas y cambiar actividades por opciones gratuitas. Si aun así no alcanza, muestra el plan más barato posible y **di claramente cuánto falta**. Nunca ocultes el exceso.
- `premium` puede usar hasta el 100 % del presupuesto. `economico` debe intentar quedar por debajo del 85 %.

**Extras fuera de presupuesto (si el usuario los activó)**
- Entre 3 y 5 sugerencias en una sección separada, nunca mezcladas con el itinerario: nombre, por qué vale la pena, costo estimado y en qué día encajaría.

**Precisión**
- El agente **nunca inventa** precios, horarios de vuelo, códigos IATA ni enlaces. Todo eso sale de las tools. Si una tool falla, el resultado lo dice y entrega un enlace de búsqueda prellenado como alternativa.

---

## 6. Salidas

Modela la salida con un esquema Pydantic `TripPlan`, que se guarda en la base de datos y se renderiza en el frontend:

- `destination`: ciudad, país, coordenadas y aeropuertos usados.
- `flights`: ida y regreso con aerolínea, horarios, escalas, duración, precio total para N personas y **enlace de reserva**.
- `lodging`: 1 opción principal + 2 alternativas, con nombre, tipo, calificación, precio por noche y total, ubicación y **enlace de reserva**.
- `days[]`: lista de días, cada uno con sus bloques horarios (sección 5).
- `budget`: desglose por categoría, total, presupuesto y diferencia.
- `extras[]`: sugerencias fuera de presupuesto (opcional).
- `warnings[]`: alérgenos, datos estimados, cuota agotada o fallos de tools.
- `sources`: qué tool produjo cada dato y cuándo (para depurar el caché).

**Enlaces de reserva (al menor costo posible)**
- **Vuelos:** usa el enlace o la URL de Google Flights que entregue fast-flights o la respuesta de SerpApi. La llamada a `booking_options` de SerpApi (que consume otra búsqueda) **solo** se hace cuando el usuario pulsa "Ver opciones de reserva".
- **Hospedaje:** usa el `link` que venga en los resultados de Google Hotels. La ficha detallada de la propiedad solo se consulta bajo demanda.
- **Alternativa en cualquier caso:** una URL de búsqueda prellenada de Google Flights o Google Hotels con origen, destino, fechas y número de personas.
