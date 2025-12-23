# graph/build_browser_request.py
from __future__ import annotations

from typing import Any, Dict, TypedDict
from urllib.parse import quote


class GraphState(TypedDict, total=False):
    # From swagger_cleanup (Swagger-api-getter + drop-body-if-get)
    output: Dict[str, Any]

    # From get-api tool enrichment (if you store it somewhere later)
    # (Optional) api_details: Dict[str, Any]

    browser_request: Dict[str, Any]


def build_browser_request(state: GraphState) -> GraphState:
    """
    Converts swagger output into a browser-executable request payload.
    The browser will execute it; server should not.
    """
    out = dict(state.get("output") or {})
    method = (out.get("method") or "GET").upper()
    url = out.get("url") or ""
    body = out.get("body", None)  # might be absent for GET because of swagger_cleanup
    comment = out.get("comment", "")
    should_run = bool(out.get("shouldRun", False))

    # For browser execution, headers typically include auth token (if UI has it)
    # We do NOT inject secrets server-side here.
    headers: Dict[str, Any] = {
        "accept": "application/json",
        "content-type": "application/json",
        # "authorization": "Bearer <token>"  # UI should fill
    }

    return {
        "browser_request": {
            "shouldRun": should_run,
            "comment": comment,
            "method": method,
            "url": url,          # relative path; UI can prefix with ARGOCD_BASE_URL
            "headers": headers,  # UI fills auth
            "body": body if method != "GET" else None,
            "notes": [
                "Execute this request in the browser (fetch/XHR).",
                "Prefix `url` with your Argo CD base URL.",
                "Fill `authorization` header in UI (Bearer token) if needed.",
            ],
        }
    }
