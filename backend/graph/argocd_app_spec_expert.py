# graph/argocd_app_spec_expert.py
from __future__ import annotations

from typing import Any, Dict, TypedDict

from langchain_openai import ChatOpenAI


class GraphState(TypedDict, total=False):
    message: str
    spec: Dict[str, Any]
    response: str


def _normalize_repo_url(repo_url: str) -> str:
    if not repo_url:
        return ""
    return repo_url[:-4] if repo_url.endswith(".git") else repo_url


def _build_source_link(source: Dict[str, Any]) -> str:
    repo_url = _normalize_repo_url(str(source.get("repoURL") or ""))
    path = str(source.get("path") or "").lstrip("/")
    revision = str(source.get("targetRevision") or "")
    if not repo_url:
        return ""
    if revision and path:
        return f"{repo_url}/tree/{revision}/{path}"
    if revision:
        return f"{repo_url}/tree/{revision}"
    return repo_url


def argocd_app_spec_expert(state: GraphState) -> GraphState:
    """
    Use an LLM to decide whether the user wants source, destination, or syncPolicy,
    then respond with the appropriate value from the spec.
    """
    message = (state.get("message") or "").strip()
    spec = state.get("spec") or {}
    source = spec.get("source") or {}
    sources = spec.get("sources") or []
    destination = spec.get("destination") or {}
    sync_policy = spec.get("syncPolicy") or {}

    # Prefer the first source if multiple are defined.
    primary = sources[0] if sources else source
    link = _build_source_link(primary)

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    prompt = (
        "You are an Argo CD spec helper. Decide which single field the user wants.\n"
        "Return ONLY one word: source, destination, syncPolicy.\n"
        f"User question: {message}\n"
    )
    choice = (llm.invoke(prompt).content or "").strip().lower()

    if choice == "destination":
        return {"response": f"Destination: {destination or 'unavailable'}"}
    if choice == "syncpolicy":
        return {"response": f"SyncPolicy: {sync_policy or 'unavailable'}"}

    if link:
        return {"response": f"Source link: {link}"}
    return {"response": "Source link: unavailable"}
