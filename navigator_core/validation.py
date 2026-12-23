# -*- coding: utf-8 -*-
"""
navigator_core/validation.py - Rules of the ``task`` artifact beyond its JSON Schema (``browse_validate``).

The same rules stop a run before the browser opens (``task.first_problem``), so a task the editor accepts and a
task the executor accepts are the same.
"""
from typing import List

from nexstudio_skill import ValidationIssue

from navigator_core.errors import NavError
from navigator_core.safe_url import ANY_DOMAIN, clean_domain, domain_allowed, normalize_url
from navigator_core.task import Task, effective_domains, placeholders

_DOMAIN_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789.-")


def _issue(path: str, code: str, message: str, fix: str, severity: str = "error") -> ValidationIssue:
    return ValidationIssue(path=path, code=code, message=message[:500], fix=fix[:500], severity=severity)


def task_issues(task: Task) -> List[ValidationIssue]:
    """
    Every problem of a task, in field order.

    @pattern Specification
    @governedBy docs/errors.md
    @preExecution ``task`` read from an artifact that already passed its JSON Schema.
    @postExecution List of ``ValidationIssue`` (empty when the task can run).
    """
    issues: List[ValidationIssue] = []
    if not task.goal:
        issues.append(_issue("goal", "EMPTY_GOAL", "o objetivo da tarefa está vazio",
                             "Escreva em Objetivo o que o agente deve fazer, por exemplo: 'Encontre o preço do "
                             "plano mais barato'."))
    issues.extend(_start_issues(task))
    issues.extend(_domain_issues(task))
    issues.extend(_variable_issues(task))
    issues.extend(_output_issues(task))
    return issues


def _start_issues(task: Task) -> List[ValidationIssue]:
    if not task.start_url:
        return [_issue("start_url", "MISSING_START_URL", "a tarefa não tem endereço inicial",
                       "Informe em Endereço Inicial a página onde o agente começa (https://...).")]
    try:
        _, host = normalize_url(task.start_url)
    except NavError as exc:
        return [_issue("start_url", exc.code, f"{exc.what} {exc.why}", exc.fix)]
    domains = effective_domains(task, task.start_url)
    if not domain_allowed(host, domains):
        return [_issue("start_url", "DOMAIN_NOT_ALLOWED",
                       f"o endereço inicial ({host}) está fora dos domínios permitidos",
                       "Acrescente o domínio do endereço inicial em Domínios Permitidos.")]
    return []


def _domain_issues(task: Task) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []
    for index, entry in enumerate(task.allowed_domains):
        domain = clean_domain(entry)
        if domain == ANY_DOMAIN:
            continue
        if not domain or "." not in domain or not set(domain) <= _DOMAIN_CHARS:
            issues.append(_issue(f"allowed_domains.{index}", "INVALID_DOMAIN",
                                 f"'{entry[:80]}' não é um domínio válido",
                                 "Escreva só o domínio, como 'exemplo.com.br' (subdomínios entram juntos), ou '*' "
                                 "para qualquer site público."))
            continue
        try:
            normalize_url(domain)
        except NavError as exc:
            issues.append(_issue(f"allowed_domains.{index}", exc.code, f"{exc.what} {exc.why}", exc.fix))
    return issues


def _variable_issues(task: Task) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []
    names = [v.name for v in task.variables]
    for index, name in enumerate(names):
        if names.index(name) != index:
            issues.append(_issue(f"variables.{index}.name", "DUPLICATE_VARIABLE", f"a variável '{name}' se repete",
                                 "Dê um nome diferente a cada variável."))
    text = f"{task.goal}\n{task.start_url}\n{task.instructions}"
    for name in placeholders(text):
        if name not in names:
            issues.append(_issue("goal", "UNKNOWN_VARIABLE", f"'{{{{{name}}}}}' não está entre as variáveis",
                                 f"Declare a variável '{name}' em Variáveis ou tire-a do texto."))
    for index, name in enumerate(names):
        if name not in placeholders(text):
            issues.append(_issue(f"variables.{index}.name", "UNUSED_VARIABLE",
                                 f"a variável '{name}' não aparece no objetivo, no endereço nem nas instruções",
                                 f"Use {{{{{name}}}}} no texto ou remova a variável.", severity="warning"))
    return issues


def _output_issues(task: Task) -> List[ValidationIssue]:
    if task.output != "fields":
        return []
    if not task.output_fields:
        return [_issue("output_fields", "MISSING_OUTPUT_FIELDS", "a saída é por campos, mas nenhum campo foi listado",
                       "Liste em Campos o que o agente deve devolver (nome, tipo e descrição) ou troque a Saída "
                       "para Texto.")]
    issues: List[ValidationIssue] = []
    names = [f.name for f in task.output_fields]
    for index, name in enumerate(names):
        if names.index(name) != index:
            issues.append(_issue(f"output_fields.{index}.name", "DUPLICATE_OUTPUT_FIELD",
                                 f"o campo '{name}' se repete", "Dê um nome diferente a cada campo."))
    return issues
