# -*- coding: utf-8 -*-
"""
navigator_core/providers/nexstudio.py - The AI model of nexStudio itself (contract 1.5, ``platform_model``).

nexStudio runs the model with the credentials configured on the platform; the plugin never sees a provider key. Each
tool call made for a person brings ``X-Model-Url`` and a short ``X-Model-Token`` (5 minutes, at most 40 model calls).
The conversation goes in the Gemini shape and the model's own parts come back unchanged, so the thought signatures are
echoed in the next turn exactly as with Gemini directly. nexStudio records the cost; this adapter reports the tokens
with ``provider = "nexstudio"`` only for display.
"""
import asyncio
from typing import Any, Dict, List, Optional

import httpx

from navigator_core.errors import NavError
from navigator_core.providers.base import TIMEOUT, Message, Provider, Reply, ToolCall, ToolSpec
from navigator_core.providers.gemini import GeminiProvider, gemini_schema

RETRY_STATUS = (502, 503, 504)
RETRIES = 2


class NexStudioProvider(Provider):
    """Adapter that asks nexStudio for the model call (``key`` is the model token of this tool call)."""

    name = "nexstudio"
    label = "IA do nexStudio"

    def __init__(self, key: str, model: str, client: Optional[httpx.AsyncClient] = None, url: str = "") -> None:
        super().__init__(key, model, client)
        self.url = url

    async def complete(self, system: str, messages: List[Message], tools: List[ToolSpec]) -> Reply:
        body: Dict[str, Any] = {
            "model": self.model, "system": system,
            "contents": [GeminiProvider._content(m) for m in messages],
            "tools": [{"name": t.name, "description": t.description, "parameters": gemini_schema(t.parameters)}
                      for t in tools],  # the platform model is Gemini: same schema subset
            "tool_mode": "ANY" if tools else "AUTO",
        }
        data = await self._send(body)
        self.model = str(data.get("model") or self.model)
        parts = data.get("parts") if isinstance(data.get("parts"), list) else []
        text, calls = "", []
        for index, part in enumerate(parts):
            if not isinstance(part, dict):
                continue
            if "functionCall" in part:
                call = part["functionCall"] or {}
                calls.append(ToolCall(str(call.get("id") or f"call_{index}"), str(call.get("name") or ""),
                                      dict(call.get("args") or {})))
            elif part.get("text") and not part.get("thought"):
                text += str(part["text"])
        return Reply(text=text, tool_calls=calls, raw=parts, prompt_tokens=int(data.get("prompt_tokens") or 0),
                     completion_tokens=int(data.get("completion_tokens") or 0))

    async def _send(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """
        POST the conversation to nexStudio, retrying only when the platform model did not answer.

        @pattern Adapter / Retry
        @governedBy docs/errors.md
        @preExecution ``self.url`` and ``self.key`` from the headers of this tool call.
        @postExecution The decoded answer, or ``NavError`` (``PLATFORM_MODEL_REFUSED``, ``MODEL_FAILED``).
        """
        headers = {"Authorization": f"Bearer {self.key}"}
        last = ""
        for attempt in range(RETRIES):
            try:
                if self._client is not None:
                    response = await self._client.post(self.url, headers=headers, json=body, timeout=TIMEOUT)
                else:
                    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                        response = await client.post(self.url, headers=headers, json=body)
            except httpx.HTTPError as exc:
                last = f"falha de rede ({type(exc).__name__})"
                await asyncio.sleep(1 + attempt)
                continue
            if response.status_code in RETRY_STATUS:
                last = _detail(response)
                await asyncio.sleep(1 + attempt)
                continue
            if response.status_code >= 400:
                raise _refused(response)
            try:
                return response.json()
            except ValueError:
                last = "a resposta do nexStudio não é JSON"
        raise NavError("MODEL_FAILED", "A IA do nexStudio não respondeu.", f"Depois de {RETRIES} tentativas: {last}",
                       "Tente de novo em instantes; se continuar, avise quem administra o nexStudio.")


def _detail(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return f"o nexStudio respondeu {response.status_code}"
    return str((data or {}).get("detail") or f"o nexStudio respondeu {response.status_code}")[:400]


def _refused(response: httpx.Response) -> NavError:
    status = response.status_code
    if status in (401, 403):
        fix = ("Entre de novo pela extensão. Se continuar, peça a quem administra o nexStudio para atualizar a "
               "Navegação Auxiliada para a versão com IA do nexStudio.")
    elif status == 429:
        fix = "Mande uma nova mensagem: cada mensagem traz uma cota nova de chamadas."
    else:
        fix = "Comece uma nova conversa; se continuar, avise quem administra o nexStudio."
    return NavError("PLATFORM_MODEL_REFUSED", "A IA do nexStudio recusou o pedido.",
                    f"O nexStudio respondeu {status}: {_detail(response)}", fix)
