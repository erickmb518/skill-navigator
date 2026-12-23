# -*- coding: utf-8 -*-
"""
tests/helpers.py - Test doubles: a run that records events, a scripted model, and the base task.
"""
import re
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Callable, Dict, List, Optional

from navigator_core.providers.base import Message, Provider, Reply, ToolCall, ToolSpec

BASE_TASK: Dict[str, Any] = {
    "name": "Preço do Plano",
    "goal": "Encontre o preço do plano {{plano}} e diga se tem fidelidade.",
    "start_url": "https://exemplo.com.br/planos",
    "mode": "act",
    "variables": [{"name": "plano", "label": "Plano", "required": True}],
}


class FakeCall:
    """Call context with the person's keys."""

    def __init__(self, secrets: Optional[Dict[str, str]] = None) -> None:
        self.secrets = secrets or {}

    def secret(self, name: str) -> str:
        return self.secrets.get(name, "")


class FakeRun:
    """Stands for ``nexstudio_skill.Run``: records steps, logs, files and usage."""

    def __init__(self, artifact: Dict[str, Any], input: Dict[str, Any],
                 secrets: Optional[Dict[str, str]] = None) -> None:
        self.artifact = artifact
        self.input = input
        self.call = FakeCall(secrets)
        self.events: List[str] = []
        self.files: Dict[str, bytes] = {}
        self.tokens = [0, 0]
        self.cancel = False

    def check_cancelled(self) -> None:
        if self.cancel:
            raise RuntimeError("cancelled")

    async def sleep(self, seconds: float) -> None:
        return None

    @asynccontextmanager
    async def step(self, name: str, message: str = "") -> AsyncIterator[None]:
        self.events.append(message or name)
        yield

    async def log(self, message: str, *, level: str = "info", data: Any = None) -> None:
        self.events.append(f"{level}: {message}")

    async def save_file(self, filename: str, data: bytes, mime_type: str = "") -> Dict[str, Any]:
        self.files[filename] = data
        return {"id": filename}

    def add_usage(self, model: str, prompt_tokens: int, completion_tokens: int, cost_usd: Any = None) -> None:
        self.tokens[0] += prompt_tokens
        self.tokens[1] += completion_tokens


Step = Callable[[str], ToolCall]


def ref_of(page: str, pattern: str) -> int:
    """The ref number of the first snapshot line matching ``pattern``."""
    match = re.search(r"\[(\d+)\] " + pattern, page)
    assert match, f"elemento '{pattern}' não está na página:\n{page}"
    return int(match.group(1))


class ScriptedProvider(Provider):
    """A model that plays a fixed script; each step sees the latest page the agent received."""

    name = "scripted"
    label = "Roteiro"

    def __init__(self, steps: List[Step]) -> None:
        super().__init__("chave-de-teste", "roteiro")
        self.steps = list(steps)
        self.seen: List[str] = []
        self.page = ""

    async def complete(self, system: str, messages: List[Message], tools: List[ToolSpec]) -> Reply:
        last = messages[-1]
        text = last.text if last.role == "user" else "\n".join(r.content for r in last.results)
        self.seen.append(text)
        if "<conteudo_da_pagina>" in text:
            self.page = text
        call = self.steps.pop(0)(self.page)
        return Reply(text="", tool_calls=[call], raw=None, prompt_tokens=10, completion_tokens=2)
