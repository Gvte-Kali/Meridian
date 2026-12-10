"""Use the documented n8n public API for existing Meridian workflows."""
import json
import os
import re
from urllib.error import URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(api_key, path, method="GET"):
    base = os.environ.get("N8N_INTERNAL_URL", "http://meridian-n8n:5678").rstrip("/")
    target = Request(base + "/api/v1/" + path, method=method, headers={"X-N8N-API-KEY": api_key})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(target, timeout=5) as response:
            payload = response.read(2 * 1024**2 + 1)
        if len(payload) > 2 * 1024**2:
            raise ValueError
        return json.loads(payload)
    except (URLError, TimeoutError, ValueError) as exc:
        raise ValueError("L’API n8n est indisponible ou a refusé la clé.") from exc


def registered(api_key):
    cursor = None
    result = []
    for _ in range(10):
        query = {"limit": 100, "excludePinnedData": "true"}
        if cursor:
            query["cursor"] = cursor
        listing = request(api_key, "workflows?" + urlencode(query))
        for workflow in listing.get("data", []):
            if workflow.get("name", "").startswith("Meridian ·"):
                result.append({k: workflow[k] for k in ("id", "name", "active")})
        cursor = listing.get("nextCursor")
        if not cursor:
            break
    return result


def last_runs(api_key, workflow_id):
    query = urlencode({"workflowId": workflow_id, "limit": 3, "includeData": "false"})
    return [
        {key: execution.get(key) for key in ("id", "status", "startedAt", "stoppedAt")}
        for execution in request(api_key, "executions?" + query).get("data", [])
    ]


def activate(api_key, workflow_id, enabled):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", workflow_id):
        raise ValueError("Identifiant de workflow invalide.")
    item = request(api_key, f"workflows/{quote(workflow_id)}")
    if not item.get("name", "").startswith("Meridian ·"):
        raise ValueError("Le workflow ne fait pas partie de Meridian.")
    action = "activate" if enabled else "deactivate"
    request(api_key, f"workflows/{quote(workflow_id)}/{action}", "POST")
