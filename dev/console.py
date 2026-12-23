# -*- coding: utf-8 -*-
"""
dev/console.py - Local test console: the plugin, a host API in memory and a page to build and run tasks.

It plays the nexStudio on this machine, the same way the validation does (``nexstudio_skill.testing``): the plugin
answers MCP over HTTP with tokens signed by a key made for the session, and executions report to an in-memory host
API. Tasks are kept in ``dev/.tarefas.json`` (seeded from ``dev/exemplos.json``). Nothing here goes to production.

    BROWSER_WS_ENDPOINT=ws://127.0.0.1:3999/ .venv/bin/python dev/console.py   # http://127.0.0.1:8792

The AI keys typed on the page go to the plugin in ``X-User-Secrets`` (as nexStudio sends the person's keys) and stay
in the page's memory only; they are never written to disk.
"""
import base64
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import skill  # noqa: E402
from nexstudio_skill.contract.tools import HEADER_HOST_TOKEN, HEADER_HOST_URL, HEADER_USER_SECRETS  # noqa: E402
from nexstudio_skill.local_host import LocalHost  # noqa: E402
from nexstudio_skill.testing import local_harness  # noqa: E402

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("CONSOLE_PORT", "8792"))
STORE = HERE / ".tarefas.json"
RUN_TOKEN_TTL = 3700


class NamedFilesHost(LocalHost):
    """Host API that also remembers the name of each uploaded file, for the page."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.names: Dict[str, Dict[str, str]] = {}

    async def _upload(self, request: Request) -> Response:
        response = await super()._upload(request)
        if response.status_code == 200:
            body = json.loads(bytes(response.body))
            self.names.setdefault(request.path_params["eid"], {})[body["id"]] = body["filename"]
        return response


def _load() -> List[Dict[str, Any]]:
    if STORE.is_file():
        return json.loads(STORE.read_text(encoding="utf-8"))
    return json.loads((HERE / "exemplos.json").read_text(encoding="utf-8"))


def _save(items: List[Dict[str, Any]]) -> None:
    STORE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def _secrets_header(secrets: Dict[str, Any]) -> Dict[str, str]:
    filled = {k: v.strip() for k, v in (secrets or {}).items() if isinstance(v, str) and v.strip()}
    if not filled:
        return {}
    return {HEADER_USER_SECRETS: base64.urlsafe_b64encode(json.dumps(filled).encode()).decode().rstrip("=")}


class Console:
    """Routes of the page over a running plugin and host API."""

    def __init__(self, client: Any, host: NamedFilesHost, host_url: str) -> None:
        self.client, self.host, self.host_url = client, host, host_url
        self.domain = skill.manifest.mcp.domain
        self.artifact_type = skill.manifest.artifact_types[0]

    async def _call(self, name: str, arguments: Dict[str, Any], extra: Dict[str, str]) -> Dict[str, Any]:
        if not self.client.skill_id:
            await self.client.fetch_manifest()  # the plugin id is the audience of the call tokens
        outcome = await self.client.call_tool(name, arguments, extra_headers=extra)
        if not outcome.ok:
            return {"ok": False, "message": outcome.error or "a ferramenta falhou"}
        return outcome.structured or {"ok": True}

    async def page(self, request: Request) -> Response:
        return FileResponse(HERE / "console.html")

    async def info(self, request: Request) -> Response:
        return JSONResponse({"version": skill.manifest.version,
                             "browser": bool((os.environ.get("BROWSER_WS_ENDPOINT") or "").strip())})

    async def tasks(self, request: Request) -> Response:
        if request.method == "GET":
            return JSONResponse(_load())
        body = await request.json()
        items = _load()
        artifact = body.get("artifact") or {}
        task_id = str(body.get("id") or uuid.uuid4().hex[:10])
        items = [t for t in items if t["id"] != task_id] + [{"id": task_id, "artifact": artifact}]
        _save(items)
        return JSONResponse({"id": task_id})

    async def delete_task(self, request: Request) -> Response:
        _save([t for t in _load() if t["id"] != request.path_params["tid"]])
        return JSONResponse({"ok": True})

    async def validate(self, request: Request) -> Response:
        body = await request.json()
        return JSONResponse(await self._call(f"{self.domain}_validate", {
            "artifact_type": self.artifact_type.type, "artifact": body.get("artifact") or {}}, {}))

    async def run(self, request: Request) -> Response:
        """Start an execution as nexStudio does: create it in the host API, then call ``browse_execute``."""
        body = await request.json()
        execution = self.host.create(self.artifact_type.result_schema)
        headers = {HEADER_HOST_URL: self.host_url, HEADER_HOST_TOKEN: self.host.token(execution.id, RUN_TOKEN_TTL),
                   **_secrets_header(body.get("secrets") or {})}
        answer = await self._call(f"{self.domain}_execute", {
            "execution_id": execution.id, "artifact_type": self.artifact_type.type,
            "artifact": body.get("artifact") or {}, "input": body.get("input") or {}, "run_version": "draft"},
            headers)
        if answer.get("accepted") is not True:
            execution.move("failed")
            return JSONResponse({"message": str(answer.get("message") or "o plugin recusou a execução")},
                                status_code=422)
        return JSONResponse({"execution_id": execution.id})

    async def skill_tool(self, request: Request) -> Response:
        """
        The nexStudio route ``POST /api/skills/{skill_id}/tools/{tool}``, for the nex-navigator extension in local mode.

        The real route adds the person's keys itself; here the extension sends test keys in ``X-Console-Keys`` (JSON),
        kept only in the browser's memory. Only read tools are served, as the real route does without confirmation.
        """
        tool = request.path_params["tool"]
        if request.path_params["skill_id"] != skill.manifest.id:
            return JSONResponse({"detail": "habilidade não instalada neste console"}, status_code=404)
        if tool not in {"browse_assist_turn", "browse_describe", "browse_preview", "browse_check_address"}:
            return JSONResponse({"detail": f"ferramenta '{tool}' não disponível pela rota"}, status_code=404)
        body = await request.json()
        try:
            keys = json.loads(request.headers.get("x-console-keys") or "{}")
        except ValueError:
            keys = {}
        answer = await self._call(tool, body.get("arguments") or {}, _secrets_header(keys))
        return JSONResponse({"tool": tool, "scope": "read", "result": answer})

    async def cancel(self, request: Request) -> Response:
        return JSONResponse(await self._call(f"{self.domain}_cancel",
                                             {"execution_id": request.path_params["eid"]}, {}))

    async def status(self, request: Request) -> Response:
        execution = self.host.executions.get(request.path_params["eid"])
        if execution is None:
            return JSONResponse({"message": "execução não encontrada"}, status_code=404)
        names = self.host.names.get(execution.id, {})
        return JSONResponse({"status": execution.status, "events": execution.events, "result": execution.result,
                             "error": execution.error,
                             "files": [{"id": fid, "filename": names.get(fid, fid)} for fid in execution.files]})

    async def file(self, request: Request) -> Response:
        execution = self.host.executions.get(request.path_params["eid"])
        data = execution.files.get(request.path_params["fid"]) if execution else None
        if data is None:
            return JSONResponse({"message": "arquivo não encontrado"}, status_code=404)
        return Response(data, media_type="image/jpeg")

    def app(self) -> Starlette:
        return Starlette(routes=[
            Route("/", self.page), Route("/api/info", self.info),
            Route("/api/tasks", self.tasks, methods=["GET", "POST"]),
            Route("/api/tasks/{tid}", self.delete_task, methods=["DELETE"]),
            Route("/api/validate", self.validate, methods=["POST"]),
            Route("/api/run", self.run, methods=["POST"]),
            Route("/api/run/{eid}", self.status), Route("/api/run/{eid}/cancel", self.cancel, methods=["POST"]),
            Route("/api/run/{eid}/files/{fid}", self.file),
            Route("/api/skills/{skill_id}/tools/{tool}", self.skill_tool, methods=["POST"]),
        ])


def main() -> None:
    """Start the plugin and the host API on random local ports, then the page on ``CONSOLE_PORT``."""
    import nexstudio_skill.testing as testing

    testing.LocalHost = NamedFilesHost  # the harness builds the host API: use the one that keeps file names
    with local_harness(skill) as (client, conformance, plugin_url):
        console = Console(client, conformance.host, conformance.host_url)
        print(f"Plugin em {plugin_url} | Console em http://127.0.0.1:{PORT}", flush=True)
        uvicorn.run(console.app(), host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
