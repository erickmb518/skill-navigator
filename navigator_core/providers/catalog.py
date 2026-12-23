# -*- coding: utf-8 -*-
"""
navigator_core/providers/catalog.py - The AI providers a task may choose, their default models and the person's key.

Each provider reads the key of the person who runs the task (contract 1.4, ``user_secrets``). Outside nexStudio (local
development) the same names are read from the environment; a hosted plugin has a clean environment, so in production
only the person's own key is ever used.
"""
import os
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Type

import httpx

from navigator_core.errors import NavError
from navigator_core.providers.anthropic import AnthropicProvider
from navigator_core.providers.base import Provider
from navigator_core.providers.gemini import GeminiProvider
from navigator_core.providers.openai import OpenAIProvider


@dataclass(frozen=True)
class ProviderInfo:
    """A provider: adapter class, default model, key name and the label shown to people."""

    cls: Type[Provider]
    default_model: str
    secret: str
    label: str


PROVIDERS: Dict[str, ProviderInfo] = {
    "gemini": ProviderInfo(GeminiProvider, "gemini-3.8-flash", "GOOGLE_API_KEY", "Gemini"),
    "openai": ProviderInfo(OpenAIProvider, "gpt-5-mini", "OPENAI_API_KEY", "OpenAI"),
    "anthropic": ProviderInfo(AnthropicProvider, "claude-sonnet-5-5", "ANTHROPIC_API_KEY", "Claude"),
}


def model_for(provider: str, model: str) -> str:
    """The model the run uses: the task's, or the provider's default when empty."""
    return (model or "").strip() or PROVIDERS[provider].default_model


def build(provider: str, model: str, secret: Callable[[str], str],
          client: Optional[httpx.AsyncClient] = None) -> Provider:
    """
    The provider adapter with the person's key.

    @pattern Factory
    @governedBy docs/errors.md
    @preExecution ``secret`` reads the person's keys (``run.call.secret``).
    @postExecution A ready adapter, or ``NavError`` ``MODEL_KEY_MISSING``.
    """
    info = PROVIDERS[provider]
    key = (secret(info.secret) or os.environ.get(info.secret) or "").strip()
    if not key:
        raise NavError("MODEL_KEY_MISSING", f"O fornecedor escolhido é {info.label}, mas a sua chave "
                       f"{info.label} não foi cadastrada.",
                       f"Cada pessoa usa a própria chave ({info.secret}) e esta execução chegou sem ela.",
                       f"Cadastre a sua chave {info.label} em Minha Chave da habilidade ou troque o Fornecedor IA "
                       "da tarefa por um de que você tem chave.")
    return info.cls(key, model_for(provider, model), client)
