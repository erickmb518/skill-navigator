# -*- coding: utf-8 -*-
"""
navigator_core/agent/loop.py - The agent loop: model → tool → result → model, until ``finish``.

There is no step limit. A run ends when the model calls ``finish``, when the person cancels, when the execution time
is about to run out (the run then ends as ``incomplete`` with what it has), or when ten tool calls in a row fail or are
refused (the agent is stuck). Each tool call is one step in the execution history; typed text is not written there.
Only the two latest page snapshots stay in the conversation, older ones are replaced by a short note, so long runs
keep a bounded context.
"""
import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from navigator_core.agent.actions import Toolbox
from navigator_core.agent.prompt import goal_message, system_prompt
from navigator_core.agent.tools import tools_for
from navigator_core.providers.base import Message, Provider, ToolCall, ToolResult
from navigator_core.task import Task

STUCK_AFTER = 10
REPEAT_WARN = 3
KEEP_PAGES = 2
NUDGES = 3
OLD_PAGE = "[leitura antiga da página omitida; use a mais recente]"


@dataclass
class Outcome:
    """How the agent ended."""

    outcome: str
    answer: str
    data: Dict[str, Any]
    reason: str
    steps: int
    blocked: List[Dict[str, str]] = field(default_factory=list)
    pages: List[Dict[str, str]] = field(default_factory=list)


def describe(call: ToolCall) -> str:
    """One line for the execution history (typed text and values are left out)."""
    args = call.args
    texts = {
        "read_page": f"Ler a página (parte {args.get('part') or 1})",
        "find_text": "Procurar texto na página",
        "scroll": "Rolar a página para " + ("cima" if args.get("direction") == "up" else "baixo"),
        "navigate": f"Abrir {str(args.get('url') or '')[:160]}",
        "go_back": "Voltar à página anterior",
        "click": f"Clicar em [{args.get('ref')}]",
        "type_text": f"Escrever em [{args.get('ref')}]" + (" e enviar" if args.get("submit") else ""),
        "select_option": f"Escolher opção em [{args.get('ref')}]",
        "press_key": f"Apertar {str(args.get('key') or '')[:20]}",
        "wait": "Esperar a página",
    }
    return texts.get(call.name, call.name)


def trimmed(messages: List[Message]) -> List[Message]:
    """The conversation with only the latest page snapshots in full and only the latest screenshot."""
    seen = 0
    image_seen = False
    out: List[Message] = []
    for message in reversed(messages):
        if message.role != "tool":
            out.append(message)
            continue
        results = []
        for result in reversed(message.results):
            if result.page:
                seen += 1
                if seen > KEEP_PAGES:
                    result = ToolResult(result.id, result.name, OLD_PAGE)
            if result.image:
                if image_seen:
                    result = ToolResult(result.id, result.name, f"{result.content} [imagem antiga omitida]",
                                        page=result.page)
                image_seen = True
            results.append(result)
        out.append(Message("tool", results=list(reversed(results))))
    return list(reversed(out))


class Agent:
    """One run of the agent over an open browser session."""

    def __init__(self, run: Any, task: Task, provider: Provider, toolbox: Toolbox, deadline: float,
                 screenshot_each: Optional[Any] = None) -> None:
        self.run = run
        self.task = task
        self.provider = provider
        self.toolbox = toolbox
        self.deadline = deadline
        self.screenshot_each = screenshot_each
        self.steps = 0

    def _end(self, outcome: str, answer: str, reason: str, data: Optional[Dict[str, Any]] = None) -> Outcome:
        return Outcome(outcome, answer, data or {}, reason, self.steps, self.toolbox.blocked, self.toolbox.pages)

    async def execute(self, values: Dict[str, str], start_url: str) -> Outcome:
        """
        Run the loop from the start page.

        @pattern Agent loop / Mediator
        @governedBy docs/overview.md
        @preExecution The session is open on ``start_url``; the provider has the person's key.
        @postExecution ``Outcome`` (``done`` or ``incomplete``); ``Cancelled`` and ``NavError`` propagate.
        """
        session = self.toolbox.session
        await self.toolbox.note_page()
        first = await session.snapshot(1)
        system = system_prompt(self.task, self.toolbox.domains)
        tools = tools_for(self.task)
        messages = [Message("user", text=goal_message(self.task, values, start_url, first))]
        failures, nudges, repeats, last_sig = 0, 0, 0, ""
        while True:
            self.run.check_cancelled()
            if time.monotonic() >= self.deadline:
                return self._end("incomplete", "O tempo da execução acabou antes de o agente terminar.",
                                 "Tempo esgotado.")
            reply = await self.provider.complete(system, trimmed(messages), tools)
            self.run.add_usage(self.provider.model, reply.prompt_tokens, reply.completion_tokens)
            self.run.check_cancelled()
            messages.append(Message("assistant", text=reply.text, tool_calls=reply.tool_calls, raw=reply.raw))
            if not reply.tool_calls:
                nudges += 1
                if nudges >= NUDGES:
                    if reply.text.strip():
                        return self._end("done", reply.text.strip(), "")
                    return self._end("incomplete", "O modelo parou de responder com ações.", "Sem resposta.")
                messages.append(Message("user", text="Responda chamando uma ferramenta; para terminar, use 'finish'."))
                continue
            results: List[ToolResult] = []
            for call in reply.tool_calls:
                if call.name == "finish":
                    return self._finish(call.args)
                result = await self._step(call)
                signature = call.name + json.dumps(call.args, sort_keys=True, ensure_ascii=False)
                repeats = repeats + 1 if signature == last_sig else 1
                last_sig = signature
                if repeats >= REPEAT_WARN:
                    result.content += (f"\nAtenção: você repetiu a mesma ação {repeats} vezes. Se nada mudou, tente "
                                       "outro caminho ou termine com 'finish'.")
                failed = result.content.startswith(("Erro:", "Bloqueado:"))
                failures = failures + 1 if failed else 0
                results.append(result)
            messages.append(Message("tool", results=results))
            if failures >= STUCK_AFTER:
                return self._end("incomplete", f"O agente ficou preso: {STUCK_AFTER} ações seguidas falharam ou "
                                 "foram bloqueadas.", "Sem progresso.")

    async def _step(self, call: ToolCall) -> ToolResult:
        self.steps += 1
        label = describe(call)
        async with self.run.step(f"passo_{self.steps}", f"Passo {self.steps}: {label}"):
            result = await self.toolbox.run(call)
            if result.content.startswith("Bloqueado:"):
                await self.run.log(result.content.split(". ")[0][:300], level="warning")
            elif result.content.startswith("Erro:"):
                await self.run.log(result.content[:300], level="warning")
            if self.screenshot_each is not None:
                await self.screenshot_each(self.steps)
        return result

    def _finish(self, args: Dict[str, Any]) -> Outcome:
        outcome = "done" if str(args.get("outcome") or "") == "done" else "incomplete"
        data = args.get("data") if isinstance(args.get("data"), dict) else {}
        return self._end(outcome, str(args.get("answer") or "").strip(), str(args.get("reason") or "").strip(), data)
