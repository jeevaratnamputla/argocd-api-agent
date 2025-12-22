# graph/argocd_app_status_expert.py
from __future__ import annotations

import json
from typing import Any, Dict, TypedDict

from langchain_openai import ChatOpenAI

from tools.get_field_from_crd import get_field_from_crd

from tools.argocd_app_health_doc import argocd_app_health_doc
from tools.get_field_from_crd import get_field_from_crd
from tools.application_status_descriptions import application_status_descriptions
from tools.argocd_app_health_doc import argocd_app_health_doc
from tools.application_status_descriptions import application_status_descriptions
from tools.to_get_specific_field import to_get_specific_field


class GraphState(TypedDict, total=False):
    message: str
    sessionId: str
    status: Dict[str, Any]

    response: str


SYSTEM_PROMPT = """
You are an Argo CD Application Status expert.

You will be given:
- a user question
- the Argo CD Application status JSON

Your job:
- explain what the status means
- identify problems (health, sync, conditions)
- suggest next debugging steps

Be concise and precise.
"""


def argocd_app_status_expert(state: GraphState) -> GraphState:
    """
    LangGraph equivalent of n8n node 'argocd-app-status-expert'
    """
    message = state.get("message", "")
    status = state.get("status", {})

    user_prompt = (
        f"{message}\n\n"
        f"Application status JSON:\n"
        f"{json.dumps(status, indent=2)}"
    )

    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.3,
    )

    # Bind the CRD field lookup tool
    #llm_with_tools = llm.bind_tools([get_field_from_crd])
    #llm_with_tools = llm.bind_tools([argocd_app_health_doc, get_field_from_crd])
#     llm_with_tools = llm.bind_tools([
#     argocd_app_health_doc,
#     application_status_descriptions,
#     get_field_from_crd,
# ])
    
    llm_with_tools = llm.bind_tools([
    argocd_app_health_doc,
    application_status_descriptions,
    to_get_specific_field,
    ])

    result = llm_with_tools.invoke(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
    )

    return {"response": result.content}
