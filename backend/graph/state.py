# graph/state.py
from __future__ import annotations

from typing import Any, Dict, TypedDict


class GraphState(TypedDict, total=False):
    body: Dict[str, Any]
    myNameIs: str
    sessionId: str
    message: str
    status: Dict[str, Any]
    spec: Dict[str, Any]

    router_output: Dict[str, Any]   # <-- add this
    output: Dict[str, Any]          # swagger output ONLY
    response: str
    http_response: Dict[str, Any]
