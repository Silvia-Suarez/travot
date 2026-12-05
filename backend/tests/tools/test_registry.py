from app.config import Settings
from app.services.cache import InMemoryCacheStore
from app.services.quota import InMemoryUsageStore
from app.tools.base import Tools
from app.tools.registry import RealTools


def test_real_tools_satisfy_protocol() -> None:
    tools = RealTools(
        Settings(TOOLS_MODE="real", SERPAPI_API_KEY=None),
        cache_store=InMemoryCacheStore(),
        usage_store=InMemoryUsageStore(),
    )
    assert isinstance(tools, Tools)
    assert tools.quota.monthly_cap == 225 and tools.quota.hourly_cap == 45
