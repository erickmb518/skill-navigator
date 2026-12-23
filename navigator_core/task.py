# -*- coding: utf-8 -*-
"""
navigator_core/task.py - The ``task`` artifact as typed data, variable filling and the checks shared by the
validator and the executor.

A task is: a goal in natural language (with ``{{variable}}`` placeholders), a start address, a mode (``ask`` only
reads, ``act`` clicks, types and navigates), the allowed domains, the sensitive-action rule decided before running,
the output (free text or named fields), the AI provider and model, and the screenshot policy. There is no step
limit: a run ends when the agent finishes, the person cancels, or the execution time runs out.
"""
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from navigator_core.errors import NavError
from navigator_core.safe_url import ANY_DOMAIN, clean_domain, domain_allowed, normalize_url, outside_domains

VAR_RE = re.compile(r"\{\{\s*([a-z][a-z0-9_]{0,39})\s*\}\}")
MODES = ("ask", "act")
PROVIDERS = ("gemini", "openai", "anthropic")


@dataclass(frozen=True)
class OutputField:
    """One named field of a ``fields`` output."""

    name: str
    type: str
    description: str


@dataclass(frozen=True)
class Variable:
    """One value the run receives (``{{name}}`` in the goal)."""

    name: str
    label: str
    required: bool


@dataclass(frozen=True)
class Task:
    """Typed view of the ``task`` artifact (defaults of the manifest applied)."""

    name: str
    goal: str
    start_url: str
    mode: str
    allowed_domains: Tuple[str, ...]
    sensitive_actions: str
    output: str
    output_fields: Tuple[OutputField, ...]
    variables: Tuple[Variable, ...]
    provider: str
    model: str
    screenshots: str
    instructions: str
    extra: Dict[str, Any] = field(default_factory=dict)


def task_from_artifact(artifact: Dict[str, Any]) -> Task:
    """Read the artifact into a ``Task`` (missing optional fields take the manifest defaults)."""
    fields = tuple(
        OutputField(str(f.get("name") or "").strip(), str(f.get("type") or "string"), str(f.get("description") or ""))
        for f in artifact.get("output_fields") or [] if isinstance(f, dict)
    )
    variables = tuple(
        Variable(str(v.get("name") or "").strip(), str(v.get("label") or v.get("name") or ""),
                 bool(v.get("required", True)))
        for v in artifact.get("variables") or [] if isinstance(v, dict)
    )
    return Task(
        name=str(artifact.get("name") or "").strip(),
        goal=str(artifact.get("goal") or "").strip(),
        start_url=str(artifact.get("start_url") or "").strip(),
        mode=str(artifact.get("mode") or "act"),
        allowed_domains=tuple(str(d) for d in artifact.get("allowed_domains") or [] if str(d).strip()),
        sensitive_actions=str(artifact.get("sensitive_actions") or "block"),
        output=str(artifact.get("output") or "text"),
        output_fields=fields,
        variables=variables,
        provider=str(artifact.get("provider") or "gemini"),
        model=str(artifact.get("model") or "").strip(),
        screenshots=str(artifact.get("screenshots") or "final"),
        instructions=str(artifact.get("instructions") or "").strip(),
    )


def effective_domains(task: Task, start_url: str) -> Tuple[str, ...]:
    """The allowed domains; with none listed, only the domain of the start address."""
    listed = tuple(d for d in (clean_domain(x) for x in task.allowed_domains) if d)
    if listed:
        return listed
    try:
        _, host = normalize_url(start_url)
    except NavError:
        return ()
    return (clean_domain(host),)


def placeholders(text: str) -> List[str]:
    """Variable names used as ``{{name}}`` in ``text``, in order, without repeats."""
    seen: List[str] = []
    for name in VAR_RE.findall(text or ""):
        if name not in seen:
            seen.append(name)
    return seen


def fill(text: str, values: Dict[str, str]) -> str:
    """Replace each ``{{name}}`` by its value (names without a value stay as written)."""
    return VAR_RE.sub(lambda m: values.get(m.group(1), m.group(0)), text or "")


def input_values(task: Task, raw: Any) -> Dict[str, str]:
    """
    The run's variable values, checked against the task.

    @pattern Guard
    @governedBy docs/errors.md
    @preExecution ``raw`` is the ``variables`` list of the run input (``[{name, value}]``).
    @postExecution ``{name: value}`` for the task's variables, or ``NavError`` ``MISSING_VARIABLE``.
    """
    given: Dict[str, str] = {}
    for item in raw or []:
        if isinstance(item, dict) and str(item.get("name") or "").strip():
            given[str(item["name"]).strip()] = str(item.get("value") if item.get("value") is not None else "")
    values: Dict[str, str] = {}
    missing: List[str] = []
    for var in task.variables:
        value = given.get(var.name, "").strip()
        if not value and var.required:
            missing.append(var.label or var.name)
        values[var.name] = value
    if missing:
        raise NavError("MISSING_VARIABLE", f"Faltam valores para: {', '.join(missing)}.",
                       "A tarefa declara essas variáveis como obrigatórias e a execução chegou sem elas.",
                       "Preencha as variáveis na entrada da execução (tela Testar ou pedido ao Coach).")
    return values


def first_problem(task: Task) -> Optional[NavError]:
    """The first problem that stops a run, checked without network (same rules as the validator)."""
    from navigator_core.validation import task_issues

    for issue in task_issues(task):
        if issue.severity != "warning":
            return NavError(issue.code, issue.message[:1].upper() + issue.message[1:] + ".",
                            f"Campo '{issue.path}' da tarefa.", issue.fix or "Corrija a tarefa e rode de novo.")
    return None


def check_start(task: Task, start_url: str, task_start: str) -> str:
    """
    Normalize the start address of a run and require it inside the allowed domains.

    The domains come from the task (with an empty list, from the task's own start address ``task_start``, variables
    filled), never from the address being checked: a run's start override cannot widen the task.
    """
    url, host = normalize_url(start_url)
    domains = effective_domains(task, task_start)
    if not domain_allowed(host, domains):
        raise outside_domains(url, domains)
    return url


def any_site(domains: Tuple[str, ...]) -> bool:
    """True when the task allows any public site."""
    return ANY_DOMAIN in domains
