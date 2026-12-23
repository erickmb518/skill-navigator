# -*- coding: utf-8 -*-
"""
navigator_core/browser/guard.py - Address guard for every request, redirect and WebSocket of the agent's pages.

Two rules, checked by the plugin before anything leaves the browser:

- **Public only** (every request): the host must resolve only to public addresses. Playwright calls a route handler
  only for the first URL of a redirect chain, so each allowed request is fetched by the guard without following
  redirects (``route.fetch(max_redirects=0)``) and a redirect's ``Location`` is checked before the page sees it.
- **Allowed domains** (page navigations only): a main-frame document must be inside the task's allowed domains. Pages
  may still load images, scripts and styles from other public hosts (CDNs), but the agent never lands on a page
  outside the list. The last refused navigation is kept so the tool result can tell the model.

Video and audio are never loaded (the agent reads pages, it does not watch them).
"""
from typing import Any, Dict, Tuple
from urllib.parse import urljoin, urlsplit

from navigator_core.errors import NavError
from navigator_core.safe_url import check_public_async, domain_allowed, host_of

PASS_SCHEMES = ("data:", "blob:", "about:")
SKIPPED_TYPES = ("media",)
FETCH_TIMEOUT_MS = 30_000


def _as_http(url: str) -> str:
    if url.startswith("wss://"):
        return "https://" + url[6:]
    if url.startswith("ws://"):
        return "http://" + url[5:]
    return url


class AddressGuard:
    """Decides, per run, which requests of the pages may leave; remembers the last refused navigation."""

    def __init__(self, domains: Tuple[str, ...]) -> None:
        self.domains = domains
        self.blocked = 0
        self.refused_navigation = ""
        self._hosts: Dict[str, bool] = {}

    async def public(self, url: str) -> bool:
        """True for ``data:``/``blob:``/``about:`` and for http(s)/ws(s) hosts that resolve only to public IPs."""
        if url.startswith(PASS_SCHEMES):
            return True
        target = _as_http(url)
        parts = urlsplit(target)
        if parts.scheme not in ("http", "https"):
            return False
        key = f"{parts.scheme}://{parts.netloc.lower()}"
        if key not in self._hosts:
            try:
                await check_public_async(target)
                self._hosts[key] = True
            except NavError:
                self._hosts[key] = False
        return self._hosts[key]

    def in_domains(self, url: str) -> bool:
        """True when a page address is inside the task's allowed domains (``data:``/``about:`` pass)."""
        if url.startswith(PASS_SCHEMES):
            return True
        return domain_allowed(host_of(url), self.domains)

    async def _refuse(self, route: Any, url: str = "", navigation: bool = False) -> None:
        self.blocked += 1
        if navigation:
            self.refused_navigation = url
        await route.abort("blockedbyclient")

    async def on_request(self, route: Any) -> None:
        """
        Route handler of the run's browser context.

        @pattern Guard / Interceptor
        @governedBy .agents/ARCHITECT.md#seguranca
        @preExecution Installed with ``context.route("**/*", guard.on_request)``.
        @postExecution The request is fulfilled after the checks, or aborted.
        """
        request = route.request
        url = request.url
        if url.startswith(PASS_SCHEMES):
            await route.continue_()
            return
        if request.resource_type in SKIPPED_TYPES:
            await route.abort("blockedbyclient")
            return
        navigation = request.is_navigation_request() and request.frame.parent_frame is None
        if navigation and not self.in_domains(url):
            await self._refuse(route, url, navigation=True)
            return
        if not await self.public(url):
            await self._refuse(route, url, navigation)
            return
        try:
            response = await route.fetch(max_redirects=0, timeout=FETCH_TIMEOUT_MS)
        except Exception:  # noqa: BLE001 - network failure of this resource: the page sees a failed request
            await route.abort("failed")
            return
        location = response.headers.get("location", "")
        if 300 <= response.status < 400 and location:
            target = urljoin(url, location)
            if (navigation and not self.in_domains(target)) or not await self.public(target):
                await self._refuse(route, target, navigation)
                return
        await route.fulfill(response=response)

    async def on_websocket(self, ws: Any) -> None:
        """WebSocket handler: connect to the real server only when its address is public."""
        if await self.public(ws.url):
            ws.connect_to_server()
        else:
            self.blocked += 1
            await ws.close(code=1008, reason="blocked")
