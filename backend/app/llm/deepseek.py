"""Structured output over an OpenAI-compatible chat model using JSON output mode."""

import json
import logging
import re
from collections.abc import Callable
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from app.llm.base import LLMError, T

logger = logging.getLogger(__name__)

_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def compact_schema(schema: type[BaseModel]) -> str:
    """JSON schema without titles/descriptions/defaults noise, minified."""

    def clean(node: Any) -> Any:
        if isinstance(node, dict):
            return {
                k: clean(v)
                for k, v in node.items()
                if k not in ("title", "description", "examples")
                or (k == "title" and isinstance(v, dict))
            }
        if isinstance(node, list):
            return [clean(v) for v in node]
        return node

    return json.dumps(clean(schema.model_json_schema()), separators=(",", ":"), ensure_ascii=False)


def strip_fences(text: str) -> str:
    text = text.strip()
    m = _FENCE_RE.match(text)
    return m.group(1).strip() if m else text


def _log_usage(msg: AIMessage, thinking: bool) -> None:
    usage = getattr(msg, "usage_metadata", None)
    if usage:
        logger.debug("llm usage thinking=%s %s", thinking, usage)


class JsonModeStructuredLLM:
    def __init__(self, chat_factory: Callable[[bool], BaseChatModel]) -> None:
        self._chat_factory = chat_factory

    async def generate(
        self, schema: type[T], system: str, user: str, *, thinking: bool = False
    ) -> T:
        model = self._chat_factory(thinking).bind(response_format={"type": "json_object"})
        full_system = (
            f"{system}\n\nRespond ONLY with a single valid json object (no prose, no markdown) "
            f"matching this JSON Schema:\n{compact_schema(schema)}"
        )
        messages: list = [SystemMessage(full_system), HumanMessage(user)]
        last_error = ""
        for attempt in range(2):
            msg = await model.ainvoke(messages)
            _log_usage(msg, thinking)
            content = msg.content if isinstance(msg.content, str) else json.dumps(msg.content)
            raw = strip_fences(content)
            try:
                if not raw:
                    raise ValueError("empty response")
                return schema.model_validate_json(raw)
            except (ValidationError, ValueError) as exc:
                last_error = str(exc)[:1500]
                logger.debug("structured output invalid (attempt %d): %s", attempt + 1, last_error)
                messages = [
                    *messages,
                    AIMessage(content or "(empty)"),
                    HumanMessage(
                        "Your previous json was invalid. Fix it and return the complete corrected "
                        f"json object only. Error:\n{last_error}"
                    ),
                ]
        raise LLMError(f"Invalid structured output for {schema.__name__}: {last_error}")
