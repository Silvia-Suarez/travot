from pydantic import BaseModel


class DestinationOption(BaseModel):
    id: str
    city: str
    country: str
    country_code: str
    lat: float | None = None
    lon: float | None = None
    why: str
    estimated_cost: float
    currency: str
    approx_weather: str
