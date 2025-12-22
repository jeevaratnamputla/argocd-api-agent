# graph/swagger_api_getter.py
from __future__ import annotations

import json
import logging
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field
from urllib.parse import quote

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from graph.state import GraphState
from tools.get_api_from_path_method import get_api  # StructuredTool

log = logging.getLogger("argocd-api-agent")


KIND_KEYWORDS = {
    "service": "Service",
    "svc": "Service",
    "deployment": "Deployment",
    "deploy": "Deployment",
    "pod": "Pod",
    "ingress": "Ingress",
    "configmap": "ConfigMap",
    "cm": "ConfigMap",
    "secret": "Secret",
    "job": "Job",
    "cronjob": "CronJob",
    "statefulset": "StatefulSet",
    "daemonset": "DaemonSet",
    "replicaset": "ReplicaSet",
}


def _infer_kind_from_question(question: str) -> Optional[str]:
    q = (question or "").lower()
    for k, kind in KIND_KEYWORDS.items():
        if k in q:
            return kind
    return None


def _rank_resource(r: dict) -> tuple:
    """
    Prefer OutOfSync resources, then non-Healthy, then stable.
    Lower tuple = better.
    """
    status = (r.get("status") or "").lower()
    health = ((r.get("health") or {}).get("status") or "").lower()

    out_of_sync = 0 if status == "outofsync" else 1
    not_healthy = 0 if health not in ("healthy", "") else 1
    return (out_of_sync, not_healthy)


def _pick_resource(resources: list[dict], question: str) -> tuple[Optional[dict], str]:
    if not resources:
        return None, "No resources found in app status."

    wanted_kind = _infer_kind_from_question(question)
    candidates = resources

    if wanted_kind:
        candidates = [r for r in resources if (r.get("kind") == wanted_kind)]
        if not candidates:
            candidates = resources

    candidates_sorted = sorted(candidates, key=_rank_resource)

    if wanted_kind:
        same_kind = [r for r in resources if r.get("kind") == wanted_kind]
        if len(same_kind) > 1:
            best = sorted(same_kind, key=_rank_resource)
            if len(best) >= 2 and _rank_resource(best[0]) == _rank_resource(best[1]):
                opts = ", ".join(
                    [f"{x.get('kind')}/{x.get('namespace')}/{x.get('name')}" for x in best[:6]]
                )
                return None, f"Multiple {wanted_kind} resources found. Which one do you want? Options: {opts}"

    return candidates_sorted[0], "Picked the most relevant resource from app status."


def _build_getresource_url(application: str, r: dict) -> str:
    app = quote(application, safe="")
    kind = r.get("kind") or ""
    namespace = r.get("namespace") or ""
    resource_name = r.get("name") or ""
    version = r.get("version") or ""
    group = r.get("group") or ""

    qs = (
        f"group={quote(str(group), safe='')}"
        f"&version={quote(str(version), safe='')}"
        f"&kind={quote(str(kind), safe='')}"
        f"&namespace={quote(str(namespace), safe='')}"
        f"&resourceName={quote(str(resource_name), safe='')}"
    )
    return f"/api/v1/applications/{app}/resource?{qs}"


SUMMARIES = [
    {"path": "/api/v1/applications", "method": "GET", "summary": "List returns list of applications"},
    {"path": "/api/v1/applications", "method": "POST", "summary": "Create creates an application"},
    {"path": "/api/v1/applications/{applicationName}/managed-resources", "method": "GET", "summary": "ManagedResources returns list of managed resources"},
    {"path": "/api/v1/applications/{applicationName}/resource-tree", "method": "GET", "summary": "ResourceTree returns resource tree, includes the pods"},
    {"path": "/api/v1/applications/{name}", "method": "GET", "summary": "Get returns an application by name"},
    {"path": "/api/v1/applications/{name}/events", "method": "GET", "summary": "ListResourceEvents returns a list of event resources"},
    {"path": "/api/v1/applications/{name}/logs", "method": "GET", "summary": "PodLogs returns stream of log entries for the specified pod. Pod"},
    {"path": "/api/v1/applications/{name}/operation", "method": "DELETE", "summary": "TerminateOperation terminates the currently running operation"},
    {"path": "/api/v1/applications/{name}/pods/{podName}/logs", "method": "GET", "summary": "PodLogs returns stream of log entries for the specified pod. Pod"},
    {"path": "/api/v1/applications/{name}/resource", "method": "GET", "summary": "GetResource returns single application resource and its manifest json"},
    {"path": "/api/v1/applications/{name}/resource/actions", "method": "GET", "summary": "ListResourceActions returns list of resource actions"},
    {"path": "/api/v1/applications/{name}/resource/actions", "method": "POST", "summary": "RunResourceAction run resource action"},
    {"path": "/api/v1/applications/{name}/resource/links", "method": "GET", "summary": "ListResourceLinks returns the list of all resource deep links"},
    {"path": "/api/v1/applications/{name}/revisions/{revision}/chartdetails", "method": "GET", "summary": "Get the chart metadata (description, maintainers, home) for a specific revision of the application"},
    {"path": "/api/v1/applications/{name}/revisions/{revision}/metadata", "method": "GET", "summary": "Get the meta-data (author, date, tags, message) for a specific revision of the application"},
    {"path": "/api/v1/applications/{name}/revisions/{revision}/ocimetadata", "method": "GET", "summary": "Get the chart metadata (description, maintainers, home) for a specific revision of the application"},
    {"path": "/api/v1/applications/{name}/spec", "method": "PUT", "summary": "UpdateSpec updates an application spec"},
    {"path": "/api/v1/applications/{name}/sync", "method": "POST", "summary": "Sync syncs an application to its target state"},
    {"path": "/api/v1/applications/{name}/syncwindows", "method": "GET", "summary": "Get returns sync windows of the application"},
    {"path": "/api/v1/stream/applications", "method": "GET", "summary": "Watch returns stream of application change events"},
    {"path": "/api/v1/stream/applications/{applicationName}/resource-tree", "method": "GET", "summary": "Watch returns stream of application resource tree"},
]


class SummaryChoice(BaseModel):
    matched: bool = Field(..., description="true if a summary matched user intent")
    path: Optional[str] = Field(None, description="exact path from the list")
    method: Optional[Literal["GET", "POST", "PUT", "DELETE"]] = Field(None, description="exact method from the list")
    summary: Optional[str] = Field(None, description="exact summary text from the list")
    comment: str = Field(..., description="short explanation / or ask to clarify")


PROMPT_STEP1 = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are an Argo CD, Swagger, and JSON expert.\n"
            "Pick the ONE best matching API summary from the provided list.\n"
            "If no match, return matched=false and ask the user to clarify.\n"
            "Return ONLY JSON matching the schema.",
        ),
        (
            "user",
            "User question: {question}\n"
            "Application: {application}\n"
            "Known appData keys: {appdata_keys}\n"
            "Available summaries JSON list:\n{summaries_json}\n",
        ),
    ]
)


class BrowserRequest(BaseModel):
    comment: str
    shouldRun: bool
    method: Optional[Literal["GET", "POST", "PUT", "DELETE"]] = None
    url: Optional[str] = None
    body: Optional[dict] = None


PROMPT_STEP3 = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are an Argo CD Swagger expert.\n"
            "Given the chosen endpoint and OpenAPI snippet, construct the FINAL browser request.\n"
            "Rules:\n"
            "- Put query params directly into `url`.\n"
            "- Use exact parameter names from the schema.\n"
            "- If required values are missing, set shouldRun=false and explain what's needed.\n"
            "Return ONLY JSON matching the schema.",
        ),
        (
            "user",
            "User question: {question}\n"
            "Application: {application}\n"
            "Known app status resources: {resources}\n"
            "Chosen endpoint: {method} {path}\n"
            "OpenAPI for endpoint:\n{openapi}\n",
        ),
    ]
)


def _dump(obj: Any, limit: int = 4000) -> str:
    try:
        s = json.dumps(obj, ensure_ascii=False, indent=2, default=str)
    except Exception:
        s = repr(obj)
    if len(s) > limit:
        return s[:limit] + f"... [truncated {len(s)} chars]"
    return s


def swagger_api_getter(state: GraphState) -> GraphState:
    body = state.get("body") or {}
    question = state.get("message") or body.get("message") or ""
    application = body.get("application") or ""
    appData = body.get("appData") or {}

    resources = (((appData.get("status") or {}).get("resources")) or [])
    appdata_keys = list(appData.keys())

    log.info("=== ENTER swagger_api_getter ===")
    log.info("question=%r application=%r", question, application)
    log.info("appdata_keys=%s resources_count=%s", appdata_keys, len(resources))
    log.info("tool get_api type=%s has_invoke=%s", type(get_api), hasattr(get_api, "invoke"))

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

    # ---- Step 1
    try:
        choice_llm = llm.with_structured_output(SummaryChoice, method="function_calling")
        msgs = PROMPT_STEP1.format_messages(
            question=question,
            application=application,
            appdata_keys=appdata_keys,
            summaries_json=json.dumps(SUMMARIES, ensure_ascii=False),
        )
        log.info("Step1 prompt (truncated): %s", _dump([m.content for m in msgs], 2500))
        choice: SummaryChoice = choice_llm.invoke(msgs)
        log.info("Step1 choice: %s", _dump(choice.model_dump()))
    except Exception as e:
        log.exception("Step1 failed")
        out = {
            "comment": f"Step1 (choose endpoint) failed: {e}",
            "shouldRun": False,
            "method": None,
            "url": None,
            "body": None,
        }
        returned = {**state, "output": out}
        log.error("SWAGGER_GETTER RETURNING STATE KEYS=%s | output=%s", list(returned.keys()), _dump(out))
        return returned

    if not choice.matched or not choice.path or not choice.method:
        out = {
            "comment": choice.comment or "I could not identify the correct API from your input. Please clarify your intent.",
            "shouldRun": False,
            "method": None,
            "url": None,
            "body": None,
        }
        returned = {**state, "output": out}
        log.info("=== EXIT swagger_api_getter (no match) === output=%s", _dump(out))
        log.error("SWAGGER_GETTER RETURNING STATE KEYS=%s | output=%s", list(returned.keys()), _dump(out))
        return returned

    # ---- Step 2
    try:
        tool_input = {"path": choice.path, "method": choice.method}
        log.info("Step2 calling get_api.invoke with: %s", _dump(tool_input))
        openapi = get_api.invoke(tool_input)
        if isinstance(openapi, dict):
            log.info("Step2 get_api result keys=%s", list(openapi.keys()))
        else:
            log.info("Step2 get_api result type=%s", type(openapi))
        log.info("Step2 get_api result (truncated): %s", _dump(openapi, 2500))
    except Exception as e:
        log.exception("Step2 get_api failed")
        out = {
            "comment": f"Failed to load OpenAPI for {choice.method} {choice.path}: {e}",
            "shouldRun": False,
            "method": choice.method,
            "url": None,
            "body": None,
        }
        returned = {**state, "output": out}
        log.info("=== EXIT swagger_api_getter (tool fail) === output=%s", _dump(out))
        log.error("SWAGGER_GETTER RETURNING STATE KEYS=%s | output=%s", list(returned.keys()), _dump(out))
        return returned

    if isinstance(openapi, dict) and openapi.get("error"):
        out = {
            "comment": f"OpenAPI lookup failed for {choice.method} {choice.path}: {openapi.get('error')}",
            "shouldRun": False,
            "method": choice.method,
            "url": None,
            "body": None,
        }
        returned = {**state, "output": out}
        log.info("=== EXIT swagger_api_getter (openapi error) === output=%s", _dump(out))
        log.error("SWAGGER_GETTER RETURNING STATE KEYS=%s | output=%s", list(returned.keys()), _dump(out))
        return returned

    # ---- Deterministic Step-3 for GetResource
    if choice.method == "GET" and choice.path == "/api/v1/applications/{name}/resource":
        picked, reason = _pick_resource(resources=resources, question=question)

        if picked is None:
            out = {
                "comment": reason,
                "shouldRun": False,
                "method": "GET",
                "url": None,
                "body": None,
            }
            returned = {**state, "output": out}
            log.info("=== EXIT swagger_api_getter (ambiguous resource) === output=%s", _dump(out))
            log.error("SWAGGER_GETTER RETURNING STATE KEYS=%s | output=%s", list(returned.keys()), _dump(out))
            return returned

        url = _build_getresource_url(application=application, r=picked)
        out = {
            "comment": f"{reason} Fetching manifest for {picked.get('kind')}/{picked.get('namespace')}/{picked.get('name')}.",
            "shouldRun": True,
            "method": "GET",
            "url": url,
            "body": None,
        }
        returned = {**state, "output": out}
        log.info("=== EXIT swagger_api_getter (deterministic GetResource) === output=%s", _dump(out))
        log.error("SWAGGER_GETTER RETURNING STATE KEYS=%s | output=%s", list(returned.keys()), _dump(out))
        return returned

    # ---- Step 3 (LLM fallback for other endpoints)
    try:
        req_llm = llm.with_structured_output(BrowserRequest, method="function_calling")
        msgs3 = PROMPT_STEP3.format_messages(
            question=question,
            application=application,
            resources=resources,
            method=choice.method,
            path=choice.path,
            openapi=_dump(openapi, 6000),
        )
        log.info("Step3 prompt (truncated): %s", _dump([m.content for m in msgs3], 2500))
        req: BrowserRequest = req_llm.invoke(msgs3)
        out = req.model_dump()
        log.info("Step3 BrowserRequest: %s", _dump(out))
    except Exception as e:
        log.exception("Step3 failed")
        out = {
            "comment": f"Step3 (build browser request) failed: {e}",
            "shouldRun": False,
            "method": choice.method,
            "url": None,
            "body": None,
        }
        returned = {**state, "output": out}
        log.info("=== EXIT swagger_api_getter (step3 fail) === output=%s", _dump(out))
        log.error("SWAGGER_GETTER RETURNING STATE KEYS=%s | output=%s", list(returned.keys()), _dump(out))
        return returned

    returned = {**state, "output": out}
    log.info("=== EXIT swagger_api_getter === output=%s", _dump(out))
    log.error("SWAGGER_GETTER RETURNING STATE KEYS=%s | output=%s", list(returned.keys()), _dump(out))
    return returned
