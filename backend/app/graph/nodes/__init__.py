"""Graph nodes. Tools and the LLM are injected through closures (make_* factories)."""

from app.graph.nodes.budget_node import budget_allocator
from app.graph.nodes.destinations import choose_destination, make_resolve, make_suggest
from app.graph.nodes.extract import make_extract
from app.graph.nodes.itinerary import make_itinerary
from app.graph.nodes.search import make_parallel_search, make_pick_dates

__all__ = [
    "budget_allocator",
    "choose_destination",
    "make_extract",
    "make_itinerary",
    "make_parallel_search",
    "make_pick_dates",
    "make_resolve",
    "make_suggest",
]
