import logging
from graph.state import GraphState

logger = logging.getLogger("argocd-api-agent")

def normalize_webhook_input(state: GraphState) -> GraphState:
    body = state.get("body") or {}
    msg = body.get("message")

    # copy normalized fields into top-level state
    out = {
        **state,
        "message": msg,
        "sessionId": body.get("application") or body.get("sessionId"),
        "status": (body.get("appData") or {}).get("status"),
        "spec": (body.get("appData") or {}).get("spec"),
        "myNameIs": "Argonaut",
    }
    logger.info("normalize_webhook_input: message=%r sessionId=%r", out.get("message"), out.get("sessionId"))
    return out
