"""Rules of Pixel-Link, the URL shortener: which destinations are allowed and how they are written,
aliases and random codes, and which visitors count as bots. No database, no network: a destination
is checked by its text alone and never fetched (no requests to arbitrary hosts from the server).
"""

import ipaddress
import posixpath
import re
import secrets
from urllib.parse import quote, unquote, urlsplit

URL_MAX = 2048

# random codes: lower case without look-alikes (0/o, 1/l/i); 31^7 ≈ 27 billion
CODE_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
CODE_LENGTH = 7

# what may follow /s/: random codes and aliases (codes compare without case)
CODE = re.compile(r"[A-Za-z0-9_-]{1,32}")
ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{1,30}[A-Za-z0-9]")
RESERVED = {
    "admin", "api", "app", "konto", "account", "login", "logout", "pixel-link", "link", "links", "new", "neu",
    "qr", "info", "stats", "statistik", "report", "melden", "check", "pruefen", "help", "hilfe", "mrxmrq",
}

# hosts that only make sense inside a network, never as a public destination
_LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home", ".arpa", ".test", ".invalid", ".example")
_HOST = re.compile(r"(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}")
# characters left as they are in path, query and fragment; everything else is percent-encoded
_SAFE = "/%:@!$&'()*+,;=-._~?#[]"

# Crawlers, link previews (messengers, social networks) and HTTP libraries announce themselves in
# the User-Agent. Requests from them are counted apart; the list can never be complete.
BOT = re.compile(
    r"bot|crawl|spider|slurp|preview|scan|monitor|uptime|lighthouse|headless|validator|archiver|"
    r"facebookexternalhit|facebookcatalog|embedly|iframely|whatsapp|telegram|discord|slack|skype|"
    r"vkshare|pinterest|tumblr|mastodon|http\.rb|cardyb|google-read-aloud|feedfetcher|"
    r"curl|wget|python|httpx|aiohttp|go-http-client|okhttp|java/|axios|node-fetch|undici|libwww|"
    r"postman|insomnia",
    re.IGNORECASE,
)


class LinkProblem(ValueError):
    """A destination or alias that is not accepted; the message is meant for the website."""


def _has_scheme(text: str) -> bool:
    # "example.com:8080/x" is a host with a port, "javascript:…" or "ftp://…" a scheme
    match = re.match(r"([A-Za-z][A-Za-z0-9+.-]*):(.?)", text)
    return bool(match) and not match.group(2).isdigit()


def _check_host(host: str) -> str:
    if host.startswith("[") or ":" in host or re.fullmatch(r"[0-9.]+", host):
        try:
            ip = ipaddress.ip_address(host.strip("[]"))
        except ValueError:
            raise LinkProblem("Diese Adresse ist ungültig.") from None
        if not ip.is_global:
            raise LinkProblem("Adressen im lokalen Netz lassen sich nicht kürzen.")
        return f"[{ip.compressed}]" if ip.version == 6 else ip.compressed
    try:
        # internationalised domains in their ASCII form (xn--…), so they are unambiguous
        ascii_host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise LinkProblem("Diese Domain ist ungültig.") from None
    ascii_host = ascii_host.rstrip(".")
    if ascii_host == "localhost" or ascii_host.endswith(_LOCAL_SUFFIXES):
        raise LinkProblem("Adressen im lokalen Netz lassen sich nicht kürzen.")
    if not _HOST.fullmatch(ascii_host):
        raise LinkProblem("Die Adresse braucht eine Domain wie example.com.")
    return ascii_host


def normalise_url(raw: str, own_hosts: set[str] | frozenset[str] = frozenset()) -> str:
    """The destination in one canonical form, or LinkProblem.

    Only http and https; no user names or passwords in the address (`https://bank.de@evil.com`),
    no local hosts, no short links of this site (`own_hosts`) as destination: no chains. Scheme and
    host in lower case, the host as ASCII, default ports removed, path, query and fragment kept,
    characters outside ASCII percent-encoded. A missing scheme means https.
    """
    text = raw.strip()
    if not text:
        raise LinkProblem("Bitte gib eine Adresse ein.")
    if len(text) > URL_MAX:
        raise LinkProblem(f"Die Adresse ist zu lang (höchstens {URL_MAX} Zeichen).")
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in text):
        raise LinkProblem("Die Adresse darf keine Leer- oder Steuerzeichen enthalten.")
    if not _has_scheme(text):
        text = "https://" + text.lstrip("/")
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise LinkProblem("Diese Adresse ist ungültig.") from None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise LinkProblem("Nur Adressen mit http:// oder https:// lassen sich kürzen.")
    if "@" in parts.netloc or "\\" in parts.netloc:
        raise LinkProblem("Adressen mit Benutzername oder Passwort lassen sich nicht kürzen.")
    if not parts.hostname:
        raise LinkProblem("Die Adresse braucht eine Domain wie example.com.")

    # urlsplit drops the brackets of IPv6 hosts
    host = _check_host(f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname)
    # as nginx will read the path: /%73/x and /a/../s/x are short links too
    path = posixpath.normpath(unquote(parts.path or "/").replace("\\", "/"))
    if host in own_hosts and re.match(r"/+s(/|$)", path, re.IGNORECASE):
        raise LinkProblem("Ein Kurzlink kann nicht auf einen anderen Kurzlink zeigen.")
    netloc = host if port in (None, 80 if scheme == "http" else 443) else f"{host}:{port}"
    url = f"{scheme}://{netloc}{quote(parts.path or '/', safe=_SAFE)}"
    if parts.query:
        url += "?" + quote(parts.query, safe=_SAFE)
    if parts.fragment:
        url += "#" + quote(parts.fragment, safe=_SAFE)
    if len(url) > URL_MAX:
        raise LinkProblem(f"Die Adresse ist zu lang (höchstens {URL_MAX} Zeichen).")
    return url


def check_alias(alias: str) -> str:
    """A wished-for code as it is stored (case kept; it is compared without case), or LinkProblem."""
    alias = alias.strip()
    if not ALIAS.fullmatch(alias):
        raise LinkProblem(
            "Der Wunschname braucht 3 bis 32 Zeichen: Buchstaben, Ziffern, - oder _, am Anfang und Ende kein - oder _."
        )
    if alias.lower() in RESERVED:
        raise LinkProblem("Dieser Name ist reserviert.")
    return alias


def new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def is_bot(user_agent: str | None) -> bool:
    """Crawler, link preview or script by its User-Agent (none at all counts as one)."""
    return not user_agent or bool(BOT.search(user_agent))


def referrer_host(referer: str | None, own_host: str | None = None) -> str:
    """Only the domain of the page the visitor came from (`news.example.com` → `news.example.com`,
    `www.` dropped), "" without one. Never the full address: it can hold personal data."""
    if not referer or len(referer) > URL_MAX:
        return ""
    try:
        parts = urlsplit(referer)
        host = (parts.hostname or "").lower()
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not host or len(host) > 100:
        return ""
    host = host.removeprefix("www.")
    if own_host and host == own_host.lower().removeprefix("www."):
        return "mrxmrq.de"
    return host
