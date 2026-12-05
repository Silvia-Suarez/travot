"""Prefilled Google Flights / Google Hotels search URLs (no network, no cost)."""

from datetime import date
from urllib.parse import quote_plus, urlencode


def flight_search_url(
    origin_iata: str,
    destination_iata: str,
    depart: date,
    ret: date | None = None,
    travelers: int = 1,
    currency: str | None = None,
) -> str:
    q = f"Flights from {origin_iata.upper()} to {destination_iata.upper()} on {depart.isoformat()}"
    if ret:
        q += f" through {ret.isoformat()}"
    else:
        q += " one way"
    if travelers > 1:
        q += f" for {travelers} adults"
    params = {"q": q, "hl": "es"}
    if currency:
        params["curr"] = currency.upper()
    return f"https://www.google.com/travel/flights?{urlencode(params)}"


def hotel_search_url(
    query: str,
    check_in: date,
    check_out: date,
    travelers: int = 1,
    currency: str | None = None,
) -> str:
    params = {
        "q": query,
        "checkin": check_in.isoformat(),
        "checkout": check_out.isoformat(),
        "adults": travelers,
        "hl": "es",
    }
    if currency:
        params["curr"] = currency.upper()
    return f"https://www.google.com/travel/hotels/{quote_plus(query)}?{urlencode(params)}"
