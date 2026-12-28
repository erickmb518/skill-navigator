# -*- coding: utf-8 -*-
"""
navigator_core/providers/base.py - Provider-neutral conversation, tool specs and the HTTP call with retries.

The agent loop speaks only these types; each provider module turns them into its own API format. An assistant turn
keeps the provider's raw content (``raw``) so it goes back unchanged in the next request (some models require their
own signatures to be echoed). The key travels only in the request header and is never logged nor stored.
"""
import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import httpx

from navigator_core.errors import NavError

TIMEOUT = httpx.Timeout(120.0, connect=15.0)
RETRIES = 3
RETRY_STATUS = (429, 500, 502, 503, 504, 529)


@dataclass
class ToolSpec:
    """A tool offered to the model: name, description and JSON Schema of the arguments."""

    name: str
    description: str
    parameters: Dict[str, Any]


@dataclass
class ToolCall:
    """A tool call asked by the model."""

    id: str
    name: str
    args: Dict[str, Any]


@dataclass
class ToolResult:
    """The answer to one tool call. ``page`` marks a page snapshot (older ones are trimmed from the history);
    ``image`` is a screenshot in base64 (``mime``), kept only in the latest result that has one."""

    id: str
    name: str
    content: str
    page: bool = False
    image: str = ""
    mime: str = ""


@dataclass
class Message:
    """One turn: ``user`` (text), ``assistant`` (text, tool calls, raw) or ``tool`` (results)."""

    role: str
    text: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    results: List[ToolResult] = field(default_factory=list)
    raw: Any = None


@dataclass
class Reply:
    """What the model answered, with the tokens it used."""

    text: str
    tool_calls: List[ToolCall]
    raw: Any
    prompt_tokens: int = 0
    completion_tokens: int = 0


class Provider:
    """Base of the provider adapters: ``complete`` sends the conversation and returns the model's reply."""

    name = ""
    label = ""

    def __init__(self, key: str, model: str, client: Optional[httpx.AsyncClient] = None) -> None:
        self.key = key
        self.model = model
        self._client = client

    async def complete(self, system: str, messages: List[Message], tools: List[ToolSpec]) -> Reply:
        raise NotImplementedError

    async def post(self, url: str, headers: Dict[str, str], body: Dict[str, Any]) -> Dict[str, Any]:
        """
        POST with retries on rate limits, overload and network failures; key problems fail at once.

        @pattern Adapter / Retry
        @governedBy docs/errors.md
        @preExecution ``headers`` carry the person's key; ``body`` is the provider's request.
        @postExecution The decoded JSON answer, or ``NavError`` (``MODEL_KEY_REJECTED``, ``MODEL_FAILED``).
        """
        last = ""
        for attempt in range(RETRIES):
            try:
                if self._client is not None:
                    response = await self._client.post(url, headers=headers, json=body, timeout=TIMEOUT)
                else:
                    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                        response = await client.post(url, headers=headers, json=body)
            except httpx.HTTPError as exc:
                last = f"falha de rede ({type(exc).__name__})"
                await asyncio.sleep(2 ** attempt)
                continue
            if response.status_code in (401, 403) or _key_problem(response):
                raise NavError("MODEL_KEY_REJECTED", f"A sua chave {self.label} foi recusada.",
                               f"O fornecedor respondeu {response.status_code} (chave inválida, revogada ou sem "
                               "acesso a este modelo).",
                               f"Cadastre de novo a sua chave {self.label} em Minha Chave da habilidade e confira se "
                               "ela tem acesso ao modelo escolhido.")
            if response.status_code in RETRY_STATUS:
                last = f"o fornecedor respondeu {response.status_code}" + (
                    " (limite de uso da sua conta)" if response.status_code == 429 else "")
                await asyncio.sleep(2 ** (attempt + 1))
                continue
            if response.status_code >= 400:
                raise NavError("MODEL_FAILED", f"O modelo '{self.model}' recusou o pedido.",
                               f"O fornecedor respondeu {response.status_code}: {_message(response)}",
                               "Confira o nome do modelo na tarefa (vazio usa o padrão do fornecedor) e se a sua "
                               "conta tem acesso a ele.")
            try:
                return response.json()
            except ValueError:
                last = "a resposta do fornecedor não é JSON"
        raise NavError("MODEL_FAILED", f"O modelo '{self.model}' não respondeu.",
                       f"Depois de {RETRIES} tentativas, {last}.",
                       "Tente de novo em alguns minutos; se for limite de uso, confira o saldo da sua conta.")


def _key_problem(response: httpx.Response) -> bool:
    """True for a 400 that is about the key (Gemini answers an invalid key with 400, not 401)."""
    if response.status_code != 400:
        return False
    text = _message(response).lower()
    return "api key" in text or "api_key" in text


def _message(response: httpx.Response) -> str:
    """Short error text of a provider answer (never echoes headers, so the key cannot leak)."""
    try:
        data = response.json()
    except ValueError:
        return response.text[:200]
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        return str(error.get("message") or error)[:300]
    return str(error or data)[:300]
