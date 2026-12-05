# ruff: noqa: E501
"""Spanish prompts (compact on purpose: cost target is ~1 US cent per itinerary)."""

from datetime import date

from app.graph.budget import Selection
from app.schemas import DestinationInfo, FlightOption, LodgingOption, TripRequest

DESTINATIONS_SYSTEM = (
    "Eres un asesor de viajes. Propones entre 2 y 3 destinos que encajen con el perfil. "
    "Responde en español, con razones breves y concretas. Usa códigos de país ISO de 2 letras. "
    "Costo estimado: total del viaje para todo el grupo en la moneda indicada (vuelos, hospedaje, "
    "comida y actividades), sin inventar precios exactos. Cada opción lleva un id corto único "
    "(ej. opt-1). Si no conoces las coordenadas con certeza, déjalas en null."
)

SYNTH_SYSTEM = """Eres un planificador de itinerarios. Respondes SOLO con el esquema pedido, en español.
REGLAS DURAS
- NUNCA inventes vuelos, horarios de vuelo, precios de vuelo/hospedaje, códigos IATA ni enlaces: usa solo los HECHOS dados.
- Un día por fecha, desde la fecha de ida hasta la de regreso, con day_number desde 1. Bloques en orden, hora HH:MM, fin >= inicio, sin solapes.
- Día de ida: bloque 'flight' con la hora real de salida; llegada al aeropuerto 2 h antes (nacional) o 3 h antes (internacional); traslado al hospedaje con tiempo estimado. Si llegas antes del check-in, propone actividad cercana o dejar maletas.
- Respeta check-in y check-out dados (bloques 'lodging'). Día de regreso: check-out, actividad ligera si hay tiempo, traslado al aeropuerto con la anticipación indicada y vuelo con su hora real.
- Títulos obligatorios (los valida el código): el traslado hacia el aeropuerto es un bloque 'transfer' cuyo título contiene "aeropuerto" (ej. "Traslado al aeropuerto"); el traslado desde el aeropuerto dice "desde el aeropuerto"; los bloques de hospedaje se titulan "Check-in en …" y "Check-out de …".
- Comidas ('meal'): el número por día y la duración pedidos, en horarios razonables. SIN nombres de restaurantes: tipo de comida + zona + rango de precio.
- cost_estimate = total del grupo completo, en moneda local; cost_is_estimate=true salvo vuelos (pon el costo de vuelos solo si lo dan los hechos, de lo contrario 0).
- Estilos: tranquilo = primer bloque no antes de 09:00, máx. 2-3 actividades/día y tiempo libre explícito; aventurero = más actividades, puede empezar temprano, experiencias activas; turista = sitios más icónicos; historico = centros históricos, museos y patrimonio. Si hay dos estilos, mézclalos y ante conflicto gana el más restrictivo para el descanso.
- Respeta gustos y exclusiones de comida.
- Alérgenos alimentarios: evita comidas de alto riesgo y añade una advertencia práctica en el bloque (warnings) y en warnings globales (kind 'allergen'). Alérgenos no alimentarios: marca actividades de riesgo y propone alternativas. Incluye un aviso breve (kind 'allergen') de que no se garantiza la ausencia de alérgenos y que el usuario debe confirmar en cada lugar.
- Respeta el presupuesto diario disponible para comida+actividades+transporte local del grupo; si el modo es 'free_preferred', prioriza actividades gratuitas o muy baratas.
- Extras: solo si se piden; entre 3 y 5 sugerencias fuera de presupuesto (id corto único, nombre, por qué vale la pena, costo estimado y día sugerido). Si no se piden, extras=[].
- weather_summary: una frase breve basada en el clima dado."""

EXTRAS_SYSTEM = (
    "Sugieres extras fuera de presupuesto para un viaje: entre 3 y 5, en español, cada uno con "
    "id corto único, nombre, por qué vale la pena, costo estimado total del grupo en moneda local "
    "y día sugerido (day_number). Sin restaurantes con nombre. Respeta alérgenos y estilos."
)

REFINE_SYSTEM = (
    "Interpretas un ajuste pedido por el usuario sobre un viaje ya planeado. Elige target: "
    "'flights' (cambiar vuelos, ej. directos), 'lodging' (cambiar hospedaje), 'extras' (cambiar "
    "las sugerencias extra) o 'itinerary' (cualquier otro cambio de actividades, horarios, comidas "
    "o ritmo). Reescribe el cambio en 'instructions' en español, claro y breve."
)


def _hm(dt) -> str:
    return dt.strftime("%H:%M")


def _flight_fact(label: str, f: FlightOption | None) -> str:
    if f is None:
        return (
            f"- {label}: sin vuelo disponible (no inventes uno; deja el día sin bloque de vuelo)."
        )
    price = f"{f.price_total:,.0f} {f.currency}" if f.price_total is not None else "precio n/d"
    return (
        f"- {label}: {f.airline} {'/'.join(f.flight_numbers)} {f.departure_airport}->"
        f"{f.arrival_airport}, sale {f.departure_time:%Y-%m-%d} {_hm(f.departure_time)}, llega "
        f"{_hm(f.arrival_time)}, {f.duration_minutes} min, {f.stops} escalas, {price} (grupo)."
    )


def _lodging_fact(lo: LodgingOption | None) -> str:
    if lo is None:
        return "- Hospedaje: no disponible (no inventes uno; no pongas bloques de check-in)."
    return (
        f"- Hospedaje: {lo.name} ({lo.type}), zona {lo.area or 'n/d'}, check-in {lo.check_in_time}, "
        f"check-out {lo.check_out_time}."
    )


def destinations_user(request: TripRequest, start: date, end: date) -> str:
    d = request.destination
    scope = getattr(d, "scope", None) or "cualquiera"
    return (
        f"Origen: {request.origin.name}, {request.origin.country}. "
        f"Tipos de lugar: {', '.join(getattr(d, 'place_types', []))}. Alcance: {scope}.\n"
        f"Presupuesto total: {request.budget_total:,.0f} {request.currency} ({request.spending}). "
        f"Fechas: {start} a {end} ({(end - start).days + 1} días). Viajeros: {request.travelers}. "
        f"Estilos: {', '.join(request.travel_styles)}. Moneda de las estimaciones: {request.currency}."
    )


def synthesis_user(
    request: TripRequest,
    start: date,
    end: date,
    destination: DestinationInfo,
    selection: Selection,
    weather: str | None,
    is_international: bool,
    *,
    note: str | None = None,
    errors: list[str] | None = None,
) -> str:
    n_days = (end - start).days + 1
    lead = 3 if is_international else 2
    allergens = ", ".join(request.allergens) or "ninguno"
    lines = [
        f"Destino: {destination.city}, {destination.country}. Viaje {'internacional' if is_international else 'nacional'}: "
        f"llegar al aeropuerto {lead} h antes del vuelo.",
        f"Fechas: {start} a {end} ({n_days} días). Viajeros: {request.travelers}. Moneda: {request.currency}.",
        "HECHOS (no modificar):",
        _flight_fact("Ida", selection.outbound),
        _flight_fact("Regreso", selection.inbound),
        _lodging_fact(selection.lodging_main),
        f"Presupuesto diario para comida+actividades+transporte local (grupo): "
        f"{selection.daily_allowance:,.0f} {request.currency}. Modo de actividades: {selection.activities_mode}.",
        f"Clima: {weather or 'n/d'}.",
        f"Estilos: {', '.join(request.travel_styles)}. Gasto: {request.spending}.",
        f"Comidas por día: {request.meals.per_day}, duración {request.meals.duration_min} min.",
        f"Gustos de comida: {', '.join(request.food.likes) or 'ninguno'}. "
        f"Exclusiones: {', '.join(request.food.exclusions) or 'ninguna'}. Alérgenos: {allergens}.",
        f"Extras fuera de presupuesto: {'sí, 3 a 5' if request.include_extras else 'no (extras=[])'}.",
    ]
    if note:
        lines.append(f"Ajuste pedido por el usuario: {note}")
    if errors:
        lines.append("Tu respuesta anterior tuvo estos errores; corrígelos:")
        lines.extend(f"- {e}" for e in errors)
    return "\n".join(lines)


def extras_user(request: TripRequest, destination: DestinationInfo, n_days: int, note: str) -> str:
    return (
        f"Destino: {destination.city}, {destination.country}. Días: {n_days}. "
        f"Viajeros: {request.travelers}. Moneda: {request.currency}. "
        f"Estilos: {', '.join(request.travel_styles)}. Alérgenos: {', '.join(request.allergens) or 'ninguno'}. "
        f"Pedido: {note}"
    )
