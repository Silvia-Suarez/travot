import json
from datetime import UTC, date, datetime
from pathlib import Path

from app.schemas import FlightOption, LodgingOption, TripRequest

FIXTURE = Path(__file__).resolve().parents[3] / "docs/fixtures/trip_request.example.json"
START, END = date(2027, 2, 10), date(2027, 2, 12)


def make_request(**over) -> TripRequest:
    data = json.loads(FIXTURE.read_text())
    data.update(over)
    return TripRequest.model_validate(data)


def flight(price, stops=0, hour=13, day=10, intl=False, a="BOG", b="CTG") -> FlightOption:
    return FlightOption(
        airline="X",
        departure_airport=a,
        arrival_airport=b,
        departure_time=datetime(2027, 2, day, hour, 0, tzinfo=UTC),
        arrival_time=datetime(2027, 2, day, hour + 2, 0, tzinfo=UTC),
        duration_minutes=120,
        stops=stops,
        price_total=price,
        currency="COP",
        is_international=intl,
        source="fake",
    )


def lodging(name, total, rating=4.5) -> LodgingOption:
    return LodgingOption(
        name=name,
        type="hotel",
        rating=rating,
        price_total=total,
        price_per_night=None if total is None else total / 2,
        currency="COP",
        source="fake",
    )
