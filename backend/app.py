# app.py
from __future__ import annotations

import json
import logging
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from graph.graph import build_graph

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("argocd-api-agent")

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # Local development
        "http://localhost:8080",  # ArgoCD default port
        # Add your ArgoCD domain here, e.g., "https://argocd.yourdomain.com"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

compiled_graph = build_graph()


def _safe_truncate(s: str, n: int = 4096) -> str:
    if len(s) <= n:
        return s
    return s[:n] + f"... [truncated, total={len(s)} chars]"


def _extract_agent_text(out: Any) -> str:
    """
    Your graph sometimes returns:
      - {"http_response": {"type":"text","response":"..."}}
      - {"response": {"type":"text","response":"..."}}
      - {"type":"text","response":"..."}
      - plain string
    Normalize all into a text string.
    """
    if out is None:
        return "No response produced by the agent."

    # If graph returned the whole state dict, prefer http_response/response
    if isinstance(out, dict):
        if isinstance(out.get("http_response"), dict):
            hr = out["http_response"]
            if isinstance(hr.get("response"), str):
                return hr["response"]

        if isinstance(out.get("response"), dict):
            r = out["response"]
            if isinstance(r.get("response"), str):
                return r["response"]

        # Direct response shape
        if isinstance(out.get("response"), str):
            return out["response"]

    if isinstance(out, str):
        return out

    return "No response produced by the agent."


@app.post("/webhook")
async def webhook(request: Request) -> JSONResponse:
    hdrs = {k: v for k, v in request.headers.items()}
    #log.info("=== /webhook request headers === %s", hdrs)

    raw = await request.body()
    raw_text = raw.decode("utf-8", errors="replace")
    #log.info("=== /webhook raw body (utf-8, truncated) ===\n%s", _safe_truncate(raw_text))

    try:
        body = json.loads(raw_text) if raw_text.strip() else {}
    except Exception as e:
        log.exception("JSON parse failed: %s", e)
        return JSONResponse(
            status_code=400,
            content={
                "output": {
                    "comment": "Invalid JSON payload received by backend.",
                    "error": str(e),
                }
            },
        )

    #log.info("=== /webhook parsed JSON payload ===\n%s", json.dumps(body, indent=2)[:8192])

    # Invoke the graph
    graph_out = compiled_graph.invoke({"body": body})

    # Logging
    try:
        log.info("=== graph output keys === %s", list(graph_out.keys()) if isinstance(graph_out, dict) else type(graph_out))
        log.info("=== graph output (truncated) ===\n%s", _safe_truncate(json.dumps(graph_out, indent=2, default=str)))
    except Exception:
        log.info("=== graph output (non-serializable) === %r", graph_out)

    # ✅ Wrap into UI extension's expected schema
    #text = _extract_agent_text(graph_out)
    text = _extract_agent_text(graph_out.get("output") if isinstance(graph_out, dict) else graph_out)


    log.error(
    "APP DEBUG: graph_out.output=%s | extracted_text=%r",
    json.dumps(graph_out.get("output"), indent=2, default=str) if isinstance(graph_out, dict) else None,
    text,
)

    # ui_payload = {
    #     "output": {
    #         "comment": text,
    #         # optional fields the UI can act on:
    #         # "shouldRun": False,
    #         # "url": "",
    #         # "method": "",
    #         # "body": None,
    #     }
    # }

    payload_output = graph_out.get("output") if isinstance(graph_out, dict) else None
    if isinstance(payload_output, dict):
        ui_payload = {"output": payload_output}
    else:
        ui_payload = {"output": {"comment": _extract_agent_text(graph_out)}}


    log.info("=== returning to UI ===\n%s", _safe_truncate(json.dumps(ui_payload, indent=2)))
    #log.error("FINAL HTTP RESPONSE BEING RETURNED: %s", json.dumps(ui_payload, indent=2, default=str))

    return JSONResponse(content=ui_payload)
