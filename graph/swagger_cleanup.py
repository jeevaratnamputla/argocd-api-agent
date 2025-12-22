# graph/swagger_cleanup.py
from __future__ import annotations

from typing import Any, Dict, TypedDict


class GraphState(TypedDict, total=False):
    # Swagger-api-getter outputs into state["output"]
    output: Dict[str, Any]


def swagger_drop_body_if_get(state: GraphState) -> GraphState:
    """
    n8n 'Code' node after Swagger-api-getter:
    If output.method is GET, remove output.body.
    """
    output = dict(state.get("output") or {})
    method = (output.get("method") or "").upper()

    if method == "GET":
        output.pop("body", None)

    return {"output": output}
