"""Deterministic, network-free Tools implementation (TOOLS_MODE=fake)."""

from datetime import UTC, date, datetime, timedelta
from urllib.parse import quote_plus

from app.schemas.trip_plan import FlightOption, LodgingOption
from app.tools.base import (
    Airport,
    BookingOption,
    FlightQuery,
    LodgingQuery,
    Place,
    Rates,
    SearchSnippet,
    ToolResult,
    WeatherSummary,
)

FETCHED_AT = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

BOGOTA = Place(
    name="Bogotá",
    country="Colombia",
    country_code="CO",
    admin1="Bogotá D.C.",
    lat=4.711,
    lon=-74.0721,
    timezone="America/Bogota",
    population=7_400_000,
)
CARTAGENA = Place(
    name="Cartagena",
    country="Colombia",
    country_code="CO",
    admin1="Bolívar",
    lat=10.391,
    lon=-75.4794,
    timezone="America/Bogota",
    population=1_000_000,
)
AIRPORTS = [
    Airport(
        iata="BOG",
        name="El Dorado International Airport",
        city="Bogotá",
        country_code="CO",
        lat=4.7016,
        lon=-74.1469,
        distance_km=11.0,
    ),
    Airport(
        iata="CTG",
        name="Rafael Núñez International Airport",
        city="Cartagena",
        country_code="CO",
        lat=10.4424,
        lon=-75.5130,
        distance_km=6.0,
    ),
    Airport(
        iata="MDE",
        name="José María Córdova International Airport",
        city="Rionegro",
        country_code="CO",
        lat=6.1645,
        lon=-75.4231,
        distance_km=240.0,
    ),
]


class FakeTools:
    async def geocode(self, q: str, count: int = 5) -> list[Place]:
        places = [BOGOTA, CARTAGENA]
        ql = q.lower()
        hits = [p for p in places if ql[:4] in p.name.lower() or p.name.lower()[:4] in ql]
        return (hits or places)[: min(count, 5)]

    async def nearest_airports(self, lat: float, lon: float, limit: int = 3) -> list[Airport]:
        def d(a: Airport) -> float:
            return (a.lat - lat) ** 2 + (a.lon - lon) ** 2

        return sorted(AIRPORTS, key=d)[: min(limit, 5)]

    async def search_flights(self, query: FlightQuery) -> ToolResult[list[FlightOption]]:
        base = datetime.combine(query.date, datetime.min.time(), tzinfo=UTC)
        specs = [
            ("Avianca", "AV9301", 6, 95, 0, 289_000),
            ("LATAM", "LA4012", 9, 100, 0, 265_000),
            ("Viva Air", "VV1180", 12, 105, 0, 198_000),
            ("Avianca", "AV9315", 15, 140, 1, 240_000),
        ]
        flights = []
        for airline, num, hour, dur, stops, price in specs:
            dep = base + timedelta(hours=hour + 5)  # local Colombia time is UTC-5
            flights.append(
                FlightOption(
                    airline=airline,
                    flight_numbers=[num],
                    departure_airport=query.origin_iata,
                    arrival_airport=query.destination_iata,
                    departure_time=dep,
                    arrival_time=dep + timedelta(minutes=dur),
                    duration_minutes=dur,
                    stops=stops,
                    price_total=float(price * query.travelers),
                    currency=query.currency,
                    booking_url=self.flight_search_url(
                        query.origin_iata, query.destination_iata, query.date, None, query.travelers
                    ),
                    is_international=False,
                    source="fake",
                )
            )
        return ToolResult(data=flights[:5], source="fake", fetched_at=FETCHED_AT)

    async def search_lodging(self, query: LodgingQuery) -> ToolResult[list[LodgingOption]]:
        nights = max((query.check_out - query.check_in).days, 1)
        url = self.hotel_search_url(query.query, query.check_in, query.check_out, query.travelers)
        specs = [
            ("Hotel Caribe Centro", "hotel", 4.4, 1850, 320_000, "Centro Histórico"),
            ("Hostal Getsemaní Vibes", "hostal", 4.6, 940, 130_000, "Getsemaní"),
            ("Apartamento Bocagrande Mar", "alquiler_vacacional", 4.5, 410, 240_000, "Bocagrande"),
        ]
        items = [
            LodgingOption(
                name=n,
                type=t,
                rating=r,
                reviews=rev,
                price_per_night=float(p),
                price_total=float(p * nights),
                currency=query.currency,
                lat=query.lat + i * 0.003,
                lon=query.lon + i * 0.003,
                area=area,
                booking_url=url,
                thumbnail=None,
                source="fake",
            )
            for i, (n, t, r, rev, p, area) in enumerate(specs)
        ]
        return ToolResult(data=items[:5], source="fake", fetched_at=FETCHED_AT)

    async def get_rates(self, base: str) -> ToolResult[Rates]:
        rates = {"COP": 1.0, "USD": 0.00025, "EUR": 0.00023} if base == "COP" else {base: 1.0}
        return ToolResult(
            data=Rates(base=base, rates=rates, fetched_at=FETCHED_AT),
            source="fake",
            fetched_at=FETCHED_AT,
        )

    async def get_weather(
        self, lat: float, lon: float, start: date, end: date
    ) -> ToolResult[WeatherSummary]:
        w = WeatherSummary(
            approximate=True,
            summary="Cálido y húmedo, 27-31 °C, lluvias aisladas por la tarde.",
        )
        return ToolResult(data=w, source="fake", fetched_at=FETCHED_AT)

    async def web_search(self, query: str) -> ToolResult[list[SearchSnippet]]:
        items = [
            SearchSnippet(
                title="Qué hacer en Cartagena",
                url="https://example.com/cartagena",
                snippet="Ciudad amurallada, Getsemaní e Islas del Rosario.",
            )
        ]
        return ToolResult(data=items, source="fake", fetched_at=FETCHED_AT)

    async def flight_booking_options(
        self, booking_token: str, currency: str
    ) -> ToolResult[list[BookingOption]]:
        items = [
            BookingOption(
                book_with="Avianca",
                price=289_000.0,
                currency=currency,
                url="https://www.google.com/travel/clk/f",
                post_data="u=fake",
            )
        ]
        return ToolResult(data=items, source="fake", fetched_at=FETCHED_AT)

    async def lodging_details(
        self, property_token: str, query: LodgingQuery
    ) -> ToolResult[LodgingOption]:
        result = await self.search_lodging(query)
        return ToolResult(data=result.data[0], source="fake", fetched_at=FETCHED_AT)

    def flight_search_url(
        self,
        origin_iata: str,
        destination_iata: str,
        depart: date,
        ret: date | None,
        travelers: int,
    ) -> str:
        q = f"Flights from {origin_iata} to {destination_iata} on {depart.isoformat()}"
        if ret:
            q += f" through {ret.isoformat()}"
        return f"https://www.google.com/travel/flights?q={quote_plus(q)}"

    def hotel_search_url(self, query: str, check_in: date, check_out: date, travelers: int) -> str:
        return (
            f"https://www.google.com/travel/hotels/{quote_plus(query)}"
            f"?q={quote_plus(query)}&checkin={check_in.isoformat()}"
            f"&checkout={check_out.isoformat()}&adults={travelers}"
        )
