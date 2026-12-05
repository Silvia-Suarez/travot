from datetime import date
from typing import Any

from langgraph.types import interrupt

from app.graph import prompts
from app.graph.llm_schemas import DestinationSuggestions
from app.graph.nodes.common import add_warning, progress
from app.graph.nodes.extract import pick_airports, to_ref
from app.graph.state import TripState
from app.llm.base import StructuredLLM
from app.schemas import AirportRef, DestinationInfo, TripRequest
from app.tools.base import Tools


def make_suggest(llm: StructuredLLM):
    async def suggest_destinations(state: TripState) -> dict[str, Any]:
        progress("destinations", "Buscando destinos que encajen contigo…")
        request = TripRequest.model_validate(state["request"])
        user = prompts.destinations_user(
            request, date.fromisoformat(state["start"]), date.fromisoformat(state["end"])
        )
        out = await llm.generate(DestinationSuggestions, prompts.DESTINATIONS_SYSTEM, user)
        seen: set[str] = set()
        options = []
        for i, opt in enumerate(out.options[:3], start=1):
            if not opt.id or opt.id in seen:
                opt = opt.model_copy(update={"id": f"opt-{i}"})
            seen.add(opt.id)
            options.append(opt.model_dump(mode="json"))
        progress("destinations", "Destinos encontrados", "done")
        return {"destination_options": options}

    return suggest_destinations


async def choose_destination(state: TripState) -> dict[str, Any]:
    """Pauses the graph. Kept separate from the LLM node so resuming never repeats the LLM call."""
    chosen = interrupt({"options": state["destination_options"]})
    return {"chosen_option_id": str(chosen)}


def make_resolve(tools: Tools):
    async def resolve_destination(state: TripState) -> dict[str, Any]:
        request = TripRequest.model_validate(state["request"])
        warnings: list[dict[str, Any]] = []
        if request.destination.mode == "fixed":
            cities = request.destination.cities
            city = cities[0]
            if len(cities) > 1:
                add_warning(
                    warnings,
                    "other",
                    "Varios destinos quedan fuera del alcance del MVP: planeamos solo "
                    f"{city.name}.",
                )
            info = DestinationInfo(
                city=city.name,
                country=city.country,
                country_code=city.country_code,
                lat=city.lat,
                lon=city.lon,
            )
        else:
            opts = {o["id"]: o for o in state.get("destination_options", [])}
            opt = opts[state["chosen_option_id"]]
            lat, lon = opt.get("lat"), opt.get("lon")
            if lat is None or lon is None:
                places = await tools.geocode(f"{opt['city']}, {opt['country']}", count=1)
                if not places:
                    raise RuntimeError(f"No se pudo geolocalizar {opt['city']}")
                lat, lon = places[0].lat, places[0].lon
            info = DestinationInfo(
                city=opt["city"],
                country=opt["country"],
                country_code=opt["country_code"],
                lat=lat,
                lon=lon,
            )
        refs: list[AirportRef] = []
        try:
            refs = [
                to_ref(a)
                for a in pick_airports(await tools.nearest_airports(info.lat, info.lon, limit=3))
            ]  # type: ignore[arg-type]
        except Exception:
            add_warning(warnings, "tool_failure", "No pudimos buscar aeropuertos de destino.")
        info = info.model_copy(update={"airports": refs})
        return {
            "destination": info.model_dump(mode="json"),
            "dest_airports": [r.model_dump(mode="json") for r in refs],
            "is_international": request.origin.country_code != info.country_code,
            "warnings": warnings,
        }

    return resolve_destination
