# -*- coding: utf-8 -*-
"""
navigator_core/providers/openai.py - OpenAI (Chat Completions with tools).
"""
import json
from typing import Any, Dict, List

from navigator_core.providers.base import Message, Provider, Reply, ToolCall, ToolSpec

ENDPOINT = "https://api.openai.com/v1/chat/completions"


class OpenAIProvider(Provider):
    """Adapter for OpenAI models."""

    name = "openai"
    label = "OpenAI"

    async def complete(self, system: str, messages: List[Message], tools: List[ToolSpec]) -> Reply:
        chat: List[Dict[str, Any]] = [{"role": "system", "content": system}]
        for message in messages:
            chat.extend(self._messages(message))
        body = {
            "model": self.model,
            "messages": chat,
            "tools": [{"type": "function", "function": {"name": t.name, "description": t.description,
                                                         "parameters": t.parameters}} for t in tools],
            "tool_choice": "required",
        }
        data = await self.post(ENDPOINT, {"Authorization": f"Bearer {self.key}"}, body)
        choice = (data.get("choices") or [{}])[0].get("message") or {}
        calls = []
        for call in choice.get("tool_calls") or []:
            function = call.get("function") or {}
            try:
                args = json.loads(function.get("arguments") or "{}")
            except ValueError:
                args = {"_invalid_json": str(function.get("arguments") or "")[:500]}
            calls.append(ToolCall(str(call.get("id") or ""), str(function.get("name") or ""),
                                  args if isinstance(args, dict) else {}))
        usage = data.get("usage") or {}
        return Reply(text=str(choice.get("content") or ""), tool_calls=calls, raw=choice,
                     prompt_tokens=int(usage.get("prompt_tokens") or 0),
                     completion_tokens=int(usage.get("completion_tokens") or 0))

    @staticmethod
    def _messages(message: Message) -> List[Dict[str, Any]]:
        if message.role == "assistant":
            out: Dict[str, Any] = {"role": "assistant", "content": message.text or None}
            if message.tool_calls:
                out["tool_calls"] = [{"id": c.id, "type": "function",
                                      "function": {"name": c.name, "arguments": json.dumps(c.args, ensure_ascii=False)}}
                                     for c in message.tool_calls]
            return [out]
        if message.role == "tool":
            out_tool: List[Dict[str, Any]] = [{"role": "tool", "tool_call_id": r.id, "content": r.content}
                                              for r in message.results]
            images = [{"type": "file", "file": {"filename": "documento.pdf",
                                                 "file_data": f"data:{r.mime};base64,{r.image}"}}
                      if r.mime == "application/pdf" else
                      {"type": "image_url", "image_url": {"url": f"data:{r.mime};base64,{r.image}"}}
                      for r in message.results if r.image]  # a tool message cannot carry an image in Chat Completions
            if images:
                out_tool.append({"role": "user", "content": [{"type": "text", "text": "Imagem ou documento pedido."}] + images})
            return out_tool
        return [{"role": "user", "content": message.text}]
