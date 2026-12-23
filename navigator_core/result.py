# -*- coding: utf-8 -*-
"""
navigator_core/result.py - The run result (``result_schema`` of ``task``) and the preview of a task.

``data`` keeps only the task's fields, converted to the declared type when the model wrote them as text ("12,5" →
12.5, "sim" → true); a value that cannot be converted is left out rather than invented.
"""
import re
from typing import Any, Dict, List, Optional

from navigator_core.agent.loop import Outcome
from navigator_core.agent.tools import tools_for
from navigator_core.providers.catalog import PROVIDERS, model_for
from navigator_core.task import Task, fill

_TRUE = {"true", "sim", "yes", "1", "verdadeiro"}
_FALSE = {"false", "nao", "não", "no", "0", "falso"}


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    text = re.sub(r"[^\d,.\-]", "", str(value))
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".") if text.rfind(",") > text.rfind(".") else text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return float(text) if text not in ("", "-", ".") else None
    except ValueError:
        return None


def coerce(task: Task, data: Dict[str, Any]) -> Dict[str, Any]:
    """The task's fields from ``data``, each in its declared type (unconvertible values left out)."""
    out: Dict[str, Any] = {}
    for spec in task.output_fields:
        if spec.name not in data or data[spec.name] is None:
            continue
        value = data[spec.name]
        if spec.type == "number":
            value = _number(value)
        elif spec.type == "boolean" and not isinstance(value, bool):
            text = str(value).strip().lower()
            value = True if text in _TRUE else False if text in _FALSE else None
        elif spec.type == "list":
            value = [str(v) for v in value] if isinstance(value, list) else [str(value)]
        else:
            value = value if isinstance(value, str) else str(value)
        if value is not None:
            out[spec.name] = value
    return out


def run_result(task: Task, outcome: Outcome, duration: float) -> Dict[str, Any]:
    """The result of a real run."""
    return {
        "mode": "run",
        "outcome": outcome.outcome,
        "answer": outcome.answer or ("Tarefa concluída." if outcome.outcome == "done" else "Tarefa não concluída."),
        "data": coerce(task, outcome.data) if task.output == "fields" else {},
        "reason": outcome.reason,
        "steps": outcome.steps,
        "pages": outcome.pages[:100],
        "blocked_actions": outcome.blocked[:100],
        "provider": task.provider,
        "model": model_for(task.provider, task.model),
        "duration_seconds": round(duration, 1),
    }


def preview_result(task: Task, values: Dict[str, str], start_url: str, domains: tuple) -> Dict[str, Any]:
    """What the agent would receive, without opening the browser nor calling the model."""
    tools: List[str] = [t.name for t in tools_for(task)]
    goal = fill(task.goal, values)
    lines = [
        f"**Objetivo:** {goal}",
        f"**Começa em:** {start_url}",
        f"**Modo:** {'só leitura' if task.mode == 'ask' else 'ação'}",
        f"**Domínios:** {', '.join(domains)}",
        f"**Ações sensíveis:** {'bloqueadas' if task.sensitive_actions == 'block' else 'permitidas'}",
        f"**Fornecedor:** {PROVIDERS[task.provider].label} ({model_for(task.provider, task.model)})",
    ]
    if task.output == "fields":
        lines.append("**Campos:** " + ", ".join(f"{f.name} ({f.type})" for f in task.output_fields))
    return {
        "mode": "preview",
        "outcome": "done",
        "answer": "\n\n".join(lines),
        "data": {"goal": goal, "start_url": start_url, "allowed_domains": list(domains), "tools": tools,
                 "sensitive_actions": task.sensitive_actions, "output": task.output},
        "reason": "",
        "steps": 0,
        "pages": [],
        "blocked_actions": [],
        "provider": task.provider,
        "model": model_for(task.provider, task.model),
        "duration_seconds": 0,
    }
