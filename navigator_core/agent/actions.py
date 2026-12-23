# -*- coding: utf-8 -*-
"""
navigator_core/agent/actions.py - Runs one tool call of the model on the run's browser and writes the answer.

Every action that can change the page answers with a fresh page snapshot, so the model always acts on current refs.
Refusals (outside the mode, outside the allowed domains, sensitive action blocked) and failures of the page answer
the model with what happened and what to do; they never stop the run by themselves.
"""
import asyncio
from typing import Any, Dict, List

from navigator_core.agent import sensitive
from navigator_core.agent.prompt import page_block
from navigator_core.agent.tools import ACT_TOOLS, READ_TOOLS
from navigator_core.browser.session import BrowserSession
from navigator_core.errors import NavError
from navigator_core.providers.base import ToolCall, ToolResult
from navigator_core.safe_url import domain_allowed, normalize_url
from navigator_core.task import Task

CHANGES_PAGE = ("navigate", "go_back", "click", "type_text", "select_option", "press_key", "scroll", "wait")


class Toolbox:
    """The browser tools of one run, with what they blocked and the pages they visited."""

    def __init__(self, session: BrowserSession, task: Task, domains: tuple) -> None:
        self.session = session
        self.task = task
        self.domains = domains
        self.allowed = ACT_TOOLS if task.mode == "act" else READ_TOOLS
        self.blocked: List[Dict[str, str]] = []
        self.pages: List[Dict[str, str]] = []

    async def note_page(self) -> None:
        """Record the current page in the visited list (once per address)."""
        url = self.session.url
        if url and url != "about:blank" and all(p["url"] != url for p in self.pages):
            self.pages.append({"url": url[:500], "title": (await self.session.title())[:200]})

    async def run(self, call: ToolCall) -> ToolResult:
        """
        Execute ``call`` and return the text answer for the model.

        @pattern Command
        @governedBy .agents/ARCHITECT.md#seguranca
        @preExecution The session is open; ``call`` came from the model (untrusted arguments).
        @postExecution A ``ToolResult``; ``page`` is True when it carries a page snapshot.
        """
        if call.name not in self.allowed or call.name == "finish":
            return ToolResult(call.id, call.name, f"Erro: a ferramenta '{call.name}' não está disponível nesta "
                              "tarefa. Use só as ferramentas oferecidas.")
        try:
            note = await self._dispatch(call.name, call.args)
        except NavError as exc:
            return ToolResult(call.id, call.name, f"Erro: {exc.what} {exc.why} {exc.fix}")
        except (TypeError, ValueError, KeyError) as exc:
            return ToolResult(call.id, call.name, f"Erro: argumentos inválidos para '{call.name}' ({exc}).")
        except Exception as exc:  # noqa: BLE001 - page failures (timeout, element covered) go back to the model
            first = str(exc).splitlines()[0][:200] if str(exc) else type(exc).__name__
            return ToolResult(call.id, call.name, f"Erro: a ação '{call.name}' falhou na página: {first}. Leia a "
                              "página de novo e tente outro caminho.")
        if note.startswith("Bloqueado:") or call.name not in CHANGES_PAGE:
            return ToolResult(call.id, call.name, note, page=note.startswith("Página atual"))
        return ToolResult(call.id, call.name, await self._after(note), page=True)

    async def _dispatch(self, name: str, args: Dict[str, Any]) -> str:
        session = self.session
        if name == "read_page":
            return page_block(await session.snapshot(int(args.get("part") or 1)))
        if name == "find_text":
            lines = session.find(str(args["query"]))
            return "\n".join(lines) if lines else "Nada encontrado na última leitura da página."
        if name == "scroll":
            await session.scroll(str(args.get("direction") or "down"))
            return "Página rolada."
        if name == "wait":
            await asyncio.sleep(min(max(int(args.get("seconds") or 1), 1), 10))
            await session.settle()
            return "Espera concluída."
        if name == "navigate":
            return await self._navigate(str(args["url"]))
        if name == "go_back":
            await session.back()
            return "Voltou para a página anterior."
        return await self._act(name, args)

    async def _navigate(self, url: str) -> str:
        target, host = normalize_url(url)
        if not domain_allowed(host, self.domains):
            return self._block("navigate", target, f"abrir '{host}', fora dos domínios permitidos")
        await self.session.goto(target)
        return f"Abriu {target}."

    async def _act(self, name: str, args: Dict[str, Any]) -> str:
        session = self.session
        if name == "press_key":
            key = str(args["key"])
            if key.lower() == "enter" and self.task.sensitive_actions == "block":
                why = sensitive.reason("press_key", await session.describe_focused())
                if why:
                    return self._block(name, key, why)
            await session.press(key)
            return f"Tecla {key} apertada."
        ref = int(args["ref"])
        element = await session.describe(ref)
        submit = bool(args.get("submit"))
        if self.task.sensitive_actions == "block":
            why = sensitive.reason(name, element, submit)
            if why:
                return self._block(name, f"[{ref}] {element.get('name') or ''}".strip(), why)
        if name == "click":
            await session.click(ref)
            return f"Clicou em [{ref}]."
        if name == "type_text":
            await session.type_text(ref, str(args["text"]), submit)
            return f"Escreveu em [{ref}]" + (" e apertou Enter." if submit else ".")
        chosen = await session.select(ref, str(args["option"]))
        return f"Escolheu {', '.join(chosen) or 'a opção'} em [{ref}]."

    def _block(self, action: str, target: str, why: str) -> str:
        self.blocked.append({"action": action, "target": target[:200], "reason": why[:300]})
        if "domínios" in why:
            return (f"Bloqueado: {why}. Fique nos domínios permitidos ou termine com outcome='incomplete' "
                    "explicando o que faltou.")
        return (f"Bloqueado: {why}. A tarefa não permite ações sensíveis. Não tente contornar: termine com "
                "outcome='incomplete' explicando o que faltou para concluir.")

    async def _after(self, note: str) -> str:
        """The note of the action plus what changed: refused navigation, dialogs and the new page."""
        lines = [note]
        refused = self.session.guard.refused_navigation
        if refused:
            self.blocked.append({"action": "navigate", "target": refused[:200],
                                 "reason": "página fora dos domínios permitidos"})
            lines.append(f"A página tentou abrir {refused[:200]}, fora dos domínios permitidos; a navegação foi "
                         "bloqueada.")
            self.session.guard.refused_navigation = ""
            await self.session.recover()
        if self.session.dialogs:
            lines.append("Diálogos da página: " + " | ".join(self.session.dialogs))
            self.session.dialogs.clear()
        await self.note_page()
        lines.append(page_block(await self.session.snapshot(1)))
        return "\n".join(lines)
