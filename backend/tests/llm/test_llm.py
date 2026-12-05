import json

import httpx
import pytest
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.config import get_settings
from app.llm import FakeStructuredLLM, factory, get_structured_llm
from app.llm.base import LLMError
from app.llm.deepseek import JsonModeStructuredLLM, compact_schema, strip_fences
from app.llm.factory import get_chat_model


class Out(BaseModel):
    city: str
    days: int


class Other(BaseModel):
    x: int


class ScriptedChat:
    """Minimal chat model stand-in returning scripted contents."""

    def __init__(self, contents: list[str]) -> None:
        self.contents = list(contents)
        self.seen: list[list] = []

    def bind(self, **_kw):
        return self

    async def ainvoke(self, messages):
        self.seen.append(list(messages))
        return AIMessage(content=self.contents.pop(0))


def make(contents):
    chat = ScriptedChat(contents)
    return JsonModeStructuredLLM(lambda thinking: chat), chat


async def test_happy_path():
    llm, chat = make(['{"city":"Cusco","days":3}'])
    out = await llm.generate(Out, "sys", "user")
    assert out == Out(city="Cusco", days=3)
    assert "json" in chat.seen[0][0].content.lower()


async def test_code_fence_stripping():
    llm, _ = make(['```json\n{"city":"Lima","days":2}\n```'])
    assert (await llm.generate(Out, "s", "u")).city == "Lima"
    assert strip_fences('```\n{"a":1}\n```') == '{"a":1}'


async def test_repair_retry_then_success():
    llm, chat = make(["not json", '{"city":"Quito","days":1}'])
    out = await llm.generate(Out, "s", "u")
    assert out.city == "Quito"
    assert len(chat.seen) == 2
    assert "invalid" in chat.seen[1][-1].content.lower()


async def test_empty_then_fails():
    llm, chat = make(["", "   "])
    with pytest.raises(LLMError):
        await llm.generate(Out, "s", "u")
    assert len(chat.seen) == 2


def test_compact_schema_has_no_titles():
    s = compact_schema(Out)
    assert "title" not in s and "city" in s


@pytest.fixture
def deepseek_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("LLM_MODEL", "deepseek-flash")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.parametrize("thinking", [False, True])
async def test_thinking_flag_reaches_request(deepseek_env, monkeypatch, thinking):
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "id": "x",
                "object": "chat.completion",
                "created": 0,
                "model": "deepseek-flash",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": '{"city":"A","days":1}'},
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    class MockedChatOpenAI(ChatOpenAI):
        def __init__(self, **kw):
            super().__init__(
                http_async_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)), **kw
            )

    monkeypatch.setattr(factory, "ChatOpenAI", MockedChatOpenAI)
    out = await get_structured_llm().generate(Out, "sys", "usr", thinking=thinking)
    assert out.city == "A"
    body = json.loads(requests[0].content)
    assert body["thinking"] == {"type": "enabled" if thinking else "disabled"}
    assert body["response_format"] == {"type": "json_object"}
    assert body["model"] == "deepseek-flash"
    assert ("temperature" in body) is (not thinking)


def test_missing_api_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    get_settings.cache_clear()
    try:
        with pytest.raises(LLMError):
            get_chat_model()
    finally:
        get_settings.cache_clear()


async def test_fake_records_calls_and_callable():
    fake = FakeStructuredLLM({Out: Out(city="X", days=1), Other: lambda s, u: Other(x=len(u))})
    assert (await fake.generate(Out, "s", "u")).city == "X"
    assert (await fake.generate(Other, "s", "abcd", thinking=True)).x == 4
    assert fake.calls == [(Out, False), (Other, True)]
    with pytest.raises(LLMError):
        await FakeStructuredLLM({}).generate(Out, "s", "u")


def test_fake_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    get_settings.cache_clear()
    try:
        assert isinstance(get_structured_llm(), FakeStructuredLLM)
    finally:
        get_settings.cache_clear()
