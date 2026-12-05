import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class AirportRef(BaseModel):
    iata: str
    name: str
    city: str
    distance_km: float


class DestinationInfo(BaseModel):
    city: str
    country: str
    country_code: str
    lat: float | None = None
    lon: float | None = None
    airports: list[AirportRef] = []


class FlightOption(BaseModel):
    airline: str
    flight_numbers: list[str] = []
    departure_airport: str
    arrival_airport: str
    departure_time: datetime
    arrival_time: datetime
    duration_minutes: int
    stops: int
    price_total: float | None = None
    currency: str
    booking_url: str | None = None
    is_international: bool
    source: str
    # SerpApi token to fetch booking options on demand (only when the user asks).
    booking_token: str | None = None


class FlightsSection(BaseModel):
    outbound: FlightOption | None = None
    inbound: FlightOption | None = None
    search_url: str | None = None


class LodgingOption(BaseModel):
    name: str
    type: str
    rating: float | None = None
    reviews: int | None = None
    price_per_night: float | None = None
    price_total: float | None = None
    currency: str
    lat: float | None = None
    lon: float | None = None
    area: str | None = None
    check_in_time: str = "15:00"
    check_out_time: str = "12:00"
    booking_url: str | None = None
    thumbnail: str | None = None
    source: str
    # SerpApi token to fetch the property details on demand (only when the user asks).
    property_token: str | None = None


class LodgingSection(BaseModel):
    main: LodgingOption | None = None
    alternatives: list[LodgingOption] = Field(default=[], max_length=2)
    search_url: str | None = None


class Block(BaseModel):
    start: str
    end: str
    kind: Literal["meal", "activity", "transfer", "rest", "free", "flight", "lodging"]
    title: str
    area: str | None = None
    cost_estimate: float = 0
    cost_is_estimate: bool = True
    note: str | None = None
    warnings: list[str] = []

    @field_validator("start", "end")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        if not _HHMM.match(v):
            raise ValueError("time must be HH:MM")
        return v

    @model_validator(mode="after")
    def _order(self):
        if self.end < self.start:
            raise ValueError("end must be >= start")
        return self


class DayPlan(BaseModel):
    day_number: int
    date: date
    title: str
    blocks: list[Block]


class BudgetLine(BaseModel):
    category: Literal["flights", "lodging", "food", "activities", "local_transport", "extras"]
    amount: float
    is_estimate: bool


class Budget(BaseModel):
    currency: str
    budget_total: float
    lines: list[BudgetLine]
    total: float
    difference: float  # budget_total - total; negative = over budget
    over_budget: bool
    usage_ratio: float


class Extra(BaseModel):
    id: str
    name: str
    why: str
    cost_estimate: float
    suggested_day: int | None = None
    added: bool = False


class PlanWarning(BaseModel):
    kind: Literal["allergen", "estimate", "quota", "tool_failure", "weather", "other"]
    message: str


class SourceRecord(BaseModel):
    field: str
    tool: str
    fetched_at: datetime
    from_cache: bool


class TripPlan(BaseModel):
    trip_id: str | None = None
    currency: str
    travelers: int
    start_date: date
    end_date: date
    destination: DestinationInfo
    flights: FlightsSection
    lodging: LodgingSection
    days: list[DayPlan]
    budget: Budget
    extras: list[Extra] = []
    warnings: list[PlanWarning] = []
    sources: list[SourceRecord] = []
    weather_summary: str | None = None
    generated_at: datetime
