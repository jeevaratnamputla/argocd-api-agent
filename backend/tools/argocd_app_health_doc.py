# tools/argocd_app_health_doc.py
from __future__ import annotations

import os
import time
from typing import List

import requests
from langchain_core.tools import tool

# Optional (recommended) for semantic retrieval like n8n vectorStoreInMemory
# pip install -U langchain-community langchain-openai
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS


HEALTH_TXT_URL_DEFAULT = (
    "https://raw.githubusercontent.com/gopaljayanthi/docs-for-llm/refs/heads/master/argocd/health.txt"
)

_CACHE = {
    "ts": 0.0,
    "text": None,
    "vs": None,  # FAISS vector store
}

CACHE_TTL_SECONDS = int(os.getenv("ARGOCD_HEALTHDOC_CACHE_TTL", "3600"))  # 1 hour
TOP_K = int(os.getenv("ARGOCD_HEALTHDOC_TOPK", "4"))


def _fetch_health_text(url: str) -> str:
    now = time.time()
    if _CACHE["text"] is not None and (now - float(_CACHE["ts"])) < CACHE_TTL_SECONDS:
        return _CACHE["text"]

    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    text = resp.text

    _CACHE["text"] = text
    _CACHE["ts"] = now
    _CACHE["vs"] = None  # refresh embeddings cache
    return text


def _build_vector_store(text: str) -> FAISS:
    # very simple chunking; good enough for a text doc like health.txt
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    # group into chunks of ~20 lines
    chunks: List[str] = []
    buf: List[str] = []
    for ln in lines:
        buf.append(ln)
        if len(buf) >= 20:
            chunks.append("\n".join(buf))
            buf = []
    if buf:
        chunks.append("\n".join(buf))

    embeddings = OpenAIEmbeddings()  # uses OPENAI_API_KEY env var
    return FAISS.from_texts(chunks, embedding=embeddings)


@tool("argocd_app_health_doc")
def argocd_app_health_doc(query: str) -> str:
    """
    Tool equivalent of n8n 'argocd_app_health_doc' retrieve-as-tool.
    Returns relevant context from Argo CD health documentation (health.txt).
    """
    url = os.getenv("ARGOCD_HEALTHDOC_URL", HEALTH_TXT_URL_DEFAULT)
    text = _fetch_health_text(url)

    # Build / reuse semantic retriever
    if _CACHE["vs"] is None:
        _CACHE["vs"] = _build_vector_store(text)

    docs = _CACHE["vs"].similarity_search(query, k=TOP_K)
    if not docs:
        return "No relevant health-doc context found."

    # Return concatenated snippets
    return "\n\n---\n\n".join(d.page_content for d in docs)
