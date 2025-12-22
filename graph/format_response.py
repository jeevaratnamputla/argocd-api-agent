# graph/format_response.py
from __future__ import annotations

import logging
from typing import Any, Dict

from graph.state import GraphState

log = logging.getLogger("argocd-api-agent")


def format_response(state: GraphState) -> GraphState:
    """
    UI contract expected by your JS extension:
      - backend returns JSON with top-level key: "output"
      - and output.comment is shown in chat

    So we ALWAYS return:
      { "output": {...} }
    """

    # 1) If a previous node already produced an output dict, DO NOT overwrite it.
    out = state.get("output")
    if isinstance(out, dict) and out:
        # Normalize to ensure 'comment' exists (UI uses out.comment)
        if "comment" not in out:
            out = {**out, "comment": "OK"}
        return {**state, "output": out}

    # 2) If a previous node produced a simple 'response' string, wrap it into output.comment
    resp = state.get("response")
    if isinstance(resp, str) and resp.strip():
        return {**state, "output": {"comment": resp.strip()}}

    # 3) If http_response is already in correct shape, preserve it (optional)
    http_resp = state.get("http_response")
    if isinstance(http_resp, dict) and http_resp.get("output"):
        return {**state, "output": http_resp["output"]}

    # 4) Fallback only when truly nothing exists
    return {**state, "output": {"comment": "No response produced by the agent."}}
