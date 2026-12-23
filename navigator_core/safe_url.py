# -*- coding: utf-8 -*-
"""
navigator_core/safe_url.py - Public-address and allowed-domain checks for every address the agent may open.

The hosted plugin shares the network of the nexStudio pod, so an address chosen by the model (or written by a page)
could reach internal services. Each address is normalized (http/https only, no embedded user or password, no internal
names), its host is resolved once and refused when any address is private, loopback, link-local, reserved or
multicast. The task's allowed domains are a second, independent rule for the pages the agent navigates to.

The browser resolves names again on its own side: a network rule on the browser server that forbids internal
destinations is still required to close DNS rebinding (asked to the operator).
"""
import asyncio
import ipaddress
import socket
from typing import Callable, Iterable, List, Optional, Tuple
from urllib.parse import urlsplit

from navigator_core.errors import NavError

_INTERNAL_SUFFIXES = (".local", ".internal", ".svc", ".cluster.local", ".lan", ".localhost", ".home.arpa")
ANY_DOMAIN = "*"

Resolver = Callable[[str, int], List[str]]


def _system_resolver(host: str, port: int) -> List[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]


_resolver: Resolver = _system_resolver


def set_resolver(resolver: Optional[Resolver]) -> None:
    """Replace the DNS resolver (tests only); ``None`` restores the system resolver."""
    global _resolver
    _resolver = resolver or _system_resolver


def not_allowed(address: str, why: str) -> NavError:
    """The error for an address that may not be opened."""
    return NavError(
        "PRIVATE_ADDRESS",
        f"O endereço '{address[:200]}' não pode ser acessado.",
        why,
        "Use um endereço público da internet (https://...). Endereços internos, de rede privada ou da própria "
        "máquina são bloqueados por segurança.",
    )


def normalize_url(url: str) -> Tuple[str, str]:
    """
    Normalize ``url`` (https by default) and refuse non-http(s) schemes and internal names, without network.

    @pattern Guard
    @governedBy .agents/ARCHITECT.md#seguranca
    @preExecution Raw address from the task, the run input or the model.
    @postExecution ``(url, host)`` with a lowercase host, or ``NavError`` ``PRIVATE_ADDRESS``.
    """
    raw = (url or "").strip()
    if raw and "://" not in raw:
        raw = "https://" + raw
    parts = urlsplit(raw)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise not_allowed(url, "Só valem endereços http ou https com um domínio.")
    if parts.username or parts.password:
        raise not_allowed(url, "O endereço traz usuário ou senha embutidos.")
    host = parts.hostname.lower().rstrip(".")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is None and ("." not in host or host.endswith(_INTERNAL_SUFFIXES)):
        raise not_allowed(url, f"'{host}' é um nome interno.")
    if literal is not None and _is_blocked(host):
        raise not_allowed(url, f"'{host}' é um endereço privado ou reservado.")
    return raw, host


def _is_blocked(addr: str) -> bool:
    ip = ipaddress.ip_address(addr.split("%")[0])
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
            or ip.is_unspecified or not ip.is_global)


def check_public(url: str) -> str:
    """Resolve the host of ``url`` once; return the normalized URL only if every address is public."""
    raw, host = normalize_url(url)
    port = urlsplit(raw).port or (443 if raw.startswith("https") else 80)
    try:
        addrs = _resolver(host, port)
    except (socket.gaierror, UnicodeError, OSError):
        addrs = []
    if not addrs:
        raise NavError("SITE_UNREACHABLE", f"O domínio '{host}' não foi encontrado.",
                       "O nome não respondeu na consulta de endereço (DNS).",
                       "Confira se o endereço está escrito certo e se o site está no ar.")
    if any(_is_blocked(a) for a in addrs):
        raise not_allowed(url, f"'{host}' aponta para um endereço privado ou reservado.")
    return raw


async def check_public_async(url: str) -> str:
    """``check_public`` without blocking the event loop."""
    return await asyncio.to_thread(check_public, url)


def clean_domain(entry: str) -> str:
    """A domain entry as typed by a person (``https://www.site.com/x``, ``*.site.com``) reduced to ``site.com``."""
    value = (entry or "").strip().lower()
    if value == ANY_DOMAIN:
        return ANY_DOMAIN
    if "://" in value:
        value = urlsplit(value).hostname or ""
    value = value.split("/", 1)[0].split(":", 1)[0].strip(".")
    for prefix in ("*.", "www."):
        if value.startswith(prefix):
            value = value[len(prefix):]
    return value


def domain_allowed(host: str, allowed: Iterable[str]) -> bool:
    """True when ``host`` is one of the allowed domains or a subdomain of one (``*`` allows any public site)."""
    host = (host or "").lower().rstrip(".")
    for entry in allowed:
        domain = clean_domain(entry)
        if domain == ANY_DOMAIN:
            return True
        if domain and (host == domain or host.endswith("." + domain)):
            return True
    return False


def host_of(url: str) -> str:
    """Lowercase host of ``url`` (empty when it has none)."""
    return (urlsplit(url).hostname or "").lower().rstrip(".")


def outside_domains(url: str, allowed: Iterable[str]) -> NavError:
    """The error for a page outside the task's allowed domains."""
    allowed_list = [clean_domain(d) for d in allowed if clean_domain(d)]
    return NavError(
        "DOMAIN_NOT_ALLOWED",
        f"O endereço '{url[:200]}' está fora dos domínios permitidos da tarefa.",
        f"A tarefa só permite: {', '.join(allowed_list) or 'nenhum domínio'}.",
        "Acrescente o domínio em Domínios Permitidos (ou '*' para qualquer site público) e rode de novo.",
    )
