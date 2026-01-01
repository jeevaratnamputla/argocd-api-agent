# graph/graph.py
from langgraph.graph import StateGraph, START, END
from graph.format_response import format_response
from graph.state import GraphState

from graph.normalize_webhook_input import normalize_webhook_input
from graph.preload_status_descriptions import preload_status_descriptions
from graph.router import router_agent, route_by_agent

from graph.session import add_sessionId
from graph.argocd_app_status_expert import argocd_app_status_expert
from graph.argocd_app_spec_expert import argocd_app_spec_expert

from graph.swagger_api_getter import swagger_api_getter
from graph.swagger_cleanup import swagger_drop_body_if_get
from graph.build_browser_request import build_browser_request

from graph.api_output_analyzer import api_output_analyzer


def build_graph():
    g = StateGraph(GraphState)

    # --- Entry ---
    g.add_node("normalize_webhook_input", normalize_webhook_input)
    g.add_node("preload_status_descriptions", preload_status_descriptions)
    g.add_node("router_agent", router_agent)

    g.add_edge(START, "normalize_webhook_input")
    g.add_edge("normalize_webhook_input", "preload_status_descriptions")
    g.add_edge("preload_status_descriptions", "router_agent")

    # --- Status path ---
    g.add_node("add_sessionId", add_sessionId)
    g.add_node("argocd_app_status_expert", argocd_app_status_expert)
    g.add_node("argocd_app_spec_expert", argocd_app_spec_expert)

    g.add_edge("add_sessionId", "argocd_app_status_expert")
    g.add_edge("argocd_app_status_expert", END)
    g.add_edge("argocd_app_spec_expert", END)

    # --- Swagger path ---
    g.add_node("swagger_api_getter", swagger_api_getter)
    g.add_node("swagger_cleanup", swagger_drop_body_if_get)
    g.add_node("build_browser_request", build_browser_request)

    # g.add_edge("swagger_api_getter", "swagger_cleanup")
    # g.add_edge("swagger_cleanup", "build_browser_request")
    # g.add_edge("build_browser_request", END)

    # swagger path (NEW)
    g.add_node("format_response", format_response)
    g.add_edge("swagger_api_getter", "format_response")
    g.add_edge("format_response", END)

    # --- Analyzer path (THIS IS YOUR CURRENT FLOW) ---
    g.add_node("api_output_analyzer", api_output_analyzer)
    g.add_edge("api_output_analyzer", END)

    # --- Router ---
    g.add_conditional_edges("router_agent", route_by_agent)

    return g.compile()
# graph/graph.py
from langgraph.graph import StateGraph, START, END
from graph.state import GraphState

from graph.normalize_webhook_input import normalize_webhook_input
from graph.preload_status_descriptions import preload_status_descriptions
from graph.router import router_agent, route_by_agent

from graph.session import add_sessionId
from graph.argocd_app_status_expert import argocd_app_status_expert
from graph.argocd_app_spec_expert import argocd_app_spec_expert

from graph.swagger_api_getter import swagger_api_getter
from graph.api_output_analyzer import api_output_analyzer


def build_graph():
    g = StateGraph(GraphState)

    # --- Entry ---
    g.add_node("normalize_webhook_input", normalize_webhook_input)
    g.add_node("preload_status_descriptions", preload_status_descriptions)
    g.add_node("router_agent", router_agent)

    g.add_edge(START, "normalize_webhook_input")
    g.add_edge("normalize_webhook_input", "preload_status_descriptions")
    g.add_edge("preload_status_descriptions", "router_agent")

    # --- Status path ---
    g.add_node("add_sessionId", add_sessionId)
    g.add_node("argocd_app_status_expert", argocd_app_status_expert)
    g.add_node("argocd_app_spec_expert", argocd_app_spec_expert)

    g.add_edge("add_sessionId", "argocd_app_status_expert")
    g.add_edge("argocd_app_status_expert", END)
    g.add_edge("argocd_app_spec_expert", END)

    # --- Swagger path ---
    g.add_node("swagger_api_getter", swagger_api_getter)
    g.add_edge("swagger_api_getter", END)

    # --- Analyzer path ---
    g.add_node("api_output_analyzer", api_output_analyzer)
    g.add_edge("api_output_analyzer", END)

    # --- Router ---
    g.add_conditional_edges("router_agent", route_by_agent)

    return g.compile()
