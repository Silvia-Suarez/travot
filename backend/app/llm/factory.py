from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.llm.base import LLMError, StructuredLLM
from app.llm.fake import FakeStructuredLLM


def get_chat_model(thinking: bool = False) -> BaseChatModel:
    """Chat model for the configured provider. Thinking only for final synthesis."""
    s = get_settings()
    if s.LLM_PROVIDER == "deepseek":
        if not s.DEEPSEEK_API_KEY:
            raise LLMError("DEEPSEEK_API_KEY is not set (required when LLM_PROVIDER=deepseek)")
        kwargs: dict = {
            "extra_body": {"thinking": {"type": "enabled" if thinking else "disabled"}},
            "timeout": 90 if thinking else 30,
            "max_tokens": 16000 if thinking else 6000,
        }
        if not thinking:  # temperature has no effect in thinking mode
            kwargs["temperature"] = 0.3
        return ChatOpenAI(
            model=s.LLM_MODEL,
            base_url=s.DEEPSEEK_BASE_URL,
            api_key=s.DEEPSEEK_API_KEY,
            max_retries=1,
            **kwargs,
        )
    return init_chat_model(s.LLM_MODEL, model_provider=s.LLM_PROVIDER)


def get_structured_llm() -> StructuredLLM:
    if get_settings().LLM_PROVIDER == "fake":
        return FakeStructuredLLM({})
    from app.llm.deepseek import JsonModeStructuredLLM

    # Fail fast with a clear error when credentials are missing.
    get_chat_model(False)
    return JsonModeStructuredLLM(get_chat_model)
