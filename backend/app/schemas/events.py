from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.destination import DestinationOption
from app.schemas.trip_plan import TripPlan


class ProgressEvent(BaseModel):
    type: Literal["progress"] = "progress"
    step: Literal[
        "airports", "flights", "lodging", "context", "budget", "itinerary", "destinations", "refine"
    ]
    message: str
    status: Literal["started", "done", "failed"]


class ChooseDestinationEvent(BaseModel):
    type: Literal["choose_destination"] = "choose_destination"
    options: list[DestinationOption]


class WarningEvent(BaseModel):
    type: Literal["warning"] = "warning"
    message: str


class ResultEvent(BaseModel):
    type: Literal["result"] = "result"
    plan: TripPlan


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    code: str
    message: str


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"


Event = Annotated[
    ProgressEvent | ChooseDestinationEvent | WarningEvent | ResultEvent | ErrorEvent | DoneEvent,
    Field(discriminator="type"),
]


def to_sse(event: Event) -> dict[str, str]:
    """Convert an event to the dict sse-starlette expects: {event, data(json)}.

    For "result" the data is the TripPlan JSON itself; otherwise the payload without "type".
    """
    if isinstance(event, ResultEvent):
        data = event.plan.model_dump_json()
    else:
        data = event.model_dump_json(exclude={"type"})
    return {"event": event.type, "data": data}
