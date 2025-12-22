# graph/session.py
from __future__ import annotations

from typing import Any, Dict, TypedDict


class GraphState(TypedDict, total=False):
    myNameIs: str
    sessionId: str
    message: str
    status: Dict[str, Any]


def add_sessionId(state: GraphState) -> GraphState:
    return {
        **state,
        "myNameIs": "Argonaut",
        "sessionId": state.get("sessionId", ""),
        "message": state.get("message") or "analyze this application",
        "status": state.get("status") or {"given": "in previous message"},
    }
