"""Graph builder.

Tools and the LLM are injected via closures (nodes are created by make_* factories), so the
compiled graph holds no global state and tests can pass fakes. Nodes read/write only JSON-able
dicts in TripState.

START -> extract_and_validate -> [type: suggest_destinations -> choose_destination (interrupt)]
      -> resolve_destination -> [flexible: pick_dates] -> parallel_search -> budget_allocator
      -> itinerary_synthesizer -> END
"""

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from app.graph import nodes
from app.graph.state import TripState
from app.llm.base import StructuredLLM
from app.tools.base import Tools


def _after_extract(state: TripState) -> str:
    return (
        "suggest_destinations"
        if state["request"]["destination"]["mode"] == "type"
        else "resolve_destination"
    )


def _after_resolve(state: TripState) -> str:
    return "pick_dates" if state["request"]["dates"]["mode"] == "flexible" else "parallel_search"


def build_graph(tools: Tools, llm: StructuredLLM, checkpointer: BaseCheckpointSaver):
    g = StateGraph(TripState)
    g.add_node("extract_and_validate", nodes.make_extract(tools))
    g.add_node("suggest_destinations", nodes.make_suggest(llm))
    g.add_node("choose_destination", nodes.choose_destination)
    g.add_node("resolve_destination", nodes.make_resolve(tools))
    g.add_node("pick_dates", nodes.make_pick_dates(tools))
    g.add_node("parallel_search", nodes.make_parallel_search(tools))
    g.add_node("budget_allocator", nodes.budget_allocator)
    g.add_node("itinerary_synthesizer", nodes.make_itinerary(llm))

    g.add_edge(START, "extract_and_validate")
    g.add_conditional_edges(
        "extract_and_validate",
        _after_extract,
        ["suggest_destinations", "resolve_destination"],
    )
    g.add_edge("suggest_destinations", "choose_destination")
    g.add_edge("choose_destination", "resolve_destination")
    g.add_conditional_edges(
        "resolve_destination", _after_resolve, ["pick_dates", "parallel_search"]
    )
    g.add_edge("pick_dates", "parallel_search")
    g.add_edge("parallel_search", "budget_allocator")
    g.add_edge("budget_allocator", "itinerary_synthesizer")
    g.add_edge("itinerary_synthesizer", END)
    return g.compile(checkpointer=checkpointer)
