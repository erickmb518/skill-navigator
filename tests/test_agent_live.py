# -*- coding: utf-8 -*-
"""
tests/test_agent_live.py - The whole run (executor → agent → real browser) against test pages, with a scripted model.

Starts a local browser server (``playwright run-server``); skipped when the browser is not installed
(``.venv/bin/playwright install chromium-headless-shell``). The pages are served by a test guard that keeps the
allowed-domain rule of the real one and answers from ``PAGES`` instead of the network, so nothing leaves the machine.
"""
import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import jsonschema
import pytest

from navigator_core import executor as executor_module
from navigator_core.browser import shared
from navigator_core.browser.guard import PASS_SCHEMES, AddressGuard
from navigator_core.providers.base import ToolCall
from tests.helpers import BASE_TASK, FakeRun, ScriptedProvider, ref_of

ROOT = Path(__file__).resolve().parent.parent
# Machines without the browser's system libraries can point to a folder with them (BROWSER_EXTRA_LIBS).
EXTRA_LIBS = os.environ.get("BROWSER_EXTRA_LIBS") or str(Path.home() / ".local/share/webpilot-chromelibs")
PAGES = {
    "/planos": """<title>Planos</title><h1>Nossos planos</h1>
        <form role="search" action="/busca"><input name="q" placeholder="Buscar plano"><button>Buscar</button></form>
        <a href="https://fora.com/oferta">Oferta parceira</a>""",
    "/busca": """<title>Busca</title><h2>Resultados</h2><a href="/planos/familia">Plano Família</a>""",
    "/planos/familia": """<title>Plano Família</title><h1>Plano Família</h1>
        <p>Preço: R$ 99,90 por mês.</p><p>Sem fidelidade.</p>
        <form action="/contratar" method="post"><input name="nome" placeholder="Seu nome">
        <button type="submit">Contratar agora</button></form>
        <input type="password" aria-label="Senha">""",
}


class FakeSiteGuard(AddressGuard):
    """Same allowed-domain rule; pages come from ``PAGES`` (host exemplo.com.br) instead of the network."""

    async def on_request(self, route):
        request = route.request
        url = request.url
        if url.startswith(PASS_SCHEMES):
            await route.continue_()
            return
        if request.is_navigation_request() and request.frame.parent_frame is None and not self.in_domains(url):
            await self._refuse(route, url, navigation=True)
            return
        parts = urlsplit(url)
        body = PAGES.get(parts.path) if parts.hostname == "exemplo.com.br" else None
        if body is None:
            await route.abort("blockedbyclient")
            return
        await route.fulfill(status=200, content_type="text/html; charset=utf-8", body=f"<html><body>{body}</body></html>")


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def browser_server():
    port = _free_port()
    binary = Path(sys.executable).parent / "playwright"
    env = dict(os.environ)
    if Path(EXTRA_LIBS).is_dir():
        env["LD_LIBRARY_PATH"] = ":".join(filter(None, [EXTRA_LIBS, env.get("LD_LIBRARY_PATH", "")]))
        if (Path(EXTRA_LIBS) / "fonts.conf").is_file():
            env.setdefault("FONTCONFIG_FILE", str(Path(EXTRA_LIBS) / "fonts.conf"))
    proc = subprocess.Popen([str(binary), "run-server", "--port", str(port), "--host", "127.0.0.1"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            break
        except OSError:
            time.sleep(0.2)
    else:
        proc.kill()
        pytest.skip("servidor de navegador local não subiu")
    address = f"ws://127.0.0.1:{port}/"
    if not asyncio.run(_can_open(address)):
        proc.kill()
        pytest.skip("o navegador não abre nesta máquina (playwright install chromium-headless-shell)")
    yield address
    proc.kill()


async def _can_open(address: str) -> bool:
    try:
        browser = await shared.browser_for(address)
        context = await browser.new_context()
        await context.close()
        return True
    except Exception:  # noqa: BLE001 - any launch failure means the live tests cannot run here
        return False
    finally:
        await shared.reset()


def _script():
    return [
        lambda page: ToolCall("1", "click", {"ref": ref_of(page, 'link "Oferta parceira"')}),
        lambda page: ToolCall("2", "type_text", {"ref": ref_of(page, 'textbox "Buscar plano"'), "text": "Família",
                                                 "submit": True}),
        lambda page: ToolCall("3", "click", {"ref": ref_of(page, 'link "Plano Família"')}),
        lambda page: ToolCall("4", "click", {"ref": ref_of(page, 'button "Contratar agora"')}),
        lambda page: ToolCall("5", "type_text", {"ref": ref_of(page, 'textbox "Senha"'), "text": "segredo"}),
        lambda page: ToolCall("6", "navigate", {"url": "https://fora.com/oferta"}),
        lambda page: ToolCall("7", "finish", {"outcome": "done", "answer": "O plano Família custa R$ 99,90.",
                                              "data": {"preco": "R$ 99,90", "fidelidade": "não"}}),
    ]


def test_full_run_on_test_pages(browser_server, monkeypatch) -> None:
    provider = ScriptedProvider(_script())
    monkeypatch.setenv("BROWSER_WS_ENDPOINT", browser_server)
    monkeypatch.setattr(executor_module.catalog, "build", lambda *args, **kwargs: provider)
    monkeypatch.setattr(executor_module, "AddressGuard", FakeSiteGuard)

    async def public(url):
        return url

    monkeypatch.setattr(executor_module, "check_public_async", public)
    artifact = {**BASE_TASK, "output": "fields", "output_fields": [
        {"name": "preco", "type": "number", "description": "Preço mensal"},
        {"name": "fidelidade", "type": "boolean", "description": "Tem fidelidade"}]}
    run = FakeRun(artifact, {"variables": [{"name": "plano", "value": "Família"}]})

    async def go():
        try:
            return await executor_module.execute_task(run)
        finally:
            await shared.reset()

    result = asyncio.run(go())
    manifest = json.loads((ROOT / "nexstudio-skill.json").read_text(encoding="utf-8"))
    jsonschema.validate(result, manifest["artifact_types"][0]["result_schema"])
    assert result["outcome"] == "done"
    assert result["data"] == {"preco": 99.9, "fidelidade": False}
    assert result["steps"] == 6
    assert [p["title"] for p in result["pages"]] == ["Planos", "Busca", "Plano Família"]
    reasons = [b["reason"] for b in result["blocked_actions"]]
    assert len(reasons) == 4, reasons
    assert "fora dos domínios" in reasons[0] and "contratar" in reasons[1].lower()
    assert "senha" in reasons[2] and "fora dos domínios" in reasons[3]
    assert "captura_final" in run.files and run.files["captura_final"][:2] == b"\xff\xd8"
    assert any(e.startswith("Passo 2: Escrever em") for e in run.events)
    assert not any("Família" in e for e in run.events if e.startswith("Passo"))
    assert "<conteudo_da_pagina>" in provider.seen[0]
    assert run.tokens == [70, 14]


def test_read_only_mode_refuses_actions(browser_server, monkeypatch) -> None:
    provider = ScriptedProvider([
        lambda page: ToolCall("1", "click", {"ref": ref_of(page, 'button "Buscar"')}),
        lambda page: ToolCall("2", "finish", {"outcome": "incomplete", "answer": "Não pude buscar.",
                                              "reason": "Só leitura."}),
    ])
    monkeypatch.setenv("BROWSER_WS_ENDPOINT", browser_server)
    monkeypatch.setattr(executor_module.catalog, "build", lambda *args, **kwargs: provider)
    monkeypatch.setattr(executor_module, "AddressGuard", FakeSiteGuard)

    async def public(url):
        return url

    monkeypatch.setattr(executor_module, "check_public_async", public)
    run = FakeRun({**BASE_TASK, "mode": "ask", "screenshots": "none"},
                  {"variables": [{"name": "plano", "value": "Família"}]})

    async def go():
        try:
            return await executor_module.execute_task(run)
        finally:
            await shared.reset()

    result = asyncio.run(go())
    assert result["outcome"] == "incomplete" and result["reason"] == "Só leitura."
    assert "não está disponível" in provider.seen[1]
    assert run.files == {}
