from app.config import get_settings
from app.tools.base import Tools
from app.tools.fakes import FakeTools


def get_tools() -> Tools:
    if get_settings().TOOLS_MODE == "fake":
        return FakeTools()
    raise NotImplementedError("TODO(s1)")
