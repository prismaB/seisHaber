"""Bounded-retry HTTP client with explicit timeouts."""

from __future__ import annotations

import random
import math
import time
from dataclasses import dataclass
from typing import Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status_code: int
    headers: Mapping[str, str]
    content: bytes

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")


class HttpClientError(RuntimeError):
    """Raised when a request fails after its configured retry budget."""


class HttpClient:
    """Small stdlib HTTP client; retries idempotent GETs on transient failures."""

    RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})

    def __init__(
        self,
        *,
        timeout: float = 10.0,
        max_retries: int = 2,
        backoff_factor: float = 0.25,
        opener: Callable[..., object] = urlopen,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be greater than zero")
        if type(max_retries) is not int or max_retries < 0 or max_retries > 10:
            raise ValueError("max_retries must be between 0 and 10")
        if not math.isfinite(backoff_factor) or backoff_factor < 0:
            raise ValueError("backoff_factor must be finite and non-negative")
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self._opener = opener
        self._sleep = sleep
        self._jitter = jitter

    def get(self, url: str, *, headers: Mapping[str, str] | None = None) -> HttpResponse:
        """Fetch a URL, retrying only transient HTTP and transport failures."""
        from urllib.parse import urlsplit

        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("url must be an absolute HTTP(S) URL")
        request = Request(url, headers=dict(headers or {}), method="GET")
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self._opener(request, timeout=self.timeout)
                with response as result:  # type: ignore[attr-defined]
                    return HttpResponse(
                        status_code=result.status,
                        headers=dict(result.headers.items()),
                        content=result.read(),
                    )
            except HTTPError as exc:
                last_error = exc
                if exc.code not in self.RETRYABLE_STATUS:
                    raise HttpClientError(f"HTTP {exc.code} for {url}") from exc
            except (URLError, TimeoutError, OSError) as exc:
                last_error = exc
            if attempt < self.max_retries:
                delay = self.backoff_factor * (2**attempt) * (1 + self._jitter())
                self._sleep(delay)
        raise HttpClientError(f"GET failed after {self.max_retries + 1} attempts: {url}") from last_error
