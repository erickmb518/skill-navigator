# -*- coding: utf-8 -*-
"""
navigator_core/providers/anthropic.py - Anthropic Claude (Messages API with tool use).

The model's own content blocks go back unchanged (``raw``).
"""
from typing import Any, Dict, List

from navigator_core.providers.base import Message, Provider, Reply, ToolCall, ToolSpec

ENDPOINT = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
MAX_TOKENS = 4096


class AnthropicProvider(Provider):
    """Adapter for Claude models."""

    name = "anthropic"
    label = "Claude"

    async def complete(self, system: str, messages: List[Message], tools: List[ToolSpec]) -> Reply:
        body = {
            "model": self.model,
            "max_tokens": MAX_TOKENS,
            "system": system,
            "messages": [self._message(m) for m in messages],
            "tools": [{"name": t.name, "description": t.description, "input_schema": t.parameters} for t in tools],
            "tool_choice": {"type": "any"},
        }
        headers = {"x-api-key": self.key, "anthropic-version": API_VERSION}
        data = await self.post(ENDPOINT, headers, body)
        blocks = data.get("content") or []
        text, calls = "", []
        for block in blocks:
            if block.get("type") == "tool_use":
                calls.append(ToolCall(str(block.get("id") or ""), str(block.get("name") or ""),
                                      dict(block.get("input") or {})))
            elif block.get("type") == "text":
                text += str(block.get("text") or "")
        usage = data.get("usage") or {}
        return Reply(text=text, tool_calls=calls, raw=blocks,
                     prompt_tokens=int(usage.get("input_tokens") or 0),
                     completion_tokens=int(usage.get("output_tokens") or 0))

    @staticmethod
    def _message(message: Message) -> Dict[str, Any]:
        if message.role == "assistant":
            if message.raw:
                return {"role": "assistant", "content": message.raw}
            content: List[Dict[str, Any]] = [{"type": "text", "text": message.text}] if message.text else []
            content += [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.args} for c in message.tool_calls]
            return {"role": "assistant", "content": content}
        if message.role == "tool":
            return {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": r.id,
                 "content": ([{"type": "text", "text": r.content},
                              {"type": "document" if r.mime == "application/pdf" else "image",
                               "source": {"type": "base64", "media_type": r.mime, "data": r.image}}]
                             if r.image else r.content)} for r in message.results]}
        return {"role": "user", "content": message.text}
