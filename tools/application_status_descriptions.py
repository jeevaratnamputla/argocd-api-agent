# tools/application_status_descriptions.py
from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List

from langchain_core.tools import tool

# pip install -U langchain-openai langchain-community faiss-cpu
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS


# Where the “status descriptions corpus” comes from:
# Option A (recommended): a local file you keep in your repo
DEFAULT_STATUS_DOC_PATH = os.getenv("ARGOCD_STATUS_DOC_PATH", "./argocd_app_status_docs.json")

# Option B: an env var containing JSON (useful in k8s)
STATUS_DOCS_JSON_ENV = os.getenv("ARGOCD_STATUS_DOCS_JSON", "")

_CACHE: Dict[str, Any] = {
    "ts": 0.0,
    "vs": None,        # FAISS vector store
    "docs_hash": None, # used to rebuild if content changes
}

CACHE_TTL_SECONDS = int(os.getenv("ARGOCD_STATUSDESC_CACHE_TTL", "3600"))
TOP_K = int(os.getenv("ARGOCD_STATUSDESC_TOPK", "10"))  # n8n uses 100; 10 is usually enough


def _load_docs() -> List[str]:
    """
    Returns a list of text chunks. Each chunk should describe some portion of status fields.
    """
    if STATUS_DOCS_JSON_ENV.strip():
        data = json.loads(STATUS_DOCS_JSON_ENV)
    else:
        with open(DEFAULT_STATUS_DOC_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

    # Accept either:
    # 1) {"items":[...]} or
    # 2) a list directly
    items = data.get("items") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("argocd_app_status_docs.json must be a list or {'items':[...]}")

    chunks: List[str] = []
    for it in items:
        # If it is already a string chunk, keep it
        if isinstance(it, str):
            chunks.append(it)
            continue

        # If it is a dict, turn into readable text for retrieval
        if isinstance(it, dict):
            chunks.append(json.dumps(it, indent=2))
            continue

    return chunks


def _get_docs_hash(chunks: List[str]) -> str:
    # stable-ish hash for cache invalidation
    return str(hash("\n\n".join(chunks)))


def _ensure_vector_store() -> FAISS:
    now = time.time()

    chunks = _load_docs()
    docs_hash = _get_docs_hash(chunks)

    if (
        _CACHE["vs"] is not None
        and _CACHE["docs_hash"] == docs_hash
        and (now - float(_CACHE["ts"])) < CACHE_TTL_SECONDS
    ):
        return _CACHE["vs"]

 #   embeddings = OpenAIEmbeddings()
    embeddings = OpenAIEmbeddings(model=os.getenv("OPENAI_EMBEDDINGS_MODEL", "text-embedding-3-small"))

    vs = FAISS.from_texts(chunks, embedding=embeddings)

    _CACHE["vs"] = vs
    _CACHE["docs_hash"] = docs_hash
    _CACHE["ts"] = now
    return vs


@tool("application-status-descriptions")
def application_status_descriptions(query: str) -> str:
    """
    Replacement for n8n 'application-status-descriptions' (vectorStoreInMemory retrieve-as-tool).
    Returns relevant JSON snippets describing fields under Application.status.
    """
    vs = _ensure_vector_store()
    docs = vs.similarity_search(query, k=TOP_K)
    if not docs:
        return "No relevant status field descriptions found."

    return "\n\n---\n\n".join(d.page_content for d in docs)
