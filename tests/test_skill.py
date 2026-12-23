# -*- coding: utf-8 -*-
"""
tests/test_skill.py - Official nexStudio conformance, the Coach tools, executor failures and documented error codes.
"""
import asyncio
import re
from pathlib import Path

import pytest

from app import browse_check_address, browse_describe, browse_preview, skill
from navigator_core.executor import execute_task
from nexstudio_skill import SkillFailure
from nexstudio_skill.testing import all_passed, validate_locally
from tests.helpers import BASE_TASK, FakeRun

ROOT = Path(__file__).resolve().parent.parent
PLANO = [{"name": "plano", "value": "Família"}]


def test_official_conformance_report_passes() -> None:
    report = validate_locally(skill)
    failed = [(c.code, c.detail) for c in report.checks if c.status != "passed"]
    assert all_passed(report), f"Falhas no laudo oficial: {failed}"
    assert len(report.checks) >= 40


def test_describe_lists_modes_and_providers() -> None:
    info = browse_describe()
    assert set(info["modes"]) == {"ask", "act"}
    assert [p["id"] for p in info["providers"]] == ["gemini", "openai", "anthropic"]
    assert "comprar" in info["sensitive_actions"]["words"]


def test_preview_tool() -> None:
    result = browse_preview(BASE_TASK, PLANO)
    assert result["ok"] and result["mode"] == "preview"
    assert result["data"]["goal"].startswith("Encontre o preço do plano Família")
    assert result["data"]["allowed_domains"] == ["exemplo.com.br"]
    refused = browse_preview(BASE_TASK, PLANO, start_url="https://outro.com")
    assert refused == {"ok": False, "error": {**refused["error"], "code": "DOMAIN_NOT_ALLOWED"}}
    assert browse_preview(BASE_TASK, [])["error"]["code"] == "MISSING_VARIABLE"


def test_check_address_tool() -> None:
    assert browse_check_address("https://loja.exemplo.com.br/x", [], "https://exemplo.com.br")["allowed"]
    assert not browse_check_address("https://outro.com", ["exemplo.com.br"])["allowed"]
    assert browse_check_address("http://127.0.0.1/admin")["error"]["code"] == "PRIVATE_ADDRESS"


def _fail(artifact, input, secrets=None):
    with pytest.raises(SkillFailure) as exc:
        asyncio.run(execute_task(FakeRun(artifact, input, secrets)))
    return exc.value.error.code


def test_executor_stops_before_spending(monkeypatch) -> None:
    for name in ("GOOGLE_API_KEY", "BROWSER_WS_ENDPOINT"):
        monkeypatch.delenv(name, raising=False)
    assert _fail({**BASE_TASK, "goal": " "}, {}) == "EMPTY_GOAL"
    assert _fail(BASE_TASK, {}) == "MISSING_VARIABLE"
    assert _fail(BASE_TASK, {"variables": PLANO, "start_url": "https://outro.com"}) == "DOMAIN_NOT_ALLOWED"
    assert _fail(BASE_TASK, {"variables": PLANO}) == "MODEL_KEY_MISSING"
    assert _fail(BASE_TASK, {"variables": PLANO}, {"GOOGLE_API_KEY": "k"}) == "BROWSER_UNAVAILABLE"


def test_executor_preview_needs_no_key(monkeypatch) -> None:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    run = FakeRun(BASE_TASK, {"mode": "preview", "variables": PLANO})
    result = asyncio.run(execute_task(run))
    assert result["outcome"] == "done" and result["steps"] == 0 and run.tokens == [0, 0]


def test_every_error_code_is_documented() -> None:
    docs = (ROOT / "docs/errors.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"^## ([A-Z_]+)$", docs, re.MULTILINE))
    source = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "navigator_core").rglob("*.py"))
    raised = set(re.findall(r'NavError\(\s*"([A-Z_]+)"', source)) | set(re.findall(r'_issue\([^,]+, "([A-Z_]+)"', source))
    raised -= {"REF_NOT_FOUND"}  # answered to the model during a run, never ends one
    assert raised and raised <= documented, raised - documented


def test_files_stay_under_500_lines() -> None:
    for path in [*ROOT.glob("*.py"), *(ROOT / "navigator_core").rglob("*.py"), *(ROOT / "navigator_core").rglob("*.js"),
                 *(ROOT / "tests").glob("*.py")]:
        assert len(path.read_text(encoding="utf-8").splitlines()) <= 500, path
