# tools/get_field_from_crd.py
from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional

import requests
from langchain_core.tools import tool

DEFAULT_CRD_URL = (
    "https://raw.githubusercontent.com/gopaljayanthi/docs-for-llm/refs/heads/master/"
    "argocd/compressed-argocd-app-crd-without-last-applied-configuration.json"
)

# Simple in-memory cache to avoid downloading every call
_CACHE: Dict[str, Any] = {
    "ts": 0.0,
    "crd_json": None,
}

CACHE_TTL_SECONDS = int(os.getenv("ARGOCD_CRD_CACHE_TTL", "3600"))  # 1 hour by default


def _fetch_crd_json(url: str) -> Dict[str, Any]:
    now = time.time()
    if _CACHE["crd_json"] is not None and (now - float(_CACHE["ts"])) < CACHE_TTL_SECONDS:
        return _CACHE["crd_json"]

    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    _CACHE["crd_json"] = data
    _CACHE["ts"] = now
    return data


def _get_schema_from_crd(crd: Dict[str, Any]) -> Dict[str, Any]:
    # mirrors: $json.spec.versions[0].schema  :contentReference[oaicite:4]{index=4}
    versions = (((crd.get("spec") or {}).get("versions")) or [])
    if not versions:
        raise ValueError("CRD JSON missing spec.versions")
    schema = (versions[0].get("schema") or {})
    if not schema:
        raise ValueError("CRD JSON missing spec.versions[0].schema")
    return schema


def _traverse_openapi_schema(schema: Dict[str, Any], path: str) -> Any:
    """
    Port of the n8n JS getField() function. :contentReference[oaicite:5]{index=5}
    Starts from schema.openAPIV3Schema.properties and follows dot-separated fields.
    Supports:
      - objects via "properties"
      - arrays via "items"
    """
    parts = [p for p in (path or "").split(".") if p]
    current = ((schema.get("openAPIV3Schema") or {}).get("properties")) or None

    for part in parts:
        if not isinstance(current, dict) or part not in current:
            return {"error": f"Field '{part}' not found."}

        node = current[part]

        # Move deeper into `properties` or `items`
        if isinstance(node, dict) and "properties" in node and isinstance(node["properties"], dict):
            current = node["properties"]
        elif isinstance(node, dict) and "items" in node:
            items = node.get("items")
            if isinstance(items, dict):
                # n8n: node.items.properties || node.items :contentReference[oaicite:6]{index=6}
                current = items.get("properties") if isinstance(items.get("properties"), dict) else items
            else:
                current = items
        else:
            return node  # Leaf node

    return current


@tool("get_field_from_crd")
def get_field_from_crd(query: str, base: str = "status", crd_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Replacement for the n8n tool workflow 'get-field-from-crd'. :contentReference[oaicite:7]{index=7}

    Args:
      query: dot-path suffix to lookup (example: "conditions" -> looks up "status.conditions")
      base: base prefix, defaults to "status"
      crd_url: override CRD URL (defaults to the same GitHub raw URL in the n8n workflow)

    Returns:
      {"result": <schema node or {"error": "..."}>}
    """
    url = crd_url or os.getenv("ARGOCD_APP_CRD_URL", DEFAULT_CRD_URL)
    crd = _fetch_crd_json(url)
    schema = _get_schema_from_crd(crd)

    path = f"{base}.{query}".strip(".")  # matches n8n: path = status.<query> :contentReference[oaicite:8]{index=8}
    result = _traverse_openapi_schema(schema, path)
    return {"result": result}
