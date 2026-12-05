from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Raised when the LLM cannot produce a valid structured response."""


class StructuredLLM(Protocol):
    async def generate(
        self, schema: type[T], system: str, user: str, *, thinking: bool = False
    ) -> T: ...
