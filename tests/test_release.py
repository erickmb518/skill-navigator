"""
tests/test_release.py - The plugin and the nex-navigator extension share the version number (from 0.6.0 on).

The skill screen of nexStudio shows the plugin version (Instaladas) and the extension version (Baixar Extensão card);
with the same number nobody wonders which one is installed. Versions before 0.6.0 came out separately and stay as
they are.
"""
import json
from pathlib import Path

MANIFEST = json.loads((Path(__file__).resolve().parents[1] / "nexstudio-skill.json").read_text(encoding="utf-8"))


def _tuple(version: str) -> tuple:
    return tuple(int(part) for part in version.split("-")[0].split("."))


def test_extension_has_the_plugin_version():
    extension = next(c for c in MANIFEST["companions"] if c["kind"] == "browser_extension")
    if _tuple(MANIFEST["version"]) < (0, 6, 0):
        return  # released separately before the rule (see AGENTS.md)
    assert extension["version"] == MANIFEST["version"], "suba a extensão e o plugin juntos, com o mesmo número"
    assert extension["download_url"].endswith(f"/archive/refs/tags/{MANIFEST['version']}.zip")


def test_rule_starts_at_0_6_0():
    assert _tuple("0.5.2") < (0, 6, 0) <= _tuple("0.6.0") and _tuple("1.0.0-rc.1") == (1, 0, 0)
