"""Helpers shared by nodes: progress/warning events and tool-result bookkeeping."""

from typing import Any

from langgraph.config import get_stream_writer

from app.tools.base import ToolResult


def progress(step: str, message: str, status: str = "started") -> None:
    get_stream_writer()({"kind": "progress", "step": step, "message": message, "status": status})


def emit_warning(message: str) -> None:
    get_stream_writer()({"kind": "warning", "message": message})


def add_warning(
    bucket: list[dict[str, Any]], kind: str, message: str, *, emit: bool = True
) -> None:
    bucket.append({"kind": kind, "message": message})
    if emit:
        emit_warning(message)


def collect_result(
    field: str,
    label: str,
    res: ToolResult | None,
    warnings: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    *,
    emit: bool = True,
) -> None:
    """Record a tool result's source and any degradation/warning (never raises)."""
    if res is None:
        return
    sources.append(
        {
            "field": field,
            "tool": res.source,
            "fetched_at": res.fetched_at.isoformat(),
            "from_cache": res.from_cache,
        }
    )
    if res.warning or res.degraded:
        kind = "quota" if res.degraded else "tool_failure"
        msg = res.warning or f"{label}: resultado degradado; usa el enlace de búsqueda."
        add_warning(warnings, kind, msg, emit=emit)
    elif not res.data and field != "weather":
        add_warning(
            warnings, "tool_failure", f"No se encontraron resultados de {label}.", emit=emit
        )
