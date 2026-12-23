# -*- coding: utf-8 -*-
"""
navigator_core/executor.py - The executor of the ``task`` artifact (``browse_execute``).

Order of a run, every check before anything costs money or opens a page:
1. the task's own rules (same as ``browse_validate``) and the variables of the input;
2. the start address (input override or the task's, variables filled): allowed domain and not internal;
3. ``preview`` stops here with what the agent would receive (no browser, no model: the acceptance scenarios use it);
4. the person's key for the chosen provider, the browser server, then the public-address check of the start page;
5. the agent loop, then the final screenshot and the result.
"""
import time
from typing import Any, Dict, Optional

from nexstudio_skill import Run, SkillFailure

from navigator_core.agent.actions import Toolbox
from navigator_core.agent.loop import Agent
from navigator_core.browser.guard import AddressGuard
from navigator_core.browser.session import BrowserSession, endpoint
from navigator_core.errors import NavError
from navigator_core.providers import catalog
from navigator_core.result import preview_result, run_result
from navigator_core.safe_url import check_public_async
from navigator_core.task import check_start, effective_domains, fill, first_problem, input_values, task_from_artifact

MAX_DURATION = 3600
END_MARGIN = 45
FINAL_SHOT = "captura_final"


def _failure(exc: NavError) -> SkillFailure:
    return SkillFailure(exc.code, exc.what[:500], exc.why[:1000], exc.fix[:1000])


async def execute_task(run: Run, client: Optional[Any] = None) -> Dict[str, Any]:
    """
    Run a task: preview or the real agent.

    @pattern Command / Facade
    @governedBy docs/errors.md
    @preExecution ``run.artifact`` passed the JSON Schema; ``run.input`` follows ``input_schema``.
    @postExecution Result in ``result_schema``; expected failures as ``SkillFailure`` with a documented code.
    """
    started = time.monotonic()
    try:
        return await _execute(run, started, client)
    except NavError as exc:
        raise _failure(exc) from None


async def _execute(run: Run, started: float, client: Optional[Any]) -> Dict[str, Any]:
    task = task_from_artifact(run.artifact)
    problem = first_problem(task)
    if problem is not None:
        raise problem
    pause = float(run.input.get("pause_seconds") or 0)
    if pause:
        async with run.step("pausa", f"Pausa de {pause:g} s antes de começar"):
            await run.sleep(pause)
    values = input_values(task, run.input.get("variables"))
    raw_start = str(run.input.get("start_url") or "").strip() or task.start_url
    task_start = fill(task.start_url, values)
    start_url = check_start(task, fill(raw_start, values), task_start)
    domains = effective_domains(task, task_start)
    if str(run.input.get("mode") or "run") == "preview":
        async with run.step("previa", "Prévia da tarefa"):
            return preview_result(task, values, start_url, domains)

    async with run.step("preparo", "Preparar o agente e o navegador"):
        provider = catalog.build(task.provider, task.model, run.call.secret, client)
        address = endpoint()
        await check_public_async(start_url)
    session = BrowserSession(AddressGuard(domains), accept_dialogs=task.sensitive_actions == "allow")
    try:
        async with run.step("abrir", f"Abrir {start_url[:160]}"):
            await session.open(address)
            await session.goto(start_url)
            if session.guard.refused_navigation:
                raise NavError("DOMAIN_NOT_ALLOWED", "O endereço inicial redirecionou para fora dos domínios "
                               "permitidos.", f"Destino: {session.guard.refused_navigation[:200]}.",
                               "Acrescente o domínio de destino em Domínios Permitidos ou use outro endereço.")

        async def shot(step: int) -> None:
            await run.save_file(f"passo_{step:03d}", await session.screenshot(), "image/jpeg")

        deadline = started + MAX_DURATION - END_MARGIN
        agent = Agent(run, task, provider, Toolbox(session, task, domains), deadline,
                      shot if task.screenshots == "each" else None)
        outcome = await agent.execute(values, start_url)
        if task.screenshots in ("final", "each"):
            async with run.step("captura", "Captura da tela final"):
                try:
                    await run.save_file(FINAL_SHOT, await session.screenshot(), "image/jpeg")
                except Exception as exc:  # noqa: BLE001 - a missing picture never discards the result
                    await run.log(f"Não foi possível capturar a tela final ({type(exc).__name__}).", level="warning")
    finally:
        await session.close()
    return run_result(task, outcome, time.monotonic() - started)
