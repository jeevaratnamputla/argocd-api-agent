# tools/get_api_from_path_method.py
from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, Optional

import requests
from langchain_core.tools import tool

SWAGGER_URL_DEFAULT = (
    "https://raw.githubusercontent.com/gopaljayanthi/docs-for-llm/refs/heads/master/"
    "argocd/argocd-applicatioservice-swagger.json"
)

# Optional local swagger file (set this env var if you want offline)
# Example: ARGOCD_SWAGGER_FILE=C:\Users\dell\argocd-api-agent\swagger.json
SWAGGER_FILE_ENV = "ARGOCD_SWAGGER_FILE"

CACHE_TTL_SECONDS = int(os.getenv("ARGOCD_SWAGGER_CACHE_TTL", "3600"))

_CACHE: Dict[str, Any] = {
    "ts": 0.0,
    "paths": None,  # swagger["paths"]
}


def load_local_swagger() -> Dict[str, Any]:
    """
    Loads a local swagger JSON file if ARGOCD_SWAGGER_FILE is set and exists.
    Returns {} if not available.
    """
    path = os.getenv(SWAGGER_FILE_ENV)
    if not path:
        return {}
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _fetch_swagger_paths(swagger_url: str) -> Dict[str, Any]:
    """
    Return swagger["paths"] with caching.
    Prefers local swagger file if provided; otherwise fetches from URL.
    """
    now = time.time()
    if _CACHE["paths"] is not None and (now - float(_CACHE["ts"])) < CACHE_TTL_SECONDS:
        return _CACHE["paths"]

    swagger: Dict[str, Any] = {}

    local = load_local_swagger()
    if isinstance(local, dict) and local:
        swagger = local
    else:
        resp = requests.get(swagger_url, timeout=30)
        resp.raise_for_status()
        swagger = resp.json()

    paths = swagger.get("paths") or {}
    if not isinstance(paths, dict):
        paths = {}

    _CACHE["paths"] = paths
    _CACHE["ts"] = now
    return paths


def get_api_raw(
    *,
    path: str,
    method: str,
    summary: Optional[str] = None,
    swagger_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Normal callable helper (easy to unit test).
    """
    if not path or not method:
        return {
            "error": "Missing required fields",
            "required": ["path", "method"],
            "got": {"path": path, "method": method},
        }

    url = swagger_url or os.getenv("ARGOCD_SWAGGER_URL", SWAGGER_URL_DEFAULT)
    raw_paths = _fetch_swagger_paths(url)

    m = (method or "").lower()
    if raw_paths.get(path) and isinstance(raw_paths[path], dict) and raw_paths[path].get(m):
        operation = raw_paths[path][m]
        op_summary = operation.get("summary") or summary

        return {
            "path": path,
            "method": m.upper(),
            "summary": op_summary,
            "parameters": (operation.get("parameters") or []),
            "definition": operation,
        }

    return {
        "path": path,
        "method": m.upper() if m else None,
        "error": "Path or method not found in paths object",
        "availableMethodsForPath": list((raw_paths.get(path) or {}).keys()),
    }


@tool("get_api")
def get_api(
    query: Optional[str] = None,
    path: Optional[str] = None,
    method: Optional[str] = None,
    summary: Optional[str] = None,
    swagger_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Tool wrapper used by LangChain/LangGraph.

    Supports TWO input styles:

    1) New style (your swagger_api_getter now):
       get_api.invoke({"path": "...", "method": "GET"})

    2) Old n8n style:
       get_api.invoke({"query": "{\"path\":\"...\",\"method\":\"GET\"}"})
    """
    # Old style: query is a JSON string
    if query and (not path and not method):
        try:
            obj = json.loads(query)
            path = obj.get("path")
            method = obj.get("method")
            summary = obj.get("summary") or summary
        except Exception:
            return {"error": "Invalid JSON in query", "raw": query}

    if not path or not method:
        return {
            "error": "Missing required fields",
            "required": ["path", "method"],
            "got": {"query": query, "path": path, "method": method, "summary": summary},
        }

    return get_api_raw(path=path, method=method, summary=summary, swagger_url=swagger_url)
