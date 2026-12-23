# -*- coding: utf-8 -*-
"""
tests/test_providers.py - The three AI adapters against recorded-shape answers (no network), keys and retries.
"""
import asyncio
import json

import httpx
import pytest

from navigator_core.errors import NavError
from navigator_core.providers import base, catalog
from navigator_core.providers.base import Message, ToolCall, ToolResult, ToolSpec

TOOLS = [ToolSpec("click", "Clica.", {"type": "object", "properties": {"ref": {"type": "integer"}},
                                       "required": ["ref"], "additionalProperties": False})]
HISTORY = [
    Message("user", text="Objetivo: achar o preço"),
    Message("assistant", tool_calls=[ToolCall("c1", "click", {"ref": 3})]),
    Message("tool", results=[ToolResult("c1", "click", "Clicou em [3].")]),
]
ANSWERS = {
    "gemini": {"candidates": [{"content": {"parts": [
        {"functionCall": {"name": "click", "args": {"ref": 7}}, "thoughtSignature": "sig"}]}}],
        "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 5, "thoughtsTokenCount": 3}},
    "openai": {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
        {"id": "call_9", "type": "function", "function": {"name": "click", "arguments": "{\"ref\": 7}"}}]}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 8}},
    "anthropic": {"content": [{"type": "tool_use", "id": "tu_1", "name": "click", "input": {"ref": 7}}],
                  "usage": {"input_tokens": 100, "output_tokens": 8}},
}


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize("name", ["gemini", "openai", "anthropic"])
def test_adapter_round_trip(name) -> None:
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent["url"] = str(request.url)
        sent["headers"] = dict(request.headers)
        sent["body"] = json.loads(request.content)
        return httpx.Response(200, json=ANSWERS[name])

    async def go():
        async with _client(handler) as client:
            provider = catalog.build(name, "", lambda key: "chave-da-pessoa", client)
            return await provider.complete("sistema", HISTORY, TOOLS)

    reply = asyncio.run(go())
    assert [(c.name, c.args) for c in reply.tool_calls] == [("click", {"ref": 7})]
    assert reply.prompt_tokens == 100 and reply.completion_tokens == 8
    body = json.dumps(sent["body"])
    assert "chave-da-pessoa" not in body
    assert "chave-da-pessoa" in json.dumps(sent["headers"])
    assert "Clicou em [3]." in body
    if name == "gemini":
        assert "additionalProperties" not in body
        assert catalog.PROVIDERS["gemini"].default_model in sent["url"]
    else:
        assert sent["body"]["model"] == catalog.PROVIDERS[name].default_model


def test_gemini_echoes_its_own_parts() -> None:
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json=ANSWERS["gemini"])

    async def go():
        async with _client(handler) as client:
            provider = catalog.build("gemini", "gemini-x", lambda key: "k", client)
            reply = await provider.complete("s", HISTORY[:1], TOOLS)
            history = [*HISTORY[:1], Message("assistant", tool_calls=reply.tool_calls, raw=reply.raw),
                       Message("tool", results=[ToolResult("call_0", "click", "ok")])]
            await provider.complete("s", history, TOOLS)

    asyncio.run(go())
    assert sent[1]["contents"][1]["parts"][0]["thoughtSignature"] == "sig"


def test_missing_and_rejected_keys(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(NavError) as exc:
        catalog.build("openai", "", lambda key: "")
    assert exc.value.code == "MODEL_KEY_MISSING"

    async def go():
        async with _client(lambda request: httpx.Response(401, json={"error": {"message": "bad key"}})) as client:
            await catalog.build("anthropic", "", lambda key: "k", client).complete("s", HISTORY[:1], TOOLS)

    with pytest.raises(NavError) as rejected:
        asyncio.run(go())
    assert rejected.value.code == "MODEL_KEY_REJECTED"

    async def gemini():
        answer = {"error": {"code": 400, "message": "API key not valid. Please pass a valid API key."}}
        async with _client(lambda request: httpx.Response(400, json=answer)) as client:
            await catalog.build("gemini", "", lambda key: "k", client).complete("s", HISTORY[:1], TOOLS)

    with pytest.raises(NavError) as invalid:
        asyncio.run(gemini())
    assert invalid.value.code == "MODEL_KEY_REJECTED"


def test_retries_then_fails(monkeypatch) -> None:
    calls = []

    async def no_sleep(seconds):
        calls.append(seconds)

    monkeypatch.setattr(base.asyncio, "sleep", no_sleep)

    async def go(status):
        async with _client(lambda request: httpx.Response(status, json={"error": {"message": "x"}})) as client:
            await catalog.build("openai", "", lambda key: "k", client).complete("s", HISTORY[:1], TOOLS)

    with pytest.raises(NavError) as exc:
        asyncio.run(go(429))
    assert exc.value.code == "MODEL_FAILED" and "limite de uso" in exc.value.why
    assert len(calls) == base.RETRIES
    with pytest.raises(NavError) as bad:
        asyncio.run(go(400))
    assert bad.value.code == "MODEL_FAILED" and "400" in bad.value.why
