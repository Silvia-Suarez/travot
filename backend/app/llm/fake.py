from collections.abc import Callable

from pydantic import BaseModel

from app.llm.base import LLMError, T


class FakeStructuredLLM:
    """Deterministic StructuredLLM for tests and the offline CLI."""

    def __init__(
        self,
        responses: dict[type[BaseModel], BaseModel | Callable[[str, str], BaseModel]],
    ) -> None:
        self.responses = responses
        self.calls: list[tuple[type[BaseModel], bool]] = []

    async def generate(
        self, schema: type[T], system: str, user: str, *, thinking: bool = False
    ) -> T:
        self.calls.append((schema, thinking))
        if schema not in self.responses:
            raise LLMError(f"FakeStructuredLLM: no response registered for {schema.__name__}")
        response = self.responses[schema]
        if callable(response) and not isinstance(response, BaseModel):
            response = response(system, user)
        return response  # type: ignore[return-value]
