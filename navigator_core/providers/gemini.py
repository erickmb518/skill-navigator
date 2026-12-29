# -*- coding: utf-8 -*-
"""
navigator_core/providers/gemini.py - Google Gemini (generateContent with function calling).

The model's own turn goes back exactly as it came (``raw`` parts), because Gemini requires its thought signatures to
be echoed in multi-turn function calling. Tool argument schemas are reduced to the subset the API accepts.
"""
from typing import Any, Dict, List

from navigator_core.providers.base import Message, Provider, Reply, ToolCall, ToolSpec

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# Keywords Gemini refuses or answers with a bare "invalid argument" to (length and size limits stay in the other
# providers' schemas; the extension checks them anyway).
_DROP = ("additionalProperties", "$schema", "default", "maxItems", "minItems", "maxLength", "minLength", "pattern")


def gemini_schema(schema: Any) -> Any:
    """Copy of a JSON Schema without the keywords Gemini refuses."""
    if isinstance(schema, dict):
        return {k: gemini_schema(v) for k, v in schema.items() if k not in _DROP}
    if isinstance(schema, list):
        return [gemini_schema(v) for v in schema]
    return schema


class GeminiProvider(Provider):
    """Adapter for Gemini models."""

    name = "gemini"
    label = "Gemini"

    async def complete(self, system: str, messages: List[Message], tools: List[ToolSpec]) -> Reply:
        body: Dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [self._content(m) for m in messages],
            "tools": [{"functionDeclarations": [
                {"name": t.name, "description": t.description, "parameters": gemini_schema(t.parameters)}
                for t in tools]}],
            "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
        }
        data = await self.post(ENDPOINT.format(model=self.model), {"x-goog-api-key": self.key}, body)
        candidates = data.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        text, calls = "", []
        for index, part in enumerate(parts):
            if "functionCall" in part:
                call = part["functionCall"]
                calls.append(ToolCall(str(call.get("id") or f"call_{index}"), str(call.get("name") or ""),
                                      dict(call.get("args") or {})))
            elif part.get("text") and not part.get("thought"):
                text += str(part["text"])
        usage = data.get("usageMetadata") or {}
        return Reply(text=text, tool_calls=calls, raw=parts,
                     prompt_tokens=int(usage.get("promptTokenCount") or 0),
                     completion_tokens=int(usage.get("candidatesTokenCount") or 0)
                     + int(usage.get("thoughtsTokenCount") or 0))

    @staticmethod
    def _content(message: Message) -> Dict[str, Any]:
        if message.role == "assistant":
            if message.raw:
                return {"role": "model", "parts": message.raw}
            parts: List[Dict[str, Any]] = [{"text": message.text}] if message.text else []
            parts += [{"functionCall": {"name": c.name, "args": c.args}} for c in message.tool_calls]
            return {"role": "model", "parts": parts or [{"text": ""}]}
        if message.role == "tool":
            # A screenshot or PDF goes inside its own functionResponse ("parts"): Gemini 3 refuses a function
            # response turn followed by loose inlineData ("Requests ending with a model turn are not supported").
            parts = []
            for r in message.results:
                response: Dict[str, Any] = {"name": r.name, "response": {"content": r.content}}
                if r.image:
                    response["parts"] = [{"inlineData": {"mimeType": r.mime, "data": r.image}}]
                parts.append({"functionResponse": response})
            return {"role": "user", "parts": parts}
        return {"role": "user", "parts": [{"text": message.text}]}
