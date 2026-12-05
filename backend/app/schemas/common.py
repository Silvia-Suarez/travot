from pydantic import BaseModel


class CityRef(BaseModel):
    name: str
    country: str
    country_code: str
    admin1: str | None = None
    lat: float
    lon: float
    timezone: str | None = None
