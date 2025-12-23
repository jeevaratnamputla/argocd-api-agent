# tools/to_get_specific_field.py
from __future__ import annotations

from typing import Any, Dict

from langchain_core.tools import tool

from tools.get_field_from_crd import get_field_from_crd


@tool("to-get-specific-field")
def to_get_specific_field(query: str) -> Dict[str, Any]:
    """
    Compatibility wrapper for the n8n tool named 'to-get-specific-field'.

    n8n behavior: user provides a suffix like 'conditions' or 'health.status',
    tool looks up under status.<query> in the Argo CD Application CRD schema
    and returns the matching schema node.

    Returns: {"result": ...} just like the original tool workflow.
    """
    # delegate to the already-implemented tool
    return get_field_from_crd.invoke({"query": query})
