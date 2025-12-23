# graph/api_output_analyzer.py
from __future__ import annotations

import json
from typing import Any, Dict, TypedDict

from langchain_openai import ChatOpenAI


class GraphState(TypedDict, total=False):
    # You already carry these through the graph
    message: str
    sessionId: str   # application name
    body: Dict[str, Any]  # raw webhook body (optional but handy)

    # Final user-facing response
    response: str


SYSTEM_PROMPT = (
    "You are a an ArgoCD expert. You will be given information about the output in of API call json. "
    "Analyze the output and advise the user on further steps. Be brief in 80 words or less."
)


def api_output_analyzer(state: GraphState) -> GraphState:
    """
    LangGraph equivalent of n8n node 'api-output-analyzer'.
    """
    body = state.get("body") or {}
    application = body.get("application") or state.get("sessionId", "")
    app_data = body.get("appData", {})

    user_prompt = (
        f"{body.get('message') or state.get('message','')} . "
        f"Name of the application is {application} . "
        f"The output of the API is here {json.dumps(app_data)}"
    )

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)
    msg = llm.invoke(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
    )

    return {"response": msg.content}
