# -*- coding: utf-8 -*-
"""
navigator_core/agent/sensitive.py - Which actions are sensitive (decided before running, by the task's rule).

nexStudio has no "waiting for approval" state in the middle of a run, so the person decides beforehand: with
``sensitive_actions = block`` (the default) the agent may read, search and fill search boxes, but an action that
commits something in the real world is refused and reported. Sensitive means:

- clicking a button or link whose text is a commitment word (buy, pay, send, delete, confirm, sign...);
- submitting a form that is not a search form (submit button, or Enter in one of its fields);
- typing into a password or payment-card field.

Plain links (they only open a page, still held to the allowed domains) and cookie-banner buttons are never sensitive.

The words are matched on whole words, in Portuguese and English. The rule errs on the safe side: a task that needs to
send forms must say so with ``sensitive_actions = allow``.
"""
import re
import unicodedata
from typing import Any, Dict

_WORDS = (
    "comprar", "compre", "pagar", "pague", "pagamento", "finalizar", "concluir", "confirmar", "confirme",
    "contratar", "assinar", "assine", "excluir", "apagar", "remover", "deletar", "cancelar", "transferir",
    "enviar", "envie", "publicar", "postar", "doar", "reservar", "agendar", "cadastrar", "inscrever", "registrar",
    "solicitar", "aceitar", "autorizar", "emitir", "fechar pedido", "finalizar pedido", "pix",
    "buy", "purchase", "pay", "checkout", "order", "place order", "confirm", "submit", "send", "delete", "remove",
    "cancel", "transfer", "publish", "post", "donate", "book", "subscribe", "sign up", "register", "apply", "accept",
)
_PATTERN = re.compile(r"\b(" + "|".join(re.escape(w) for w in sorted(_WORDS, key=len, reverse=True)) + r")\b")


_COOKIES = re.compile(r"\bcookies?\b")


def _plain(text: str) -> str:
    """Lowercase without accents ("Concluir Compra" → "concluir compra")."""
    folded = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return folded.lower()


def commitment_word(text: str) -> str:
    """The first commitment word in ``text`` (empty when none)."""
    match = _PATTERN.search(_plain(text))
    return match.group(1) if match else ""


def reason(action: str, element: Dict[str, Any], submit: bool = False) -> str:
    """
    Why ``action`` on ``element`` is sensitive, or an empty string.

    @pattern Policy
    @governedBy .agents/ARCHITECT.md#seguranca
    @preExecution ``element`` comes from ``BrowserSession.describe`` (tag, name, submits, in_form, search_form...).
    @postExecution A short reason in Portuguese for the model and the history; empty means the action may run.
    """
    name = str(element.get("name") or "")
    if action == "type_text":
        if element.get("password"):
            return "escrever em campo de senha"
        if element.get("payment"):
            return "escrever em campo de cartão de pagamento"
        if submit and element.get("in_form") and not element.get("search_form"):
            return "enviar um formulário (Enter num campo)"
        return ""
    if action == "press_key":
        if element.get("in_form") and not element.get("search_form"):
            return "enviar um formulário (Enter num campo)"
        return ""
    if action == "click":
        href = str(element.get("href") or "")
        if element.get("tag") == "a" and href and not href.startswith(("#", "javascript:")):
            return ""  # a plain link only opens a page, and pages are held to the allowed domains
        if _COOKIES.search(_plain(name)):
            return ""  # cookie banners are answered, never a commitment
        word = commitment_word(name)
        if word:
            return f"clicar em '{name[:80]}' (ação que compromete: '{word}')"
        if element.get("submits") and not element.get("search_form"):
            return f"enviar um formulário pelo botão '{name[:80] or 'enviar'}'"
    return ""
