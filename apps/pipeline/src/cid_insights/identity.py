from __future__ import annotations

import hashlib
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_QUERY_PREFIXES = ("utm_",)
TRACKING_QUERY_NAMES = {
    "campaign",
    "fbclid",
    "from",
    "gclid",
    "ref",
    "source",
}


def stable_identifier(prefix: str, *identity_parts: str, length: int = 20) -> str:
    normalized_parts = (part.strip() for part in identity_parts)
    digest = hashlib.sha256("\x1f".join(normalized_parts).encode()).hexdigest()
    return f"{prefix}-{digest[:length]}"


def normalize_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    return re.sub(r"\s+", " ", normalized)


def canonicalize_public_url(value: str) -> str:
    parsed = urlsplit(value.strip())
    if parsed.scheme.casefold() not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"unsupported public URL: {value}")

    hostname = parsed.hostname.casefold()
    if hostname.startswith("www."):
        hostname = hostname[4:]

    port = parsed.port
    if port and not (
        (parsed.scheme.casefold() == "http" and port == 80)
        or (parsed.scheme.casefold() == "https" and port == 443)
    ):
        hostname = f"{hostname}:{port}"

    path = re.sub(r"/+", "/", parsed.path or "/")
    if hostname == "github.com":
        path = path.casefold()
    if path != "/":
        path = path.rstrip("/")

    query_items = []
    for name, item_value in parse_qsl(parsed.query, keep_blank_values=True):
        normalized_name = name.casefold()
        if normalized_name.startswith(TRACKING_QUERY_PREFIXES):
            continue
        if normalized_name in TRACKING_QUERY_NAMES:
            continue
        query_items.append((name, item_value))

    if hostname in {"apps.apple.com", "itunes.apple.com"}:
        query_items = []
    elif hostname == "play.google.com":
        query_items = [item for item in query_items if item[0].casefold() == "id"]

    return urlunsplit(
        (
            "https",
            hostname,
            path,
            urlencode(sorted(query_items)),
            "",
        )
    )


def create_project_id(project_url: str) -> str:
    return stable_identifier("project", "project-identity-v1", canonicalize_public_url(project_url))


def create_developer_id(
    *,
    source_id: str,
    developer_name: str,
    github_url: str | None,
    developer_links: list[str],
) -> str:
    if github_url:
        identity_key = canonicalize_public_url(github_url)
    elif developer_links:
        identity_key = canonicalize_public_url(developer_links[0])
    else:
        # A display name alone cannot safely identify the same person across boards.
        identity_key = f"{source_id}:{normalize_name(developer_name)}"
    return stable_identifier("developer", "developer-identity-v1", identity_key)

