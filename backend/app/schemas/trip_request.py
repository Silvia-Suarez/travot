from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import CityRef

PlaceType = Literal["playa", "montana", "ciudad", "naturaleza", "nieve", "pueblo", "historico"]
Spending = Literal["economico", "balanceado", "premium"]
LodgingType = Literal["all_inclusive", "hotel", "hostal", "alquiler_vacacional"]
TravelStyle = Literal["tranquilo", "aventurero", "turista", "historico"]


class FixedDates(BaseModel):
    mode: Literal["fixed"] = "fixed"
    departure_date: date
    return_date: date

    @model_validator(mode="after")
    def _check_order(self):
        if self.return_date <= self.departure_date:
            raise ValueError("return_date must be after departure_date")
        return self


class FlexibleDates(BaseModel):
    mode: Literal["flexible"] = "flexible"
    window_start: date
    window_end: date
    duration_days: int = Field(ge=1, le=30)

    @model_validator(mode="after")
    def _check_order(self):
        if self.window_end < self.window_start:
            raise ValueError("window_end must not be before window_start")
        return self


class FixedDestination(BaseModel):
    mode: Literal["fixed"] = "fixed"
    cities: list[CityRef] = Field(min_length=1)


class DestinationByType(BaseModel):
    mode: Literal["type"] = "type"
    place_types: list[PlaceType] = Field(min_length=1)
    scope: Literal["nacional", "internacional", "continente"] | None = None


Dates = Annotated[FixedDates | FlexibleDates, Field(discriminator="mode")]
Destination = Annotated[FixedDestination | DestinationByType, Field(discriminator="mode")]


class FoodPreferences(BaseModel):
    likes: list[str] = []
    exclusions: list[str] = []


class MealPlan(BaseModel):
    per_day: int = Field(default=3, ge=1, le=6)
    duration_min: Literal[15, 30, 45, 60, 90] = 60


class TripRequest(BaseModel):
    origin: CityRef
    currency: str = Field(default="COP", pattern=r"^[A-Z]{3}$")
    budget_total: float = Field(gt=0)
    spending: Spending
    dates: Dates
    destination: Destination
    travelers: int = Field(ge=1, le=9)
    lodging_types: list[LodgingType] = Field(min_length=1)
    allergens: list[str] = []
    food: FoodPreferences = Field(default_factory=FoodPreferences)
    meals: MealPlan = Field(default_factory=MealPlan)
    travel_styles: list[TravelStyle] = Field(min_length=1, max_length=2)
    include_extras: bool = False
