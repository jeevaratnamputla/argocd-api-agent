# graph/http_cleanup.py
from __future__ import annotations

from typing import Any, Dict, TypedDict


class GraphState(TypedDict, total=False):
    output: Dict[str, Any]


def drop_body_if_get(state: GraphState) -> GraphState:
    """
    Equivalent of the n8n Code node after Swagger-api-getter:
    - If output.method == GET, remove output.body (or set to {}).
    """
    out = dict(state.get("output") or {})
    method = (out.get("method") or "").upper()

    if method == "GET":
        out.pop("body", None)

    return {"output": out}
