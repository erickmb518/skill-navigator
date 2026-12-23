# -*- coding: utf-8 -*-
"""
navigator_core/browser/session.py - The browser of one run: its own context on the platform's browser server.

The plugin carries no browser: it connects to ``BROWSER_WS_ENDPOINT`` (plugin secret, ``nexstudio-hosting.json``)
and opens one isolated context per run (cookies and storage are thrown away at the end). Every request passes the
``AddressGuard``. The model sees the page as the text snapshot of ``snapshot.js`` and acts by ref; a ref is valid
until the next snapshot. New tabs opened by the page become the current page. Dialogs (alert, confirm) are dismissed,
or accepted when the task allows sensitive actions, and reported to the model.
"""
import asyncio
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from navigator_core.browser import shared
from navigator_core.browser.guard import AddressGuard
from navigator_core.errors import NavError

ENDPOINT_ENV = "BROWSER_WS_ENDPOINT"
SNAPSHOT_JS = (Path(__file__).parent / "snapshot.js").read_text(encoding="utf-8")
PART_CHARS = 12_000
ACTION_TIMEOUT_MS = 10_000
NAV_TIMEOUT_MS = 30_000
VIEWPORT = {"width": 1280, "height": 900}

DESCRIBE_JS = """(el) => {
  const form = el.form || el.closest('form');
  const type = (el.getAttribute('type') || '').toLowerCase();
  const fields = form ? Array.from(form.querySelectorAll('input, textarea, select'))
    .filter((f) => !['hidden', 'submit', 'button'].includes((f.getAttribute('type') || '').toLowerCase())) : [];
  const search = !!form && (form.getAttribute('role') === 'search' || !!form.closest('[role=search]')
    || fields.every((f) => (f.getAttribute('type') || '').toLowerCase() === 'search'
      || ['q', 's', 'query', 'search', 'busca', 'pesquisa'].includes((f.getAttribute('name') || '').toLowerCase())));
  const auto = (el.getAttribute('autocomplete') || '').toLowerCase();
  return {
    tag: el.tagName.toLowerCase(), type, href: el.getAttribute('href') || '',
    name: (el.getAttribute('aria-label') || el.innerText || el.value || el.getAttribute('title') || '').trim().slice(0, 160),
    submits: (el.tagName === 'BUTTON' && (type || 'submit') === 'submit' && !!form) || (el.tagName === 'INPUT' && type === 'submit'),
    in_form: !!form, search_form: search,
    password: type === 'password' || auto.includes('password'),
    payment: auto.startsWith('cc-') || /card|cart[aã]o|cvv|cvc/i.test(el.getAttribute('name') || ''),
  };
}"""


def endpoint() -> str:
    """The browser server address (``ws://``/``wss://``) or ``BROWSER_UNAVAILABLE`` when it is not configured."""
    value = (os.environ.get(ENDPOINT_ENV) or "").strip()
    if not value.startswith(("ws://", "wss://")):
        raise NavError("BROWSER_UNAVAILABLE", "O navegador da plataforma não está configurado para esta habilidade.",
                       f"A variável {ENDPOINT_ENV} do plugin está vazia ou não é um endereço ws:// ou wss://.",
                       "Peça ao operador para cadastrar o servidor de navegador do plugin no nexStudio. Enquanto "
                       "isso, a Prévia da tarefa continua funcionando.")
    return value


@dataclass
class PageView:
    """One part of the page snapshot as the model sees it."""

    url: str
    title: str
    text: str
    part: int
    parts: int


class BrowserSession:
    """The pages of one run, in an isolated context of the shared browser."""

    def __init__(self, guard: AddressGuard, accept_dialogs: bool) -> None:
        self.guard = guard
        self.accept_dialogs = accept_dialogs
        self.dialogs: List[str] = []
        self._context: Any = None
        self._page: Any = None
        self._lines: List[str] = []

    async def open(self, address: Optional[str] = None) -> None:
        """
        Connect to the browser server and open the run's context.

        @pattern Session / Resource
        @governedBy .agents/ARCHITECT.md#seguranca
        @preExecution ``BROWSER_WS_ENDPOINT`` set (or ``address`` given); the guard holds the task's domains.
        @postExecution A blank page with the guard installed, or ``NavError`` ``BROWSER_UNAVAILABLE``.
        """
        target = address or endpoint()
        try:
            browser = await shared.browser_for(target)
            self._context = await browser.new_context(viewport=VIEWPORT, accept_downloads=False, locale="pt-BR",
                                                      service_workers="block")
        except Exception as exc:  # noqa: BLE001 - connection refused, version mismatch, server down
            await shared.reset()
            raise NavError("BROWSER_UNAVAILABLE", "Não foi possível abrir o navegador da plataforma.",
                           f"O servidor de navegador não respondeu ({type(exc).__name__}).",
                           "Tente de novo em alguns minutos; se continuar, avise o operador.") from None
        await self._context.route("**/*", self.guard.on_request)
        await self._context.route_web_socket("**/*", self.guard.on_websocket)
        self._context.on("page", self._adopt)
        self._adopt(await self._context.new_page())

    def _adopt(self, page: Any) -> None:
        self._page = page
        page.on("dialog", lambda dialog: asyncio.ensure_future(self._dialog(dialog)))

    async def _dialog(self, dialog: Any) -> None:
        self.dialogs.append(f"{dialog.type}: {str(dialog.message)[:200]}")
        try:
            if self.accept_dialogs:
                await dialog.accept()
            else:
                await dialog.dismiss()
        except Exception:  # noqa: BLE001 - the page may have closed the dialog already
            pass

    async def close(self) -> None:
        """Close the run's context (cookies and storage go with it)."""
        if self._context is not None:
            try:
                await self._context.close()
            except Exception:  # noqa: BLE001 - best effort; the connection may be gone
                pass
            self._context = None

    @property
    def url(self) -> str:
        return self._page.url if self._page is not None else ""

    async def title(self) -> str:
        try:
            return await self._page.title()
        except Exception:  # noqa: BLE001 - page navigating
            return ""

    async def settle(self) -> None:
        """Wait for the page to stop loading (bounded; slow pages are read as they are)."""
        for state, timeout in (("domcontentloaded", ACTION_TIMEOUT_MS), ("networkidle", 3_000)):
            try:
                await self._page.wait_for_load_state(state, timeout=timeout)
            except Exception:  # noqa: BLE001 - timeouts are normal on busy pages
                pass

    async def recover(self) -> None:
        """After a refused navigation the browser shows its own error page: go back to the page the agent was on."""
        if not self.url.startswith("chrome-error://"):
            return
        try:
            await self._page.go_back(wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        except Exception:  # noqa: BLE001 - nothing to go back to: the next navigate fixes it
            return
        await self.settle()

    async def goto(self, url: str) -> None:
        """Open ``url`` in the current page (the guard refuses addresses outside the rules)."""
        self.guard.refused_navigation = ""
        try:
            await self._page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        except Exception as exc:  # noqa: BLE001 - refused by the guard, DNS, timeout
            if self.guard.refused_navigation:
                return
            raise NavError("SITE_UNREACHABLE", f"Não foi possível abrir '{url[:200]}'.",
                           str(exc).splitlines()[0][:200] if str(exc) else type(exc).__name__,
                           "Confira se o endereço está certo e se o site está no ar.") from None
        await self.settle()

    async def snapshot(self, part: int = 1) -> PageView:
        """Read the page again (new refs) and return the requested part of the text."""
        try:
            data: Dict[str, Any] = await self._page.evaluate(SNAPSHOT_JS)
        except Exception:  # noqa: BLE001 - page navigating while reading: wait and try once more
            await self.settle()
            data = await self._page.evaluate(SNAPSHOT_JS)
        self._lines = [str(line) for line in data.get("lines") or []]
        chunks = split_parts(self._lines, PART_CHARS)
        index = min(max(part, 1), len(chunks))
        return PageView(str(data.get("url") or ""), str(data.get("title") or ""), chunks[index - 1], index, len(chunks))

    def find(self, query: str, limit: int = 20) -> List[str]:
        """Lines of the last snapshot that contain ``query`` (case-insensitive)."""
        needle = query.lower().strip()
        return [line for line in self._lines if needle and needle in line.lower()][:limit]

    def _locator(self, ref: int) -> Any:
        return self._page.locator(f'[data-nav-ref="{int(ref)}"]').first

    async def describe(self, ref: int) -> Dict[str, Any]:
        """What the element of ``ref`` is (used by the sensitive-action rule); ``REF_NOT_FOUND`` when gone."""
        locator = self._locator(ref)
        if await locator.count() == 0:
            raise NavError("REF_NOT_FOUND", f"O elemento [{ref}] não existe mais na página.",
                           "A página mudou depois da última leitura.", "Leia a página de novo e use o novo número.")
        return await locator.evaluate(DESCRIBE_JS)

    async def describe_focused(self) -> Dict[str, Any]:
        """What the focused element is (for a key press); empty when nothing is focused."""
        script = ("() => { const el = document.activeElement; if (!el || el === document.body) return {}; "
                  f"return ({DESCRIBE_JS})(el); }}")
        try:
            return await self._page.evaluate(script)
        except Exception:  # noqa: BLE001 - page navigating: nothing focused
            return {}

    async def click(self, ref: int) -> None:
        self.guard.refused_navigation = ""
        await self._locator(ref).click(timeout=ACTION_TIMEOUT_MS)
        await self.settle()

    async def type_text(self, ref: int, text: str, submit: bool) -> None:
        self.guard.refused_navigation = ""
        locator = self._locator(ref)
        await locator.fill(text, timeout=ACTION_TIMEOUT_MS)
        if submit:
            await locator.press("Enter", timeout=ACTION_TIMEOUT_MS)
            await self.settle()

    async def select(self, ref: int, value: str) -> List[str]:
        locator = self._locator(ref)
        try:
            return await locator.select_option(label=value, timeout=ACTION_TIMEOUT_MS)
        except Exception:  # noqa: BLE001 - not a label: try the option value
            return await locator.select_option(value=value, timeout=ACTION_TIMEOUT_MS)

    async def press(self, key: str) -> None:
        self.guard.refused_navigation = ""
        await self._page.keyboard.press(key)
        await self.settle()

    async def scroll(self, direction: str) -> None:
        delta = {"down": 700, "up": -700}.get(direction, 700)
        await self._page.mouse.wheel(0, delta)
        await asyncio.sleep(0.4)

    async def back(self) -> None:
        self.guard.refused_navigation = ""
        await self._page.go_back(wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        await self.settle()

    async def screenshot(self) -> bytes:
        """JPEG of the visible part of the current page."""
        return await self._page.screenshot(type="jpeg", quality=70, timeout=NAV_TIMEOUT_MS)


def split_parts(lines: List[str], size: int) -> List[str]:
    """Join ``lines`` into parts of at most ``size`` characters, cutting only between lines."""
    parts: List[str] = []
    current: List[str] = []
    length = 0
    for line in lines:
        if current and length + len(line) + 1 > size:
            parts.append("\n".join(current))
            current, length = [], 0
        current.append(line[:size])
        length += len(line) + 1
    parts.append("\n".join(current))
    return parts or [""]
