# graph/api_output_analyzer.py
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from langchain_openai import ChatOpenAI
from graph.state import GraphState

log = logging.getLogger("argocd-api-agent")


def _get(d: Dict[str, Any], path: List[str], default=None):
    cur: Any = d
    for p in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(p)
    return cur if cur is not None else default


def _compact_status_for_llm(status: Dict[str, Any]) -> Dict[str, Any]:
    """
    Keep only the important bits so the prompt is short and deterministic.
    """
    resources = status.get("resources") or []
    conditions = status.get("conditions") or []
    op_state = status.get("operationState") or {}

    # Pull top failing condition message (if any)
    condition_msgs = []
    for c in conditions:
        if isinstance(c, dict):
            t = c.get("type")
            m = c.get("message")
            if m:
                condition_msgs.append({"type": t, "message": m})

    # Pull syncResult failures (if any)
    sync_result_resources = _get(op_state, ["syncResult", "resources"], default=[])
    failures = []
    if isinstance(sync_result_resources, list):
        for r in sync_result_resources:
            if not isinstance(r, dict):
                continue
            if r.get("status") in ("SyncFailed", "Failed") or (r.get("message") or "").strip():
                failures.append(
                    {
                        "kind": r.get("kind"),
                        "name": r.get("name"),
                        "namespace": r.get("namespace"),
                        "status": r.get("status"),
                        "message": r.get("message"),
                    }
                )

    compact = {
        "sync": status.get("sync"),
        "health": status.get("health"),
        "resources": resources[:10],  # cap
        "conditions": condition_msgs[:5],
        "operationState": {
            "phase": op_state.get("phase"),
            "message": op_state.get("message"),
            "syncResult_failures": failures[:5],
        },
    }
    return compact


def api_output_analyzer(state: GraphState) -> GraphState:
    """
    This node is used in two situations:
    1) UI POST includes appData.status (no API output yet) -> analyze status directly (your current case)
    2) UI POST includes appData.apiOutput/apiResult/etc (browser round-trip) -> analyze that output
    """
    body = state.get("body") or {}
    app_data = body.get("appData") or {}
    status = app_data.get("status") or {}

    log.info("=== ENTER api_output_analyzer ===")
    log.info("Incoming state keys: %s", list(state.keys()))
    log.info("Body keys: %s", list(body.keys()))
    log.info("appData type: %s", type(app_data).__name__)
    if isinstance(app_data, dict):
        log.info("appData keys: %s", list(app_data.keys()))

    # Detect "round-trip API output" keys (optional future path)
    api_payload = None
    if isinstance(app_data, dict):
        for k in ("apiOutput", "apiResult", "result", "lastApiResponse", "response"):
            if app_data.get(k) is not None:
                api_payload = app_data.get(k)
                log.info("Detected round-trip API payload under key: %s", k)
                break

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

    # Case A: analyze returned API output
    if api_payload is not None:
        prompt = f"""You are Argonaut, an Argo CD troubleshooting assistant.

User question:
{state.get("message","")}

The UI/browser executed an API call and returned this output (JSON or text):
{api_payload}

Task:
- Explain what the output indicates.
- If there's an error, summarize the root cause and suggest concrete next steps.
Keep it concise and actionable.
"""
        answer = llm.invoke(prompt).content
        http_response = {"type": "text", "response": answer}
        log.info("=== EXIT api_output_analyzer (round-trip) ===")
        return {**state, "response": http_response, "http_response": http_response}

    # Case B: analyze app status directly (your current case)
    if not isinstance(status, dict) or not status:
        answer = "I did not receive appData.status from Argo CD UI, so I can't analyze the application."
        http_response = {"type": "text", "response": answer}
        log.info("=== EXIT api_output_analyzer (no-status) ===")
        return {**state, "response": http_response, "http_response": http_response}

    compact = _compact_status_for_llm(status)

    prompt = f"""You are Argonaut, an Argo CD troubleshooting assistant.

User question:
{state.get("message","")}

Application:
{body.get("application")}

Here is the Argo CD application status (trimmed JSON):
{compact}

Task:
- Identify what is wrong with the application (root cause).
- Quote the most important error detail (not the whole blob).
- Give 2-4 concrete remediation steps.
Return a short answer suitable for a UI chat bubble.
"""
    answer = llm.invoke(prompt).content

    # IMPORTANT: return shape used by your app.py
    http_response = {"type": "text", "response": answer}

    log.info("=== EXIT api_output_analyzer (status) ===")
    return {**state, "response": http_response, "http_response": http_response}
