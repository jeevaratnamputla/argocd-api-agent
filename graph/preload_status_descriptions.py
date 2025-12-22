# graph/preload_status_descriptions.py
from __future__ import annotations

from typing import TypedDict

from tools.application_status_descriptions import _ensure_vector_store


import logging
logger = logging.getLogger("argocd-api-agent")

def preload_status_descriptions(state):
    logger.info("=== ENTER preload_status_descriptions ===")
    logger.info("Incoming state keys: %s", list(state.keys()))

    body = state.get("body")
    logger.info("Has body: %s", isinstance(body, dict))
    if isinstance(body, dict):
        logger.info("Body keys: %s", list(body.keys()))

    # DO NOT change state here
    _ensure_vector_store()

    logger.info("=== EXIT preload_status_descriptions ===")
    return state


class GraphState(TypedDict, total=False):
    pass


# def preload_status_descriptions(state: GraphState) -> GraphState:
#     """
#     Equivalent of n8n 'argocd-app-status' vector store insert (warm the store).
#     """
#     _ensure_vector_store()  # builds + caches FAISS store
#     return state
