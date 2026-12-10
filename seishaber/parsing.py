"""Small parsing helpers shared by source collectors."""

from __future__ import annotations

import re
from html import unescape
from urllib.parse import urljoin, urlsplit, urlunsplit


_TAG_RE = re.compile(r"<[^>]*>")
_SPACE_RE = re.compile(r"\s+")


def clean_text(value: str | None) -> str | None:
    """Strip markup, decode HTML entities and normalize whitespace."""
    if value is None:
        return None
    text = _SPACE_RE.sub(" ", unescape(_TAG_RE.sub(" ", value))).strip()
    return text or None


def resolve_url(base_url: str, reference: str) -> str:
    """Resolve a relative link and require an absolute HTTP(S) result."""
    resolved = urljoin(base_url, reference.strip())
    parts = urlsplit(resolved)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("resolved URL must be absolute HTTP(S)")
    return urlunsplit(parts)
