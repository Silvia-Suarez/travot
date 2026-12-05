"""Shared sample data (Bogotá -> Cartagena) used by the stub runner and the fixtures export."""

from datetime import UTC, date, datetime

from app.schemas import (
    AirportRef,
    Block,
    Budget,
    BudgetLine,
    CityRef,
    DayPlan,
    DestinationByType,
    DestinationInfo,
    DestinationOption,
    Extra,
    FixedDates,
    FixedDestination,
    FlightOption,
    FlightsSection,
    FoodPreferences,
    LodgingOption,
    LodgingSection,
    MealPlan,
    PlanWarning,
    SourceRecord,
    TripPlan,
    TripRequest,
)

BOGOTA = CityRef(
    name="Bogotá",
    country="Colombia",
    country_code="CO",
    admin1="Bogotá D.C.",
    lat=4.711,
    lon=-74.0721,
    timezone="America/Bogota",
)
CARTAGENA = CityRef(
    name="Cartagena",
    country="Colombia",
    country_code="CO",
    admin1="Bolívar",
    lat=10.391,
    lon=-75.4794,
    timezone="America/Bogota",
)
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
START = date(2027, 2, 10)
END = date(2027, 2, 12)


def sample_request() -> TripRequest:
    return TripRequest(
        origin=BOGOTA,
        currency="COP",
        budget_total=3_000_000,
        spending="balanceado",
        dates=FixedDates(departure_date=START, return_date=END),
        destination=FixedDestination(cities=[CARTAGENA]),
        travelers=2,
        lodging_types=["hotel", "hostal"],
        allergens=["mariscos"],
        food=FoodPreferences(likes=["comida local"], exclusions=["picante"]),
        meals=MealPlan(per_day=3, duration_min=60),
        travel_styles=["turista", "historico"],
        include_extras=True,
    )


def sample_request_by_type() -> TripRequest:
    return sample_request().model_copy(
        update={
            "destination": DestinationByType(place_types=["playa", "historico"], scope="nacional")
        }
    )


def sample_options() -> list[DestinationOption]:
    return [
        DestinationOption(
            id="opt-ctg",
            city="Cartagena",
            country="Colombia",
            country_code="CO",
            lat=10.391,
            lon=-75.4794,
            estimated_cost=2_400_000,
            currency="COP",
            why="Playa y ciudad amurallada histórica, vuelo directo desde Bogotá.",
            approx_weather="Cálido, 27-31 °C",
        ),
        DestinationOption(
            id="opt-smr",
            city="Santa Marta",
            country="Colombia",
            country_code="CO",
            lat=11.2408,
            lon=-74.199,
            estimated_cost=2_300_000,
            currency="COP",
            why="Playas del Tayrona y centro histórico.",
            approx_weather="Cálido, 28-32 °C",
        ),
        DestinationOption(
            id="opt-adz",
            city="San Andrés",
            country="Colombia",
            country_code="CO",
            lat=12.5847,
            lon=-81.7006,
            estimated_cost=2_900_000,
            currency="COP",
            why="Mar de siete colores y snorkel.",
            approx_weather="Cálido, 28-31 °C",
        ),
    ]


def _budget(lines: list[BudgetLine], budget_total: float, currency: str = "COP") -> Budget:
    total = sum(line.amount for line in lines)
    return Budget(
        currency=currency,
        budget_total=budget_total,
        lines=lines,
        total=total,
        difference=budget_total - total,
        over_budget=total > budget_total,
        usage_ratio=round(total / budget_total, 4),
    )


def recompute_budget(plan: TripPlan) -> TripPlan:
    """Recalculate the budget lines' extras category from added extras (used by the stub)."""
    lines = [line for line in plan.budget.lines if line.category != "extras"]
    extras_total = sum(e.cost_estimate for e in plan.extras if e.added)
    if extras_total:
        lines.append(BudgetLine(category="extras", amount=extras_total, is_estimate=True))
    budget = _budget(lines, plan.budget.budget_total, plan.budget.currency)
    return plan.model_copy(update={"budget": budget})


def _day(n: int, d: int, title: str, blocks: list[Block]) -> DayPlan:
    return DayPlan(day_number=n, date=date(2027, 2, d), title=title, blocks=blocks)


def sample_plan(trip_id: str | None = None) -> TripPlan:
    out_url = "https://www.google.com/travel/flights?q=Flights+from+BOG+to+CTG+on+2027-02-10"
    back_url = "https://www.google.com/travel/flights?q=Flights+from+CTG+to+BOG+on+2027-02-12"
    hotel_url = (
        "https://www.google.com/travel/hotels/Cartagena"
        "?q=Cartagena&checkin=2027-02-10&checkout=2027-02-12&adults=2"
    )

    def flight(a: str, b: str, d: int, h: int, price: float, url: str) -> FlightOption:
        return FlightOption(
            airline="Avianca",
            flight_numbers=["AV9301"],
            departure_airport=a,
            arrival_airport=b,
            departure_time=datetime(2027, 2, d, h, 0, tzinfo=UTC),
            arrival_time=datetime(2027, 2, d, h + 1, 35, tzinfo=UTC),
            duration_minutes=95,
            stops=0,
            price_total=price,
            currency="COP",
            booking_url=url,
            is_international=False,
            source="fake",
        )

    def lodging(name: str, t: str, ppn: float) -> LodgingOption:
        return LodgingOption(
            name=name,
            type=t,
            rating=4.5,
            reviews=1200,
            price_per_night=ppn,
            price_total=ppn * 2,
            currency="COP",
            lat=10.4236,
            lon=-75.5513,
            area="Centro Histórico",
            booking_url=hotel_url,
            source="fake",
        )

    days = [
        _day(
            1,
            10,
            "Llegada y Centro Histórico",
            [
                Block(
                    start="08:00",
                    end="09:35",
                    kind="flight",
                    title="Vuelo BOG → CTG",
                    cost_estimate=578_000,
                    cost_is_estimate=False,
                ),
                Block(
                    start="09:35",
                    end="10:30",
                    kind="transfer",
                    title="Traslado al hotel",
                    area="Centro Histórico",
                    cost_estimate=30_000,
                ),
                Block(
                    start="12:00",
                    end="13:00",
                    kind="meal",
                    title="Almuerzo: arroz con coco",
                    area="Centro Histórico",
                    cost_estimate=70_000,
                ),
                Block(
                    start="15:00",
                    end="15:30",
                    kind="lodging",
                    title="Check-in en el hotel",
                    area="Centro Histórico",
                ),
                Block(
                    start="16:00",
                    end="18:00",
                    kind="activity",
                    title="Paseo por la ciudad amurallada",
                    area="Centro Histórico",
                ),
                Block(
                    start="19:00",
                    end="20:00",
                    kind="meal",
                    title="Cena en Getsemaní",
                    area="Getsemaní",
                    cost_estimate=80_000,
                    warnings=["Contiene o puede contener mariscos: confirma con el restaurante."],
                ),
            ],
        ),
        _day(
            2,
            11,
            "Castillo y Getsemaní",
            [
                Block(
                    start="08:00", end="09:00", kind="meal", title="Desayuno", cost_estimate=50_000
                ),
                Block(
                    start="10:00",
                    end="12:30",
                    kind="activity",
                    title="Castillo San Felipe",
                    area="San Felipe",
                    cost_estimate=140_000,
                ),
                Block(
                    start="13:00", end="14:00", kind="meal", title="Almuerzo", cost_estimate=70_000
                ),
                Block(start="14:00", end="16:00", kind="rest", title="Descanso en el hotel"),
                Block(
                    start="17:00",
                    end="19:00",
                    kind="activity",
                    title="Atardecer en Getsemaní",
                    area="Getsemaní",
                ),
                Block(start="19:30", end="20:30", kind="meal", title="Cena", cost_estimate=80_000),
            ],
        ),
        _day(
            3,
            12,
            "Playa y regreso",
            [
                Block(
                    start="08:00", end="09:00", kind="meal", title="Desayuno", cost_estimate=50_000
                ),
                Block(
                    start="09:30",
                    end="11:30",
                    kind="activity",
                    title="Mañana de playa en Bocagrande",
                    area="Bocagrande",
                    cost_estimate=60_000,
                ),
                Block(start="12:00", end="12:30", kind="lodging", title="Check-out"),
                Block(
                    start="12:30", end="13:30", kind="meal", title="Almuerzo", cost_estimate=70_000
                ),
                Block(
                    start="14:00",
                    end="15:00",
                    kind="transfer",
                    title="Traslado al aeropuerto",
                    cost_estimate=30_000,
                ),
                Block(
                    start="20:00",
                    end="21:35",
                    kind="flight",
                    title="Vuelo CTG → BOG",
                    cost_estimate=0,
                    cost_is_estimate=False,
                ),
            ],
        ),
    ]
    lines = [
        BudgetLine(category="flights", amount=1_156_000, is_estimate=False),
        BudgetLine(category="lodging", amount=640_000, is_estimate=False),
        BudgetLine(category="food", amount=500_000, is_estimate=True),
        BudgetLine(category="activities", amount=200_000, is_estimate=True),
        BudgetLine(category="local_transport", amount=60_000, is_estimate=True),
    ]
    return TripPlan(
        trip_id=trip_id,
        currency="COP",
        travelers=2,
        start_date=START,
        end_date=END,
        destination=DestinationInfo(
            city="Cartagena",
            country="Colombia",
            country_code="CO",
            lat=10.391,
            lon=-75.4794,
            airports=[
                AirportRef(
                    iata="CTG",
                    name="Rafael Núñez International Airport",
                    city="Cartagena",
                    distance_km=6.0,
                )
            ],
        ),
        flights=FlightsSection(
            outbound=flight("BOG", "CTG", 10, 13, 578_000, out_url),
            inbound=flight("CTG", "BOG", 12, 20, 578_000, back_url),
            search_url=out_url,
        ),
        lodging=LodgingSection(
            main=lodging("Hotel Caribe Centro", "hotel", 320_000),
            alternatives=[lodging("Hostal Getsemaní Vibes", "hostal", 130_000)],
            search_url=hotel_url,
        ),
        days=days,
        budget=_budget(lines, 3_000_000),
        extras=[
            Extra(
                id="ex-islas",
                name="Tour a Islas del Rosario",
                why="Día de playa en aguas cristalinas.",
                cost_estimate=250_000,
                suggested_day=3,
            ),
            Extra(
                id="ex-chiva",
                name="Chiva rumbera nocturna",
                why="Plan de ambiente local.",
                cost_estimate=90_000,
                suggested_day=2,
            ),
            Extra(
                id="ex-volcan",
                name="Volcán del Totumo",
                why="Baño de lodo, experiencia única.",
                cost_estimate=120_000,
                suggested_day=2,
            ),
        ],
        warnings=[
            PlanWarning(
                kind="allergen",
                message="Alergia a mariscos: la cena del día 1 puede contenerlos, verifica.",
            ),
            PlanWarning(kind="estimate", message="Comidas y actividades son estimaciones."),
        ],
        sources=[
            SourceRecord(field="flights", tool="fake", fetched_at=NOW, from_cache=False),
            SourceRecord(field="lodging", tool="fake", fetched_at=NOW, from_cache=True),
        ],
        weather_summary="Cálido y húmedo, 27-31 °C, lluvias aisladas por la tarde.",
        generated_at=NOW,
    )
