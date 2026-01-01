# graph/router.py
from typing import Literal
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from graph.state import GraphState

AgentName = Literal["argo-status-expert", "argo-api-expert", "argo-spec-expert", "argo-output-analyzer"]


class RouterDecision(BaseModel):
    agent: AgentName = Field(...)
    reason: str = Field(...)


SYSTEM_PROMPT = (
    "You are an intelligent router. Pick the single best agent.\n"
    "Agents:\n"
    "1) argo-status-expert: health, sync status, app conditions.\n"
    "2) argo-api-expert: resource manifests, logs, resource tree, API calls.\n"
    "3) argo-spec-expert: app spec (source, destination, syncPolicy).\n"
    "4) argo-output-analyzer: analyze API output returned from the browser.\n"
    "Respond only with JSON matching the schema.\n"
    "Do not suggest kubectl commands or any CLI commands.\n"
    "Reason must be brief."
)


def router_agent(state: GraphState) -> GraphState:
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0).with_structured_output(RouterDecision)

    user_text = state.get("message") or (state.get("body") or {}).get("message") or ""

    decision: RouterDecision = llm.invoke(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ]
    )

    return {**state, "router_output": decision.model_dump()}


def route_by_agent(state: GraphState) -> str:
    body = state.get("body") or {}
    app_data = body.get("appData") or {}

    print("=== ENTER route_by_agent ===")
    print("ROUTER_OUTPUT:", state.get("router_output"))
    print("APPDATA TYPE:", type(app_data))
    if isinstance(app_data, dict):
        print("APPDATA KEYS:", list(app_data.keys()))

    # Round-trip should mean: browser already executed an API call and is POSTing the result back.
    # Your UI includes `appData` even for status/spec, so DO NOT treat that as round-trip.
    round_trip_keys = ("apiOutput", "apiResult", "result", "lastApiResponse", "response")
    is_round_trip = (
        isinstance(app_data, dict)
        and any(k in app_data and app_data.get(k) is not None for k in round_trip_keys)
    )

    if is_round_trip:
        print("Routing -> api_output_analyzer (round-trip)")
        return "api_output_analyzer"

    # Otherwise, trust router decision
    agent = (state.get("router_output") or {}).get("agent", "")
    if agent == "argo-status-expert":
        print("Routing -> add_sessionId")
        return "add_sessionId"
    if agent == "argo-api-expert":
        print("Routing -> swagger_api_getter")
        return "swagger_api_getter"
    if agent == "argo-spec-expert":
        print("Routing -> argocd_app_spec_expert")
        return "argocd_app_spec_expert"

    print("Routing -> api_output_analyzer (default)")
    return "api_output_analyzer"
